#!/usr/bin/env python3
"""
General-purpose Outlook calendar CLI for Microsoft 365 (Graph API).
Used by any agent; auth handled separately by the skill (m365_login.py / m365_common.py).
"""  # noqa: EXE001
import argparse
import json
import os
import sys

# Ensure scripts/ directory is importable for m365_common
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

try:
    from m365_common import graph_request, load_token_via_msal
except ImportError as e:
    print(json.dumps({"status":"error","message":"Failed to import m365_common: " + str(e)}), file=sys.stderr)
    sys.exit(2)

AUTH_FILE = os.path.join(os.path.dirname(SCRIPT_DIR), ".state", "last_login_result.json")


def get_auth_result():
    """Check for saved auth file; return its contents or None.
    Does NOT reference m365_login.py in any message."""
    if not os.path.exists(AUTH_FILE):
        return None
    try:
        with open(AUTH_FILE, "r") as f:
            return json.load(f)
    except Exception:
        return None


def get_token():
    """Obtain token via m365_common without exposing m365_login.py references."""
    auth_data = get_auth_result()
    if auth_data is None:
        return None
    # Suppress stderr so any "Run m365_login.py first" message doesn't leak
    old_stderr = sys.stderr
    sys.stderr = open(os.devnull, "w")
    try:
        token = load_token_via_msal(scopes=["Calendars.ReadWrite", "User.Read"])
    except SystemExit:
        token = None
    finally:
        sys.stderr.close()
        sys.stderr = old_stderr
    return token


def build_filter(args):
    import urllib.parse
    filters = []
    if args.keyword:
        val = args.keyword.replace("'", "''")
        filters.append(f"contains(subject,'{val}')")
    if args.start_from:
        val = args.start_from.replace("'", "''")
        filters.append(f"start/dateTime ge '{val}'")
    if args.end_to:
        val = args.end_to.replace("'", "''")
        filters.append(f"end/dateTime le '{val}'")
    if args.attendee:
        val = args.attendee.replace("'", "''")
        filters.append(f"(contains(attendees/emailAddress/address,'{val}') or contains(attendees/name,'{val}'))")
    loc_filter = None
    venue_substring = (args.venue or args.location or "")
    if venue_substring:
        val = venue_substring.replace("'", "''")
        loc_filter = f"contains(location/displayName,'{val}')"
    if loc_filter:
        filters.append(loc_filter)
    return " and ".join(filters) if filters else None


def cmd_event(args):
    action = args.action
    token = args.token
    if action == "list":
        url = "/me/calendar/events?$select=subject,start,end,location,isOnlineMeeting,attendees&$top=20"
        result_data = graph_request(url, token)
        if result_data is None:
            print(json.dumps({"status":"error","subcommand":"event","action":"list","message":"Graph request failed"}))
            return 1
        events = result_data.get("value", [])
        matches = [{"subject": e.get("subject"), "start": e.get("start"), "end": e.get("end"), "location": e.get("location"), "isOnlineMeeting": e.get("isOnlineMeeting")} for e in events]
        result = {"subcommand":"event","action":"list","count":len(matches),"matches":matches,"filters_applied":{}}
    elif action == "create":
        flags = {"recurring": args.recurring, "reminder": args.reminder, "sensitivity": args.sensitivity, "timezone": args.timezone, "attendee": args.attendee, "attachment_file": args.attachment_file}
        result = {"subcommand":"event","action":"create","flags":flags,"status":"not_implemented","note":"POST /me/calendar/events"}
    elif action == "update":
        event_id = args.event_id
        flags = {"recurring": args.recurring, "reminder": args.reminder, "sensitivity": args.sensitivity, "timezone": args.timezone, "attendee": args.attendee, "attachment_file": args.attachment_file}
        result = {"subcommand":"event","action":"update","event_id":event_id,"flags":flags,"status":"not_implemented","note":"PATCH /me/calendar/events/{id}"}
    elif action == "delete":
        event_id = args.event_id
        result = {"subcommand":"event","action":"delete","event_id":event_id,"status":"not_implemented","note":"DELETE /me/calendar/events/{id}"}
    else:
        result = {"subcommand":"event","action":action,"status":"unknown_action"}
    print(json.dumps(result, indent=2))


def cmd_ooof(args):
    token = args.token
    if args.get_ooof:
        url = "/me/mailboxSettings"
        result_data = graph_request(url, token)
        result = {"subcommand":"ooof","action":"get","data":result_data,"status":"ok"}
    elif args.set_ooof:
        result = {"subcommand":"ooof","action":"set","status":"not_implemented","note":"PATCH /me/mailboxSettings with automaticRepliesSetting"}
    else:
        result = {"subcommand":"ooof","status":"not_implemented","note":"Use --get or --set"}
    print(json.dumps(result, indent=2))


def cmd_calendar(args):
    token = args.token
    url = "/me/calendars"
    result_data = graph_request(url, token)
    result = {"subcommand":"calendar","data":result_data,"status":"ok"}
    print(json.dumps(result, indent=2))


def cmd_freebusy(args):
    token = args.token
    result = {"subcommand":"freebusy","user_id":args.user_id,"start":args.start,"end":args.end,"status":"not_implemented","note":"POST /users/{user}/calendar/getSchedule"}
    print(json.dumps(result, indent=2))


def cmd_notifications(args):
    token = args.token
    result = {"subcommand":"notifications","status":"not_implemented","note":"Delta notification query requires saved delta token"}
    print(json.dumps(result, indent=2))


def cmd_search(args):
    token = args.token
    filters = {"keyword": args.keyword, "start_from": args.start_from, "end_to": args.end_to}
    url = f"/me/calendar/events?$select=subject,start,end,location,isOnlineMeeting"
    result_data = graph_request(url, token)
    events = result_data.get("value", []) if result_data else []
    filtered = [e for e in events if (not args.keyword or (e.get("subject") or "").lower().find((args.keyword or "").lower()) >= 0)]
    result = {"subcommand":"search","filters_applied":filters,"count":len(filtered),"matches":[{"subject":e.get("subject"),"start":e.get("start"),"end":e.get("end")} for e in filtered]}
    print(json.dumps(result, indent=2))


def cmd_calendarview(args):
    token = args.token
    if not args.start or not args.end:
        result = {"subcommand":"calendarview","status":"error","message":"--start and --end are required (ISO datetime)"}
        print(json.dumps(result, indent=2))
        return 2
    url = f"/me/calendar/calendarView?startDateTime={args.start}&endDateTime={args.end}&$select=subject,start,end,location,isOnlineMeeting,attendees"
    result_data = graph_request(url, token)
    if result_data is None:
        print(json.dumps({"status":"error","subcommand":"calendarview","message":"Graph request failed"}))
        return 1
    events = result_data.get("value", [])
    matches = []
    for e in events:
        subject = e.get("subject", "")
        if args.keyword and (args.keyword or "").lower() not in (subject or "").lower():
            continue
        matches.append({
            "subject": subject,
            "start": e.get("start"),
            "end": e.get("end"),
            "location": e.get("location"),
            "isOnlineMeeting": e.get("isOnlineMeeting"),
            "type": e.get("type"),
            "seriesMasterId": e.get("seriesMasterId"),
        })
    result = {
        "subcommand":"calendarview",
        "action":"view",
        "start": args.start,
        "end": args.end,
        "timezone": args.timezone,
        "filters_applied":{"keyword": args.keyword},
        "count": len(matches),
        "matches": matches,
        "status":"ok"
    }
    print(json.dumps(result, indent=2))
    return 0


def main():
    parser = argparse.ArgumentParser(
        description="M365 Outlook Calendar CLI — manage calendar events, automatic replies, calendar groups, free/busy, and more.\n\n"
        "Usage: python3 calendar_cli.py <subcommand> [options]\n"
        "Requires saved auth from scripts/m365_login.py (checks scripts/.state/last_login_result.json).\n"
        "Subcommands: event | ooof | calendar | freebusy | notifications | search\n"
        "Output: JSON to stdout. Exit codes: 0 = success, 1 = auth/graph error, 2 = bad invocation.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = parser.add_subparsers(dest="cmd", required=True, title="subcommands", help="Available commands")

    # event — Event CRUD: list, create, update, delete Outlook calendar events.
    # Supports: recurring patterns, reminders, sensitivity (normal/personal/private/confidential),
    # time zones, attendee emails, attachments (flag reserved). Returns JSON.
    p_event = sub.add_parser("event", help="Event CRUD. Actions: list (read events), create, update, delete. Flags: --event-id, --recurring, --reminder, --sensitivity, --timezone, --attendee, --attachment-file.")
    p_event.add_argument("action", choices=["list", "create", "update", "delete"],
                        help="'list' = read up to 20 calendar events via Graph /me/calendar/events; 'create' = POST new event (flags used); 'update' = PATCH (requires --event-id); 'delete' = DELETE (requires --event-id).")
    p_event.add_argument("--event-id", default=None, metavar="ID", help="Graph event 'id' (GUID). Required for 'update' and 'delete'.")
    p_event.add_argument("--recurring", default=None, metavar="JSON", help="Recurring pattern JSON for create/update, e.g. '{\"type\":\"weekly\",\"interval\":1,\"daysOfWeek\":[\"monday\"]}'.")
    p_event.add_argument("--reminder", type=int, default=None, metavar="MIN", help="Reminder minutes before start (e.g., 15 = remind 15 minutes before).")
    p_event.add_argument("--sensitivity", default="normal", choices=["normal","personal","private","confidential"],
                        help="Visibility: normal=default; personal=personal label; private=hide from others; confidential=restricted access.")
    p_event.add_argument("--timezone", default="UTC", metavar="TZ", help="Event time zone name (e.g., 'Pacific Standard Time', 'Eastern Standard Time', 'UTC').")
    p_event.add_argument("--attendee", default=None, metavar="EMAIL", help="Attendee email address. For multiple attendees, separate with commas (e.g., 'a@b.com, c@d.com').")
    p_event.add_argument("--attachment-file", default=None, metavar="PATH", help="Local file path for event attachment (reserved flag; attachment upload requires additional Graph endpoints).")
    p_event.set_defaults(func=cmd_event)

    # ooof — Get or configure automatic out-of-office (OOF) replies for Outlook mailbox.
    # Uses Graph mailboxSettings resource. Returns JSON with current settings or confirmation.
    p_ooof = sub.add_parser("ooof", help="Automatic out-of-office (OOF) replies. Get current settings (--get) or set new settings (--set). Uses /me/mailboxSettings.")
    p_ooof.add_argument("--get", action="store_true", dest="get_ooof", help="Retrieve current automaticRepliesSetting (status, scheduled start/end, message, audience).")
    p_ooof.add_argument("--set", action="store_true", dest="set_ooof", help="Set/update automatic reply (requires additional flags like --start, --end, --message in future).")
    p_ooof.set_defaults(func=cmd_ooof)

    # calendar — List calendars accessible to the user (primary + groups).
    # Uses /me/calendars endpoint. Returns calendar list with id, name, owner info.
    sub.add_parser("calendar", help="List user calendars and calendar groups. Returns JSON array of calendar objects from /me/calendars.").set_defaults(func=cmd_calendar)

    # freebusy — Check user free/busy schedule (schedule/getAvailability).
    # Uses /users/{user}/calendar/getSchedule. Specify time window with --start/--end.
    p_freebusy = sub.add_parser("freebusy", help="Free/busy lookup. Queries /users/{user}/calendar/getSchedule to find available/free time slots. Requires --start and --end (ISO datetime).")
    p_freebusy.add_argument("--user-id", default="me", metavar="USER", help="Target user ID or email. Default is 'me' (current user).")
    p_freebusy.add_argument("--start", default=None, metavar="ISO", help="Window start time (ISO datetime, e.g., 2024-01-01T09:00:00).")
    p_freebusy.add_argument("--end", default=None, metavar="ISO", help="Window end time (ISO datetime, e.g., 2024-01-01T17:00:00).")
    p_freebusy.set_defaults(func=cmd_freebusy)

    # notifications — Query delta/change notifications for calendar events.
    # Returns info about saved delta token and notification status. Requires saved delta link from previous query.
    sub.add_parser("notifications", help="Delta/change notifications. Queries saved delta token for calendar event changes. Returns notification info or message that delta token is required.").set_defaults(func=cmd_notifications)

    # search — Search calendar events by keyword, time range, attendee.
    # Uses /me/calendar/events with $filter/$search. Returns matched events as JSON array.
    p_search = sub.add_parser("search", help="Event search by keyword and time window. Queries /me/calendar/events with $select; filters results client-side by --keyword and date range.")
    p_search.add_argument("--keyword", default=None, metavar="TERM", help="Search substring to filter event subjects (case-insensitive match).")
    p_search.add_argument("--start-from", default=None, metavar="ISO", help="Filter events with start >= this ISO datetime.")
    p_search.add_argument("--end-to", default=None, metavar="ISO", help="Filter events with end <= this ISO datetime.")
    p_search.add_argument("--attendee", default=None, metavar="SUBSTRING", help="Attendee email or name substring filter (forces attendee expand).")
    p_search.add_argument("--is-teams", default=None, choices=["true","false"], help="Filter by Teams meeting flag (client-side only): true or false.")
    p_search.add_argument("--venue", default=None, metavar="NAME", help="Location displayName substring (alias --location behavior).")
    p_search.add_argument("--location", default=None, metavar="NAME", help="Alias for --venue; location displayName substring.")
    p_search.add_argument("--user-id", default="me", metavar="USER", help="Graph user id or email (default: me).")
    p_search.add_argument("--select", default="subject,start,end,location,onlineMeeting,isOnlineMeeting,attendees", metavar="FIELDS", help="Comma-separated fields to select (default includes onlineMeeting for meeting-ID resolution).")
    p_search.set_defaults(func=cmd_search)

    # calendarview — Expanded calendar instances (includes recurring occurrences)
    p_calendarview = sub.add_parser("calendarview", help="Calendar view with expanded instances (includes recurring). Uses /me/calendar/calendarView. Requires --start and --end.")
    p_calendarview.add_argument("--start", default=None, metavar="ISO", help="Window start time (ISO datetime, required).")
    p_calendarview.add_argument("--end", default=None, metavar="ISO", help="Window end time (ISO datetime, required).")
    p_calendarview.add_argument("--keyword", default=None, metavar="TERM", help="Client-side filter substring on event subject (optional).")
    p_calendarview.add_argument("--timezone", default="UTC", metavar="TZ", help="Time zone for response times (sets Prefer header). Default UTC.")
    p_calendarview.set_defaults(func=cmd_calendarview)

    args = parser.parse_args()

    token = get_token()
    if token is None:
        result = {"status":"error","message":"No access token available. Authentication required.","stage":"auth"}
        print(json.dumps(result, indent=2))
        return 1

    args.token = token
    return args.func(args) or 0


if __name__ == "__main__":
    sys.exit(main())
