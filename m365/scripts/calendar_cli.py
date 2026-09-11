#!/usr/bin/env python3
"""
General-purpose Outlook calendar CLI for Microsoft 365 (Graph API).
Used by any agent; auth handled separately by the skill (m365_login.py / m365_common.py).
"""  # noqa: EXE001
import argparse
import json
import os
import sys
import urllib.request
import urllib.error
import urllib.parse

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
        token = load_token(scopes=["Calendars.ReadWrite", "Mail.Send", "User.Read"])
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
        url = "/me/calendar/events?$select=id,subject,start,end,location,isOnlineMeeting,attendees,webLink&$top=20"
        result_data = graph_request(url, token)
        if result_data is None:
            print(json.dumps({"status":"error","subcommand":"event","action":"list","message":"Graph request failed"}))
            return 1
        events = result_data.get("value", [])
        matches = [{"event_id": e.get("id", ""), "subject": e.get("subject"), "start": e.get("start"), "end": e.get("end"), "location": e.get("location"), "isOnlineMeeting": e.get("isOnlineMeeting"), "outlook_url": e.get("webLink", "")} for e in events]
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
            "event_id": ev.get("id", ""),
            "title": subject,
            "meeting_id": meeting_id if meeting_id else "",
            "start": start,
            "end": end,
            "join_web_url": join_web_url,
            "location": location_display,
            "isOnlineMeeting": ev.get("isOnlineMeeting", False),
            "attendees": ev.get("attendees", []),
            "outlook_url": ev.get("webLink", ""),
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


def _message_fields():
    return "id,conversationId,parentFolderId,subject,from,sender,toRecipients,ccRecipients,bccRecipients,receivedDateTime,sentDateTime,isRead,isDraft,importance,hasAttachments,categories,body,bodyPreview,uniqueBody,flag,webLink"

def cmd_mail(args):
    # Schedule-send email using singleValueExtendedProperties (SingleSendReceive)
    # Extended with list/get/search branches via args.action
    token = args.token
    action = getattr(args, 'mail_action', getattr(args, 'action', 'schedule'))
    select_clause = _message_fields()
    if action == 'schedule':
        payload = {
            "subject": args.subject,
            "body": {"contentType": "HTML", "content": args.body or ""},
            "toRecipients": [{"emailAddress": {"address": args.to, "name": args.to}}],
        }
        if args.draft:
            pass
        elif args.send_at:
            payload["singleValueExtendedProperties"] = [
                {
                    "id": "String {66f3a34c-4fc9-462e-a9aa-3ad34c142aa7} Name SingleSendReceive",
                    "value": args.send_at,
                }
            ]
        req = urllib.request.Request(
            "https://graph.microsoft.com/v1.0/me/messages",
            data=json.dumps(payload).encode(),
            headers={"Authorization":"Bearer "+token,"Content-Type":"application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req) as r:
                resp = json.loads(r.read())
        except urllib.error.HTTPError as e:
            body = e.read().decode()
            print(json.dumps({"status":"error","subcommand":"mail","message":"Graph API error: "+str(e.code),"response":body}), file=sys.stderr)
            return 1
        result = {
            "subcommand":"mail","action":"schedule",
            "status":"ok",
            "message_id": resp.get("id"),
            "isDraft": resp.get("isDraft"),
            "subject": args.subject,
            "to": args.to,
            "send_at": args.send_at,
            "draft": args.draft,
        }
        print(json.dumps(result, indent=2))
        return 0
    elif action == 'list':
        top = args.top or 20
        url_path = f"/me/messages?$select={select_clause}&$top={top}"
        result_data = graph_request(url_path, token)
        if result_data is None:
            print(json.dumps({"status":"error","subcommand":"mail","action":"list","message":"Graph request failed"}))
            return 1
        messages = result_data.get("value", [])
        matches = []
        for m in messages:
            matches.append({
                "message_id": m.get("id"),
                "conversationId": m.get("conversationId"),
                "parentFolderId": m.get("parentFolderId"),
                "subject": m.get("subject"),
                "from": m.get("from",{}),
                "toRecipients": m.get("toRecipients",[]),
                "receivedDateTime": m.get("receivedDateTime"),
                "sentDateTime": m.get("sentDateTime"),
                "isRead": m.get("isRead"),
                "isDraft": m.get("isDraft"),
                "importance": m.get("importance"),
                "hasAttachments": m.get("hasAttachments"),
                "categories": m.get("categories",[]),
                "bodyPreview": m.get("bodyPreview"),
                "body": m.get("body"),
                "uniqueBody": m.get("uniqueBody"),
                "sender": m.get("sender",{}),
                "flag": m.get("flag",{}),
                "webLink": m.get("webLink"),
            })
        result = {"subcommand":"mail","action":"list","count":len(matches),"matches":matches,"status":"ok"}
        print(json.dumps(result, indent=2))
        return 0
    elif action == 'get':
        msg_id = args.message_id
        url_path = f"/me/messages/{msg_id}?$select={select_clause}"
        result_data = graph_request(url_path, token)
        if result_data is None:
            print(json.dumps({"status":"error","subcommand":"mail","action":"get","message":"Graph request failed"}))
            return 1
        m = result_data
        result = {
            "subcommand":"mail","action":"get",
            "message_id": m.get("id"),
            "conversationId": m.get("conversationId"),
            "parentFolderId": m.get("parentFolderId"),
            "subject": m.get("subject"),
            "from": m.get("from",{}),
            "toRecipients": m.get("toRecipients",[]),
            "receivedDateTime": m.get("receivedDateTime"),
            "sentDateTime": m.get("sentDateTime"),
            "isRead": m.get("isRead"),
            "isDraft": m.get("isDraft"),
            "importance": m.get("importance"),
            "hasAttachments": m.get("hasAttachments"),
            "categories": m.get("categories",[]),
            "bodyPreview": m.get("bodyPreview"),
            "body": m.get("body"),
            "uniqueBody": m.get("uniqueBody"),
            "sender": m.get("sender",{}),
            "flag": m.get("flag",{}),
            "webLink": m.get("webLink"),
            "status":"ok",
        }
        print(json.dumps(result, indent=2))
        return 0
    elif action == 'search':
        # Build OData filter for messages
        filter_parts = []
        if args.keyword:
            val = args.keyword.replace("'","''")
            filter_parts.append(f"contains(subject,'{val}')")
        if args.from_email:
            val = args.from_email.replace("'","''")
            filter_parts.append(f"contains(from/emailAddress/address,'{val}')")
        if args.received_after:
            val = args.received_after
            filter_parts.append(f"receivedDateTime ge '{val}'")
        if args.received_before:
            val = args.received_before
            filter_parts.append(f"receivedDateTime le '{val}'")
        if args.is_read:
            val = args.is_read  # 'true' or 'false'
            filter_parts.append(f"isRead eq {val}")
        filter_expr = " and ".join(filter_parts) if filter_parts else None
        select_param = urllib.parse.quote(select_clause)
        filter_param = f"$filter={urllib.parse.quote(filter_expr)}" if filter_expr else ""
        base = f"/me/messages?$select={select_param}"
        if filter_param:
            url_path = base + "&" + filter_param
        else:
            url_path = base
        if args.top:
            url_path += f"&$top={args.top}"
        result_data = graph_request(url_path, token)
        if result_data is None:
            print(json.dumps({"status":"error","subcommand":"mail","action":"search","message":"Graph request failed"}))
            return 1
        messages = result_data.get("value", [])
        matches = []
        for m in messages:
            matches.append({
                "message_id": m.get("id"),
                "conversationId": m.get("conversationId"),
                "parentFolderId": m.get("parentFolderId"),
                "subject": m.get("subject"),
                "from": m.get("from",{}),
                "toRecipients": m.get("toRecipients",[]),
                "receivedDateTime": m.get("receivedDateTime"),
                "sentDateTime": m.get("sentDateTime"),
                "isRead": m.get("isRead"),
                "isDraft": m.get("isDraft"),
                "importance": m.get("importance"),
                "hasAttachments": m.get("hasAttachments"),
                "categories": m.get("categories",[]),
                "bodyPreview": m.get("bodyPreview"),
                "body": m.get("body"),
                "uniqueBody": m.get("uniqueBody"),
                "sender": m.get("sender",{}),
                "flag": m.get("flag",{}),
                "webLink": m.get("webLink"),
            })
        result = {
            "subcommand":"mail","action":"search",
            "filters_applied":{"keyword":args.keyword,"from_email":args.from_email,"received_after":args.received_after,"received_before":args.received_before,"is_read":args.is_read},
            "count":len(matches),
            "matches":matches,
            "status":"ok",
        }
        print(json.dumps(result, indent=2))
        return 0
    elif action == 'update':
        msg_id = args.message_id
        payload = {}
        if args.is_read is not None:
            payload["isRead"] = (args.is_read == "true")
        if args.categories is not None:
            payload["categories"] = [c.strip() for c in args.categories.split(",") if c.strip()]
        if args.flag_status is not None:
            payload["flag"] = {"flagStatus": args.flag_status}
        if args.importance is not None:
            payload["importance"] = args.importance
        if not payload:
            print(json.dumps({"status":"error","subcommand":"mail","action":"update","message":"No update fields provided (use --is-read)"}), file=sys.stderr)
            return 2
        req = urllib.request.Request(
            f"https://graph.microsoft.com/v1.0/me/messages/{msg_id}",
            data=json.dumps(payload).encode(),
            headers={"Authorization":"Bearer "+token,"Content-Type":"application/json"},
            method="PATCH",
        )
        try:
            with urllib.request.urlopen(req) as r:
                raw = r.read()
                resp = json.loads(raw) if raw else {"status":"updated","message_id":msg_id,"isRead":payload.get("isRead"),"categories":payload.get("categories"),"flag":payload.get("flag"),"importance":payload.get("importance")}
        except urllib.error.HTTPError as e:
            body = e.read().decode()
            print(json.dumps({"status":"error","subcommand":"mail","action":"update","message":"Graph API error: "+str(e.code),"response":body}), file=sys.stderr)
            return 1
        result = {
            "subcommand":"mail","action":"update",
            "status":"ok",
            "message_id": msg_id,
            "updated": payload,
            "response": resp,
        }
        print(json.dumps(result, indent=2))
        return 0
    else:
        print(json.dumps({"status":"error","subcommand":"mail","action":"unknown","message":"Unknown mail action. Use schedule, list, get, search, or update."}), file=sys.stderr)
        return 2


def cmd_calendarview(args):
    token = args.token
    if not args.start or not args.end:
        result = {"subcommand":"calendarview","status":"error","message":"--start and --end are required (ISO datetime)"}
        print(json.dumps(result, indent=2))
        return 2
    url = f"/me/calendar/calendarView?startDateTime={args.start}&endDateTime={args.end}&$select=id,subject,start,end,location,isOnlineMeeting,attendees,webLink"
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
            "event_id": e.get("id", ""),
            "subject": subject,
            "start": e.get("start"),
            "end": e.get("end"),
            "location": e.get("location"),
            "isOnlineMeeting": e.get("isOnlineMeeting"),
            "type": e.get("type"),
            "seriesMasterId": e.get("seriesMasterId"),
            "outlook_url": e.get("webLink", ""),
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
        "Subcommands: event | ooof | calendar | freebusy | notifications | search | calendarview | mail\n"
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

    # mail — Email: schedule, list, get, search. Uses Mail.Send / Mail.Read.
    p_mail = sub.add_parser("mail", help="Mail operations: schedule, list, get, search. Uses /me/messages.")
    mail_sub = p_mail.add_subparsers(dest="mail_action", required=True, help="Mail subcommand")
    # schedule
    p_sched = mail_sub.add_parser("schedule", help="Schedule-send email via POST /me/messages + SingleSendReceive property.")
    p_sched.add_argument("--to", required=True)
    p_sched.add_argument("--subject", required=True)
    p_sched.add_argument("--body", default="Placeholder reminder body.")
    p_sched.add_argument("--send-at", default=None)
    p_sched.add_argument("--draft", action="store_true", default=False)
    p_sched.set_defaults(func=cmd_mail)
    # list
    p_list = mail_sub.add_parser("list", help="List messages from /me/messages. Output includes webLink (Outlook URL), conversationId, parentFolderId.")
    p_list.add_argument("--top", type=int, default=20)
    p_list.set_defaults(func=cmd_mail)
    # get
    p_get = mail_sub.add_parser("get", help="Get a single message by ID from /me/messages/{id}. Includes webLink, conversationId, parentFolderId.")
    p_get.add_argument("--message-id", required=True)
    p_get.set_defaults(func=cmd_mail)
    # search
    p_search_mail = mail_sub.add_parser("search", help="Search messages with $filter. Supports --keyword (subject), --from (from/emailAddress), --received-after, --received-before. Output includes webLink, conversationId, parentFolderId.")
    p_search_mail.add_argument("--keyword", default=None)
    p_search_mail.add_argument("--from-email", default=None, dest="from_email")
    p_search_mail.add_argument("--received-after", default=None)
    p_search_mail.add_argument("--received-before", default=None)
    p_search_mail.add_argument("--is-read", default=None, choices=["true","false"], help="Filter by isRead: true (read) or false (unread). Passed to $filter as isRead eq 'value'.")
    p_search_mail.add_argument("--top", type=int, default=20)
    p_search_mail.set_defaults(func=cmd_mail)

    # update — PATCH /me/messages/{id} (e.g. mark read: isRead=true)
    p_update = mail_sub.add_parser("update", help="PATCH /me/messages/{id}. Supports --message-id and --is-read (true/false).")
    p_update.add_argument("--message-id", required=True, metavar="GUID", help="Message GUID to update.")
    p_update.add_argument("--is-read", default=None, choices=["true","false"], metavar="VALUE", help="Set isRead: true or false.")
    p_update.add_argument("--categories", default=None, metavar="LIST", help="Comma-separated categories (e.g. 'Red Category,Work').")
    p_update.add_argument("--flag-status", default=None, choices=["notFlagged","flagged","complete"], metavar="VALUE", help="Flag status: notFlagged, flagged, or complete.")
    p_update.add_argument("--importance", default=None, choices=["low","normal","high"], metavar="VALUE", help="Importance: low, normal, or high.")
    p_update.set_defaults(func=cmd_mail)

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
    p_search.add_argument("--select", default="id,subject,start,end,location,onlineMeeting,isOnlineMeeting,attendees,webLink", metavar="FIELDS", help="Comma-separated fields to select (default includes id, webLink, onlineMeeting for meeting-ID and Outlook URL resolution).")
    p_search.set_defaults(func=cmd_search)

    # calendarview — Expanded calendar instances (includes recurring occurrences)
    p_calendarview = sub.add_parser("calendarview", help="Calendar view with expanded instances (includes recurring). Uses /me/calendar/calendarView. Requires --start and --end.")
    p_calendarview.add_argument("--start", default=None, metavar="ISO", help="Window start time (ISO datetime, required).")
    p_calendarview.add_argument("--end", default=None, metavar="ISO", help="Window end time (ISO datetime, required).")
    p_calendarview.add_argument("--keyword", default=None, metavar="TERM", help="Client-side filter substring on event subject (optional).")
    p_calendarview.add_argument("--timezone", default="UTC", metavar="TZ", help="Time zone for response times (sets Prefer header). Default UTC.")
    p_calendarview.set_defaults(func=cmd_calendarview)

    # inspect subcommand removed — Outlook transcript inspector is called separately
    # via: node scripts/outlook-transcript-inspector/bin.js --url <url> [--timeout <sec>] [--headed]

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
