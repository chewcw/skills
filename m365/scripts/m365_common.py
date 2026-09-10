"""Shared helpers for the m365 skill scripts.

Contains everything the individual Graph CLI scripts have in common:
  - MSAL import guard (exits with a helpful message if msal is missing)
  - File-path constants (auth result, token cache)
  - load_token_via_msal(): reuse cached MSAL token or fall back to the saved
    access token in last_login_result.json
  - graph_request(): simple authenticated GET against Microsoft Graph

Scripts in this directory should import via:

    from m365_common import load_token_via_msal, graph_request

(run from the skill directory, or ensure `scripts/` is on sys.path).
"""
import json
import os
import sys
import urllib.error
import urllib.request

try:
    import msal
except ImportError:
    print(
        "ERROR: the 'msal' package is required. Don't install msal system-wide — "
        "create a virtual environment next to this script and install it there:",
        file=sys.stderr,
    )
    sys.exit(2)

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
STATE_DIR = os.path.join(SCRIPT_DIR, ".state")
AUTH_FILE = os.path.join(STATE_DIR, "last_login_result.json")
TOKEN_CACHE_FILE = os.path.join(STATE_DIR, "token_cache.json")
GRAPH_BASE = "https://graph.microsoft.com/v1.0"


def load_token_via_msal(scopes=None):
    """Reuse cached MSAL token or fall back to the saved auth result file.

    Resolution order:
      1. MSAL silent acquisition using the persisted token cache and the
         client/tenant/scopes saved in last_login_result.json (refreshes
         expired access tokens transparently via the refresh token).
      2. The raw access_token stored in last_login_result.json.

    Exits with status 1 and a message pointing at m365_login.py if no token
    can be obtained.
    """
    if scopes is None:
        scopes = ["Calendars.Read", "Calendars.ReadWrite", "User.Read"]

    cache = msal.SerializableTokenCache()
    if os.path.exists(TOKEN_CACHE_FILE):
        try:
            with open(TOKEN_CACHE_FILE, "r") as f:
                cache.deserialize(f.read())
        except Exception:
            pass

    # Try to read saved auth result for client/tenant info
    client_id = None
    tenant_id = "common"
    saved_scopes = scopes
    if os.path.exists(AUTH_FILE):
        try:
            with open(AUTH_FILE) as f:
                auth_data = json.load(f)
            client_id = auth_data.get("client_id")
            tenant_id = auth_data.get("tenant_id", "common")
            saved_scopes_raw = auth_data.get("scope", scopes)
            if isinstance(saved_scopes_raw, str):
                saved_scopes = saved_scopes_raw.split()
            elif isinstance(saved_scopes_raw, list) and saved_scopes_raw:
                saved_scopes = saved_scopes_raw
            # MSAL rejects reserved scopes (profile/openid/offline_access) in
            # acquire_token_silent; strip them if a saved scope list contains them.
            reserved = {"profile", "openid", "offline_access"}
            saved_scopes = [s for s in saved_scopes if s not in reserved] or list(scopes)
        except Exception:
            pass

    if not client_id:
        # No client info; fall back to direct token from auth file
        token = _token_from_auth_file()
        if token:
            return token
        print(f"Error: {AUTH_FILE} not found or missing client info. "
              "Run m365_login.py first.", file=sys.stderr)
        sys.exit(1)

    authority = f"https://login.microsoftonline.com/{tenant_id}"
    app = msal.PublicClientApplication(client_id, authority=authority, token_cache=cache)

    # Try silent acquisition first (MSAL handles refresh transparently)
    accounts = app.get_accounts()
    if accounts:
        result = app.acquire_token_silent(saved_scopes, account=accounts[0])
        if result and "access_token" in result:
            return result["access_token"]

    # Fall back to saved access_token from last_login_result.json
    token = _token_from_auth_file()
    if token:
        return token

    print("Error: MSAL silent acquisition failed and no saved token available. "
          "Run m365_login.py first.", file=sys.stderr)
    sys.exit(1)


def _token_from_auth_file():
    """Return the raw access_token from the saved auth result, or None."""
    if not os.path.exists(AUTH_FILE):
        return None
    try:
        with open(AUTH_FILE) as f:
            data = json.load(f)
        return data.get("access_token")
    except Exception:
        return None


def load_token(scopes=None):
    """Unified token loader. Returns access_token string or exits with JSON error."""
    result = load_token_via_msal(scopes=scopes)
    if isinstance(result, dict):
        access_token = result.get("access_token")
    else:
        access_token = result
    if not access_token:
        print(json.dumps({"status":"error","message":"Auth missing or invalid. Check .state/last_login_result.json"}), file=sys.stderr)
        sys.exit(1)
    return access_token


def graph_request(url_path, token):
    """Authenticated GET against Microsoft Graph. Returns parsed JSON, or None on HTTP error."""
    req = urllib.request.Request(
        GRAPH_BASE + url_path,
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req) as resp:
            return json.loads(resp.read())
    except urllib.error.HTTPError as e:
        body = e.read().decode()
        print(f"Graph API error ({e.code}): {body}", file=sys.stderr)
        return None
