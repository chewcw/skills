#!/usr/bin/env python3
"""
Universal Microsoft 365 / Graph device-code login.

Behavior:
  1. Loads a persisted MSAL token cache (access + refresh tokens) if present.
  2. Tries a SILENT token acquisition first (MSAL transparently uses the
     refresh token to mint a new access token if the cached one is expired).
  3. Only if silent acquisition fails (no cached account, or the refresh
     token itself is dead/revoked) does it fall back to an interactive
     DEVICE CODE flow, which requires a human to visit a URL and enter a code.
  4. Whatever the path, on success it persists:
       - the MSAL token cache (cache-file)      -> reusable across runs
       - a small "last result" JSON (result-file) -> easy for a calling
         agent to read the access token without touching MSAL internals
  5. Before blocking on user interaction, it immediately writes the
     verification URL + user code to prompt-file, so a caller that launched
     this script as a background process can pick the code up right away
     instead of waiting for the whole (possibly minutes-long) run to finish.

This script is intentionally harness-agnostic: it does not assume any
particular agent framework, chat tool, or file layout beyond the ones it
creates itself (all default to living in the scripts/.state/ directory).

Usage:
  python3 m365_login.py --client-id <ID> --tenant-id <ID> --scopes "Mail.Read Calendars.ReadWrite"

  # Force a fresh interactive login even if a cached token/account exists:
  python3 m365_login.py --client-id <ID> --tenant-id <ID> --scopes "..." --force-device-flow

Exit codes:
  0 = success (access token available, see result-file)
  1 = failure (see result-file / stderr for details)
  2 = bad invocation (missing required args)
"""
import argparse
import json
import os
import sys
import time

try:
    import msal
except ImportError:
    print(
        "ERROR: the 'msal' package is required, but this doesn't look like an "
        "environment that has it. Don't install msal system-wide — create a "
        "virtual environment next to this script and install it there instead:\n"
        "  python3 -m venv .venv\n"
        "  ./.venv/bin/pip install --quiet msal\n"
        "then re-run this script using ./.venv/bin/python3 instead of python3.",
        file=sys.stderr,
    )
    sys.exit(2)

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
STATE_DIR = os.path.join(SCRIPT_DIR, ".state")
SCOPES_FILE = os.path.join(os.path.dirname(SCRIPT_DIR), "references", "scopes.md")


def load_all_scopes():
    scopes = []
    try:
        with open(SCOPES_FILE, "r") as f:
            for line in f:
                line = line.strip()
                if line.startswith("- "):
                    scopes.append(line[2:].strip())
    except Exception as e:
        eprint(f"Warning: could not load scopes from {SCOPES_FILE}: {e}")
    return scopes


def eprint(*args, **kwargs):
    print(*args, file=sys.stderr, **kwargs)
    sys.stderr.flush()


def log(*args, **kwargs):
    print(*args, **kwargs)
    sys.stdout.flush()


def write_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp_path = path + ".tmp"
    with open(tmp_path, "w") as f:
        json.dump(data, f, indent=2)
    os.replace(tmp_path, path)


def parse_args():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--client-id", default=os.environ.get("M365_CLIENT_ID"),
                   help="Azure AD app (client) ID. Also read from M365_CLIENT_ID.")
    p.add_argument("--tenant-id", default=os.environ.get("M365_TENANT_ID"),
                   help="Azure AD tenant ID (or 'common'/'organizations'/'consumers'). "
                        "Also read from M365_TENANT_ID. Defaults to 'common' if omitted.")
    p.add_argument("--scopes", default=os.environ.get("M365_SCOPES"),
                   help="Space-separated Microsoft Graph scopes, e.g. "
                        "\"Mail.Read Mail.ReadWrite Calendars.ReadWrite User.Read\". "
                        "Also read from M365_SCOPES.")
    p.add_argument("--cache-file", default=os.path.join(STATE_DIR, "token_cache.json"),
                   help="Where the MSAL token cache (access+refresh tokens) is persisted. "
                        "Default: .state/token_cache.json next to this script.")
    p.add_argument("--result-file", default=os.path.join(STATE_DIR, "last_login_result.json"),
                   help="Where the outcome of this run (access token + metadata) is written. "
                        "Default: .state/last_login_result.json next to this script.")
    p.add_argument("--prompt-file", default=os.path.join(STATE_DIR, "device_flow_prompt.json"),
                   help="Where the device-code prompt (URL + code) is written the moment it's "
                        "issued, so a caller polling this file sees it before the run finishes.")
    p.add_argument("--force-device-flow", action="store_true",
                   help="Skip the silent/cached attempt and always do an interactive login.")
    args = p.parse_args()

    if not args.client_id:
        eprint("ERROR: --client-id is required (or set M365_CLIENT_ID).")
        sys.exit(2)
    if not args.scopes:
        eprint("ERROR: --scopes is required (or set M365_SCOPES), "
               "e.g. \"Mail.Read Calendars.ReadWrite User.Read\".")
        sys.exit(2)
    args.scopes = args.scopes.split() if args.scopes else load_all_scopes()
    if not args.scopes:
        eprint("ERROR: --scopes is required (or set M365_SCOPES), or provide references/scopes.md with scopes.")
        sys.exit(2)
    args.tenant_id = args.tenant_id or "common"
    return args


def build_app(args, cache):
    authority = f"https://login.microsoftonline.com/{args.tenant_id}"
    return msal.PublicClientApplication(args.client_id, authority=authority, token_cache=cache)


def save_cache_if_changed(cache, cache_file):
    if cache.has_state_changed:
        try:
            os.makedirs(os.path.dirname(cache_file), exist_ok=True)
            with open(cache_file, "w") as f:
                f.write(cache.serialize())
        except Exception as e:
            eprint(f"Warning: failed to persist token cache to {cache_file}: {e}")


def result_from_msal(result, obtained_via, app, args):
    """Build the small JSON summary written to --result-file."""
    account_username = None
    try:
        accounts = app.get_accounts()
        if accounts:
            account_username = accounts[0].get("username")
    except Exception:
        pass
    # MSAL's silent-acquisition response doesn't always echo back a "scope"
    # field (unlike the device-flow response, which does), so fall back to
    # the scopes that were actually requested for this run. Either way we
    # want this populated so a caller can read it back next time instead of
    # asking the user for scopes again.
    scope = result.get("scope") or args.scopes
    return {
        "status": "success",
        "access_token": result["access_token"],
        "token_type": result.get("token_type", "Bearer"),
        "scope": scope,
        "expires_on": int(time.time()) + int(result.get("expires_in", 0)),
        "account_username": account_username,
        "obtained_via": obtained_via,  # "silent" or "device_flow"
        "updated_at": int(time.time()),
        # Persisted so a caller can reuse these on the next run without
        # having to ask the user for them again.
        "tenant_id": args.tenant_id,
        "client_id": args.client_id,
    }


def main():
    args = parse_args()

    cache = msal.SerializableTokenCache()
    if os.path.exists(args.cache_file):
        try:
            with open(args.cache_file, "r") as f:
                cache.deserialize(f.read())
        except Exception as e:
            eprint(f"Warning: failed to load existing token cache ({e}); starting fresh.")

    app = build_app(args, cache)

    # Clear any stale prompt file from a previous run so a caller never
    # mistakes an old device code for a new one.
    try:
        if os.path.exists(args.prompt_file):
            os.remove(args.prompt_file)
    except Exception:
        pass

    # --- Step 1: try silent acquisition (this transparently refreshes an
    # expired access token using the stored refresh token, if valid) ---
    if not args.force_device_flow:
        accounts = app.get_accounts()
        if accounts:
            log(f"Found cached account: {accounts[0].get('username')}. Trying silent token acquisition...")
            result = app.acquire_token_silent(args.scopes, account=accounts[0])
            if result and "access_token" in result:
                save_cache_if_changed(cache, args.cache_file)
                summary = result_from_msal(result, "silent", app, args)
                write_json(args.result_file, summary)
                log("=== LOGIN_SUCCESS (silent / cached) ===")
                log(json.dumps({k: v for k, v in summary.items() if k != "access_token"}, indent=2))
                return 0
            else:
                log("Cached token could not be silently renewed (refresh token likely expired or "
                    "revoked). Falling back to interactive device-code login.")
        else:
            log("No cached account found. Starting interactive device-code login.")
    else:
        log("--force-device-flow set. Starting interactive device-code login.")

    # --- Step 2: interactive device code flow ---
    flow = app.initiate_device_flow(scopes=args.scopes)
    if "user_code" not in flow:
        err = {
            "status": "error",
            "stage": "initiate_device_flow",
            "error": flow.get("error"),
            "error_description": flow.get("error_description"),
        }
        write_json(args.result_file, err)
        eprint("Failed to create device flow:", flow.get("error"), flow.get("error_description"))
        return 1

    prompt = {
        "verification_uri": flow.get("verification_uri"),
        "user_code": flow.get("user_code"),
        "message": flow.get("message"),
        "expires_at": flow.get("expires_at"),
        "issued_at": int(time.time()),
    }
    write_json(args.prompt_file, prompt)

    log("=== DEVICE CODE LOGIN REQUIRED ===")
    log(f"Visit: {prompt['verification_uri']}")
    log(f"Enter code: {prompt['user_code']}")
    log("Waiting for the user to complete sign-in in a browser...")

    # This call blocks, polling internally at the interval Azure AD specifies,
    # until the user completes login, declines, or the code expires.
    result = app.acquire_token_by_device_flow(flow)

    if result and "access_token" in result:
        save_cache_if_changed(cache, args.cache_file)
        summary = result_from_msal(result, "device_flow", app, args)
        write_json(args.result_file, summary)
        log("=== LOGIN_SUCCESS (device_flow) ===")
        log(json.dumps({k: v for k, v in summary.items() if k != "access_token"}, indent=2))
        return 0
    else:
        err = {
            "status": "error",
            "stage": "acquire_token_by_device_flow",
            "error": (result or {}).get("error"),
            "error_description": (result or {}).get("error_description"),
        }
        write_json(args.result_file, err)
        eprint("=== LOGIN_FAILED ===")
        eprint(json.dumps(err, indent=2))
        return 1


if __name__ == "__main__":
    sys.exit(main())
