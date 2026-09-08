#!/usr/bin/env python3
"""
Get or set Outlook "Automatic Replies" (out-of-office) settings via
Microsoft Graph.

This script does NOT perform any login itself. It expects a valid
Microsoft Graph access token (scope: MailboxSettings.ReadWrite) to already
exist, obtained separately (e.g. via the companion m365-device-login skill).
Pass the token in with --access-token, or point --token-file at any JSON
file containing an "access_token" field (this includes the
last_login_result.json produced by the m365-device-login skill), or set
the GRAPH_ACCESS_TOKEN environment variable.

This mailbox is fixed to UTC+08:00 (Malaysia/Singapore) and a Monday-Friday
work week. For --status scheduled, the reply message is always generated
automatically as "I am out of office and will be back on <next working
day after --end, skipping weekends>" -- no --message needed or accepted
for that case.

Uses only the Python standard library (urllib) -- no extra packages to
install.

Usage:
  # Check current automatic-reply settings
  python3 outlook_auto_reply.py --token-file /path/to/last_login_result.json get

  # Schedule an out-of-office for a date range (message + timezone are automatic)
  python3 outlook_auto_reply.py --token-file /path/to/last_login_result.json set \\
      --status scheduled \\
      --start 2026-08-25 --end 2026-08-25 \\
      --external-audience all

  # Turn automatic replies off
  python3 outlook_auto_reply.py --token-file /path/to/last_login_result.json set --status disabled

  # Turn on with no end date (message is not automatic here; provide one)
  python3 outlook_auto_reply.py --token-file /path/to/last_login_result.json set \\
      --status alwaysEnabled --message "Please contact my manager for anything urgent."

Exit codes:
  0 = success
  1 = Graph API error (see printed response / last_operation_result.json)
  2 = bad invocation (missing/invalid args)
"""
import argparse
import html
import json
import os
import sys
import urllib.error
import urllib.request
from datetime import date, timedelta

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
GRAPH_BASE = "https://graph.microsoft.com/v1.0"

# This mailbox's fixed settings: UTC+08:00 (covers Malaysia/Singapore), and a
# Monday-Friday work week. Graph's dateTimeTimeZone resource needs a named
# time zone rather than a raw offset, so "+08:00" is represented by this
# Windows time zone ID.
DEFAULT_TIMEZONE = "Singapore Standard Time"
WORKING_WEEKDAYS = {0, 1, 2, 3, 4}  # Monday=0 ... Sunday=6


def eprint(*args, **kwargs):
    print(*args, file=sys.stderr, **kwargs)


def write_result(path, data):
    tmp_path = path + ".tmp"
    with open(tmp_path, "w") as f:
        json.dump(data, f, indent=2)
    os.replace(tmp_path, path)


def resolve_access_token(args):
    if args.access_token:
        return args.access_token
    if args.token_file:
        try:
            with open(args.token_file) as f:
                data = json.load(f)
        except Exception as e:
            eprint(f"ERROR: could not read --token-file {args.token_file}: {e}")
            sys.exit(2)
        token = data.get("access_token")
        if not token:
            eprint(f"ERROR: no 'access_token' field found in {args.token_file}.")
            sys.exit(2)
        return token
    env_token = os.environ.get("GRAPH_ACCESS_TOKEN")
    if env_token:
        return env_token
    eprint("ERROR: no access token provided. Use --access-token, --token-file, "
           "or set GRAPH_ACCESS_TOKEN. Obtain one first via the m365-device-login skill.")
    sys.exit(2)


def graph_request(method, url, access_token, body=None):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Authorization", f"Bearer {access_token}")
    req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            status = resp.status
            raw = resp.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        status = e.code
        raw = e.read().decode("utf-8", errors="replace")
    except urllib.error.URLError as e:
        eprint(f"ERROR: could not reach {url}: {e.reason}")
        eprint("Check network connectivity to graph.microsoft.com (proxy/firewall rules, DNS).")
        sys.exit(1)
    try:
        parsed = json.loads(raw) if raw else None
    except json.JSONDecodeError:
        parsed = None
    return status, parsed, raw


def to_html_body(message, already_html):
    """Wrap plain text in a minimal HTML body, or pass through if the
    caller says it's already valid HTML (also fixes the missing '<' bug
    present in the original ad-hoc script this skill replaces)."""
    if already_html:
        return message
    escaped = html.escape(message).replace("\n", "<br>")
    return f"<html><body><p>{escaped}</p></body></html>"


def normalize_datetime(value, end_of_day=False):
    """Accept either a bare date (YYYY-MM-DD) or a full ISO datetime.
    Graph's dateTimeTimeZone resource wants a 'YYYY-MM-DDTHH:MM:SS[.ffffff]'
    string with no timezone offset (the offset is carried separately in the
    'timeZone' field)."""
    if len(value) == 10:  # YYYY-MM-DD
        return f"{value}T23:59:59.0000000" if end_of_day else f"{value}T00:00:00.0000000"
    return value


def parse_date_only(value):
    """Take the date portion of a 'YYYY-MM-DD' or 'YYYY-MM-DD...' string."""
    return date.fromisoformat(value[:10])


def next_working_day(d):
    """First day after d that falls on a working weekday (Mon-Fri)."""
    nd = d + timedelta(days=1)
    while nd.weekday() not in WORKING_WEEKDAYS:
        nd += timedelta(days=1)
    return nd


def ordinal(n):
    if 11 <= (n % 100) <= 13:
        suffix = "th"
    else:
        suffix = {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suffix}"


def format_return_date(d):
    return f"{ordinal(d.day)} of {d.strftime('%B')}"


def build_auto_message(end_date_str):
    """The fixed reply text: back on the next working day after the last
    day of absence (--end), skipping weekends."""
    end_date = parse_date_only(end_date_str)
    return_date = next_working_day(end_date)
    return f"I am out of office and will be back on {format_return_date(return_date)}"


def cmd_get(args):
    access_token = resolve_access_token(args)
    url = f"{GRAPH_BASE}/{args.user}/mailboxSettings"
    status, parsed, raw = graph_request("GET", url, access_token)
    result = {"action": "get", "http_status": status}
    if status == 200 and parsed is not None:
        result["status_ok"] = True
        result["automaticRepliesSetting"] = parsed.get("automaticRepliesSetting")
    else:
        result["status_ok"] = False
        result["response"] = parsed if parsed is not None else raw
    write_result(os.path.join(SCRIPT_DIR, "last_operation_result.json"), result)
    print(json.dumps(result, indent=2))
    return 0 if result["status_ok"] else 1


def cmd_set(args):
    if args.status == "scheduled" and (not args.start or not args.end):
        eprint("ERROR: --start and --end are required when --status scheduled.")
        return 2

    if args.status == "scheduled":
        if args.message or args.internal_message or args.external_message:
            print("Note: --message/--internal-message/--external-message are ignored for "
                  "--status scheduled — the reply text is always the fixed "
                  "'back on <next working day>' message.")
        auto_message = build_auto_message(args.end)
        internal_raw = auto_message
        external_raw = auto_message
        print(f"Auto-generated message: {auto_message!r}")
    else:
        if not args.message and not args.internal_message and not args.external_message:
            eprint("ERROR: provide --message (used for both), or --internal-message / "
                   "--external-message individually.")
            return 2
        internal_raw = args.internal_message or args.message
        external_raw = args.external_message or args.message

    setting = {
        "status": args.status,
        "externalAudience": args.external_audience,
        "internalReplyMessage": to_html_body(internal_raw, args.raw_html),
        "externalReplyMessage": to_html_body(external_raw, args.raw_html),
    }

    if args.status == "scheduled":
        setting["scheduledStartDateTime"] = {
            "dateTime": normalize_datetime(args.start, end_of_day=False),
            "timeZone": args.timezone,
        }
        setting["scheduledEndDateTime"] = {
            "dateTime": normalize_datetime(args.end, end_of_day=True),
            "timeZone": args.timezone,
        }

    payload = {"automaticRepliesSetting": setting}
    access_token = resolve_access_token(args)
    url = f"{GRAPH_BASE}/{args.user}/mailboxSettings"

    print("PATCH", url)
    print("Payload:", json.dumps(payload, indent=2))

    status, parsed, raw = graph_request("PATCH", url, access_token, body=payload)
    result = {"action": "set", "http_status": status, "requested": payload}
    if status == 200 and parsed is not None:
        result["status_ok"] = True
        result["automaticRepliesSetting"] = parsed.get("automaticRepliesSetting")
    else:
        result["status_ok"] = False
        result["response"] = parsed if parsed is not None else raw

    write_result(os.path.join(SCRIPT_DIR, "last_operation_result.json"), result)
    print("Status:", status)
    print(json.dumps(result.get("automaticRepliesSetting") or result.get("response"), indent=2))
    return 0 if result["status_ok"] else 1


def parse_args():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--access-token", help="Graph access token. Also read from GRAPH_ACCESS_TOKEN.")
    p.add_argument("--token-file",
                   help="Path to a JSON file containing an 'access_token' field "
                        "(e.g. the m365-device-login skill's last_login_result.json).")
    p.add_argument("--user", default="me",
                   help="Whose mailbox to target: 'me' (default, the signed-in user) or a "
                        "specific UPN/email/object-id for a shared mailbox you have delegated "
                        "access to, e.g. 'shared@contoso.com'.")

    sub = p.add_subparsers(dest="command", required=True)

    sub.add_parser("get", help="Show the current automatic-replies configuration.")

    set_p = sub.add_parser("set", help="Update the automatic-replies configuration.")
    set_p.add_argument("--status", required=True, choices=["disabled", "alwaysEnabled", "scheduled"],
                        help="disabled = off. alwaysEnabled = on with no end date. "
                             "scheduled = on for a specific date range (requires --start/--end).")
    set_p.add_argument("--message", help="Reply text for --status alwaysEnabled/disabled only. "
                                          "Ignored for --status scheduled, which always uses the "
                                          "fixed 'back on <next working day>' message.")
    set_p.add_argument("--internal-message", help="Same as --message but internal-only "
                                                   "(alwaysEnabled/disabled only).")
    set_p.add_argument("--external-message", help="Same as --message but external-only "
                                                   "(alwaysEnabled/disabled only).")
    set_p.add_argument("--raw-html", action="store_true",
                        help="Treat message text as already-valid HTML instead of plain text "
                             "to be wrapped/escaped.")
    set_p.add_argument("--external-audience", default="all", choices=["none", "contactsOnly", "all"],
                        help="Who outside the org gets the external reply. Default: all.")
    set_p.add_argument("--start", help="Start date/time for --status scheduled. "
                                        "'YYYY-MM-DD' or a full ISO datetime.")
    set_p.add_argument("--end", help="End date/time for --status scheduled. "
                                      "'YYYY-MM-DD' or a full ISO datetime.")
    set_p.add_argument("--timezone", default=DEFAULT_TIMEZONE,
                        help=f"Time zone name for --start/--end. Defaults to "
                             f"'{DEFAULT_TIMEZONE}' (UTC+08:00, Malaysia/Singapore) — "
                             f"override only if this mailbox is ever in a different zone.")

    return p.parse_args()


def main():
    args = parse_args()
    if args.command == "get":
        return cmd_get(args)
    elif args.command == "set":
        return cmd_set(args)
    return 2


if __name__ == "__main__":
    sys.exit(main())
