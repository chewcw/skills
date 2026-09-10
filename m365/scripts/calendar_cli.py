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
    from m365_common import graph_request, load_token_via_msal, load_token, AUTH_FILE
except ImportError as e:
    print(json.dumps({"status":"error","message":"Failed to import m365_common: " + str(e)}), file=sys.stderr)
    sys.exit(2)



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
    old_stderr = sys.stderr
    sys.stderr = open(os.devnull, "w")
    try:
        token = load_token(scopes=["Calendars.ReadWrite", "User.Read"])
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
    import urllib.parse
    filter_expr = build_filter(args)
    user_path = f"/users/{args.user_id}" if args.user_id not in ("me", "") else "/me"
    base_path = f"{user_path}/calendar/events"
    select_clause = args.select
    expand_clause = ""
    if args.attendee:
        expand_clause = "&$expand=attendees($select=emailAddress,name)"
        if "attendees" not in select_clause:
            select_clause += ",attendees"
    filter_param = f"$filter={urllib.parse.quote(filter_expr)}" if filter_expr else ""
    select_param = f"$select={urllib.parse.quote(select_clause)}"

    all_events = []
    next_link = None
    first = True
    max_pages = 20
    page_count = 0

    while first or next_link:
        first = False
        page_count += 1
        if page_count > max_pages:
            print("Pagination cap reached; stopping.", file=sys.stderr)
            break
        if next_link:
            url_path = next_link.replace("https://graph.microsoft.com/v1.0", "") if next_link.startswith("https://") else next_link
        else:
            parts = [base_path, f"?{select_param}"]
            if filter_param:
                parts.append(f"&{filter_param}")
            if expand_clause:
                parts.append(expand_clause)
            url_path = "".join(parts)
        result_data = graph_request(url_path, token)
        if result_data is None:
            print(json.dumps({"status":"error","subcommand":"search","message":"Graph request failed"}))
            return 1
        events = result_data.get("value", [])
        all_events.extend(events)
        next_link = result_data.get("@odata.nextLink")
        if not next_link:
            break

    attendee_substring = args.attendee.lower() if args.attendee else None
    keyword_substring = args.keyword.lower() if args.keyword else None
    is_teams_filter_str = args.is_teams if args.is_teams else None
    venue_substring = (args.venue or args.location or "").lower()

    matches = []
    for ev in all_events:
        subject = ev.get("subject", "")
        if keyword_substring and keyword_substring not in (subject or "").lower():
            continue
        if attendee_substring:
            attendees = ev.get("attendees", [])
            attendee_str = " ".join(
                f"{a.get('emailAddress',{}).get('address','')} {a.get('name','')}" for a in attendees
            ).lower()
            if attendee_substring not in attendee_str:
                continue
        if is_teams_filter_str is not None:
            ev_is_online = ev.get("isOnlineMeeting", False)
            target = (is_teams_filter_str == "true")
            if bool(ev_is_online) != target:
                continue
        if venue_substring:
            loc_display = ev.get("location", {}).get("displayName", "")
            if venue_substring not in (loc_display or "").lower():
                continue

        start = ev.get("start", {}).get("dateTime", "N/A")
        end = ev.get("end", {}).get("dateTime", "N/A")
        online_meeting = ev.get("onlineMeeting")
        meeting_id = online_meeting.get("id") if isinstance(online_meeting, dict) else None

        join_url_candidates = []
        if isinstance(online_meeting, dict) and online_meeting.get("joinUrl"):
            join_url_candidates.append(online_meeting.get("joinUrl"))
        if ev.get("joinUrl"):
            join_url_candidates.append(ev.get("joinUrl"))
        seen = set()
        unique_candidates = []
        for url in join_url_candidates:
            if url not in seen:
                seen.add(url)
                unique_candidates.append(url)
        join_web_url = unique_candidates[0] if unique_candidates else "N/A"
        location_display = ev.get("location", {}).get("displayName", "N/A")

        user_for_meeting = args.user_id if args.user_id not in ("me", "") else "me"
        if not meeting_id and unique_candidates:
            for candidate_url in unique_candidates:
                try:
                    filter_url = urllib.parse.quote(f"JoinWebUrl eq '{candidate_url}'")
                    online_path = "/me/onlineMeetings" if user_for_meeting == "me" else f"/users/{user_for_meeting}/onlineMeetings"
                    meeting_result = graph_request(f"{online_path}?$filter={filter_url}", token)
                    if meeting_result and meeting_result.get("value"):
                        meeting_id = meeting_result["value"][0].get("id")
                        if meeting_id:
                            break
                except Exception:  # noqa: BLE001, S110
                    pass

        matches.append({
            "title": subject,
            "meeting_id": meeting_id if meeting_id else "",
            "start": start,
            "end": end,
            "join_web_url": join_web_url,
            "location": location_display,
            "isOnlineMeeting": ev.get("isOnlineMeeting", False),
            "attendees": ev.get("attendees", []),
        })

    result = {
        "subcommand": "search",
        "filters_applied": {
            "keyword": args.keyword,
            "start_from": getattr(args, "start_from", None),
            "end_to": getattr(args, "end_to", None),
            "attendee": args.attendee,
            "is_teams_meeting": args.is_teams,
            "venue": args.venue or args.location,
            "user_id": args.user_id,
        },
        "count": len(matches),
        "matches": matches,
        "status": "ok"
    }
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


def resolve_organizer_context(meeting_id, user_path, token):
    import urllib.parse
    ev_path = f"{user_path}/onlineMeetings/{urllib.parse.quote(meeting_id)}"
    data = graph_request(ev_path, token)
    if not isinstance(data, dict):
        return {}
    org_email = ""
    org_id = ""
    parts = data.get("participants")
    if isinstance(parts, dict):
        org = parts.get("organizer") or {}
        if isinstance(org, dict):
            org_email = org.get("upn") or ""
            ident = org.get("identity") or {}
            if isinstance(ident, dict):
                u = ident.get("user") or {}
                if isinstance(u, dict):
                    org_email = org_email or u.get("upn") or u.get("email") or ""
                    org_id = u.get("id") or ""
    return {
        "organizer_email": org_email or data.get("organizer_upn", ""),
        "organizer_id": org_id,
        "title": data.get("subject", ""),
        "start": data.get("startDateTime", ""),
    }


def _pick_recording(items, title_hint):
    if not isinstance(items, list) or not items:
        return {}
    def _name(it):
        if not isinstance(it, dict):
            return ""
        n = it.get("name") or ""
        if not n:
            ri = it.get("remoteItem") or {}
            if isinstance(ri, dict):
                n = ri.get("name") or ""
        return str(n)
    mp4s = [it for it in items if isinstance(it, dict) and _name(it).lower().endswith(".mp4")]
    pool = mp4s or [it for it in items if isinstance(it, dict)]
    if not pool:
        return {}
    hint = (title_hint or "").lower()[:20].strip()
    if not hint:
        return {}
    for it in pool:
        if hint in _name(it).lower():
            return it
    return {}


def find_recording_file(organizer_email, title_hint, token):
    import urllib.parse
    folder = f"/users/{urllib.parse.quote(organizer_email)}/drive/root:/Documents/Recording:/children"
    data = graph_request(folder, token)
    if isinstance(data, dict):
        hit = _pick_recording(data.get("value", []), title_hint)
        if hit:
            return hit
    shared = graph_request("/me/drive/sharedWithMe", token)
    if isinstance(shared, dict):
        hit = _pick_recording(shared.get("value", []), title_hint)
        if hit:
            return hit
    q = (title_hint or "").strip().split()[0] if (title_hint or "").strip() else "Meeting Recording"
    s = graph_request(f"/me/drive/root/search(q='{urllib.parse.quote(q)}')", token)
    if isinstance(s, dict):
        hit = _pick_recording(s.get("value", []), title_hint)
        if hit:
            return hit
    return {}


def build_stream_url(site_host, server_path):
    import urllib.parse
    enc = urllib.parse.quote(server_path, safe='')
    personal = ""
    parts = server_path.split("/")
    if len(parts) >= 3 and parts[1] == "personal":
        personal = f"/personal/{parts[2]}"
    base = f"https://{site_host}{personal}/_layouts/15/stream.aspx"
    return f"{base}?id={enc}&referrer=StreamWebApp.Web&referrerScenario=AddressBarCopied.view"


def _personal_from_email(email):
    local, _, domain = (email or "").strip().lower().partition("@")
    if not local or not domain:
        return ""
    base = f"{local}_{domain}".replace(".", "_").replace("-", "_")
    if base.endswith("_my"):
        return base
    return f"{base}_my"


def _site_host_from_token(token):
    try:
        d = graph_request("/me/drive", token) or {}
        w = d.get("webUrl") or ""
        if w:
            import urllib.parse as _up
            return _up.urlparse(w).netloc
    except Exception:
        pass
    return ""


def _stamp_from_start(start):
    import re
    from datetime import datetime, timedelta
    if not start:
        return ""
    m = re.search(r"(\d{4})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2}):?(\d{2})?", str(start))
    if not m:
        return ""
    y, mo, d, h, mi, s = m.groups()
    try:
        dt = datetime(int(y), int(mo), int(d), int(h), int(mi), int(s or '00')) + timedelta(hours=8)
        return dt.strftime("%Y%m%d_%H%M%S")
    except Exception:
        return f"{y}{mo}{d}_{h}{mi}{s or '00'}"


def _recording_stamp(meeting_id, user_path, token):
    import urllib.parse
    if not meeting_id:
        return ""
    try:
        data = graph_request(f"{user_path}/onlineMeetings/{urllib.parse.quote(meeting_id)}/recordings", token)
    except Exception:
        return ""
    if not isinstance(data, dict):
        return ""
    vals = data.get("value", [])
    if not isinstance(vals, list) or not vals:
        return ""
    first = vals[0] if isinstance(vals[0], dict) else {}
    return _stamp_from_start(first.get("createdDateTime", ""))


def construct_stream_url_direct(org_email, title, start, token, meeting_id="", user_path="/me"):
    host = _site_host_from_token(token)
    if not host:
        return ""
    personal = _personal_from_email(org_email)
    if not personal:
        return ""
    t = (title or "").strip()
    if not t:
        return ""
    stamp = _stamp_from_start(start) or _recording_stamp(meeting_id, user_path, token)
    fname = f"{t}-{stamp}-Meeting Recording.mp4" if stamp else f"{t}-Meeting Recording.mp4"
    server_path = f"/personal/{personal}/Documents/Recording/{fname}"
    return build_stream_url(host, server_path)


def cmd_recordings(args):
    token = args.token
    import urllib.parse
    meeting_id = args.meeting_id
    user_path = f"/users/{args.user_id}" if args.user_id not in ("me", "") else "/me"
    # SharePoint direct path: organizer site -> /Documents/Recording/ -> stream.aspx (no binary-stream endpoint)
    ctx = resolve_organizer_context(meeting_id, user_path, token)
    org_email = (ctx.get("organizer_email") or "").strip() or (None if args.user_id in ("me", "") else args.user_id)
    if not org_email:
        try:
            me = graph_request("/me", token) or {}
            org_email = me.get("mail") or me.get("userPrincipalName") or ""
        except Exception:
            org_email = ""
    if not org_email:
        print(json.dumps({"status":"error","subcommand":"recordings","message":"Could not resolve organizer email","meeting_id":meeting_id}))
        return 1
    item = find_recording_file(org_email, ctx.get("title", ""), token)
    if not item:
        direct = construct_stream_url_direct(org_email, ctx.get("title", ""), ctx.get("start", ""), token, meeting_id, user_path)
        if direct:
            print(json.dumps({"subcommand":"recordings","status":"ok","meeting_id":meeting_id,"recording_url":direct,"source":"constructed"}, indent=2))
            return 0
        print(json.dumps({"status":"error","subcommand":"recordings","message":"Recording file not found in organizer Recording folder","meeting_id":meeting_id}))
        return 1
    import urllib.parse as _up
    web_url = item.get("webUrl") or ""
    if "stream.aspx" in web_url:
        recording_url = web_url
    elif web_url:
        parts = _up.urlparse(web_url)
        host = parts.netloc
        server_path = _up.unquote(parts.path)
        recording_url = build_stream_url(host, server_path) if (host and server_path) else web_url
    else:
        local, _, domain = org_email.partition("@")
        tenant = (domain.split(".")[0] if domain else "tenant")
        host = f"{tenant}-my.sharepoint.com"
        personal = (local.replace(".", "_") + "_" + domain.replace(".", "_")) if domain else local
        server_path = f"/personal/{personal}/Documents/Recording/{item.get('name', '')}"
        recording_url = build_stream_url(host, server_path)
    if not recording_url:
        result = {
            "subcommand":"recordings",
            "status":"ok",
            "message":"Meeting found but no recording URL available",
            "meeting_id":meeting_id,
            "recording_url":"",
        }
        print(json.dumps(result, indent=2))
        return 1
    result = {
        "subcommand":"recordings",
        "status":"ok",
        "meeting_id":meeting_id,
        "recording_url":recording_url,
    }
    print(json.dumps(result, indent=2))
    return 0


def main():
    parser = argparse.ArgumentParser(
        description="M365 Outlook Calendar CLI — manage calendar events, automatic replies, calendar groups, free/busy, and more.\n\n"
        "Usage: python3 calendar_cli.py <subcommand> [options]\n"
        "Requires saved auth from scripts/m365_login.py (checks scripts/.state/last_login_result.json).\n"
        "Subcommands: event | ooof | calendar | freebusy | notifications | search | recordings\n"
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

    # recordings — Resolve recording URL from meeting ID via direct Graph endpoint.
    # Uses /onlineMeetings/{meetingId}/recording (official docs: works with organizer and attendee tokens).
    # No joinWebUrl resolution, no organizer comparison.
    p_recordings = sub.add_parser("recordings", help="Resolve recording URL from meeting ID. Uses direct /onlineMeetings/{meetingId}/recording endpoint (no organizer check). Returns JSON paired with sharepoint-downloader.")
    p_recordings.add_argument("--meeting-id", required=True, metavar="ID", help="Graph onlineMeeting 'id' (GUID) from calendar event onlineMeeting.id.")
    p_recordings.add_argument("--user-id", default="me", metavar="USER", help="Graph user id or email (default: me).")
    p_recordings.set_defaults(func=cmd_recordings)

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
