#!/usr/bin/env python3
"""Find Teams/calendar events via Microsoft Graph with flexible filters.

Uses MSAL (like m365_login.py) for token acquisition/reuse instead of raw
urllib token parsing.

Optional filters: --title, --start-from, --start-to, --end-from, --end-to,
--attendee (email/name), --is-teams-meeting (true/false/yes/no), --location,
--venue (alias for location). If no filters provided, paginates through all.
Usage:
    # List all events (paginates through everything)
    python3 find_meeting.py

    # Search by title/keyword substring
    python3 find_meeting.py --title "budget"
    python3 find_meeting.py --keyword "standup"

    # Time-window filters (ISO datetimes)
    python3 find_meeting.py --start-from 2026-01-01T00:00:00
    python3 find_meeting.py --title "review" --start-from 2026-01-01T00:00:00 --start-to 2026-01-31T23:59:59
    python3 find_meeting.py --end-from 2026-02-01T00:00:00 --end-to 2026-02-07T00:00:00

    # Filter by attendee (email or name substring) — forces attendee expand
    python3 find_meeting.py --attendee "adele@contoso.com"
    python3 find_meeting.py --attendee "Adele" --is-teams-meeting true

    # Teams meeting filter
    python3 find_meeting.py --is-teams-meeting true
    python3 find_meeting.py --is-teams-meeting false

    # Location / venue filters (venue is an alias for location)
    python3 find_meeting.py --location "Room 4A"
    python3 find_meeting.py --venue "Building 2"

    # Query another user's calendar (requires app-level permissions)
    python3 find_meeting.py --user-id 6b6c2e6f-0000-0000-0000-000000000000 --title "1:1"

    # Narrow returned fields
    python3 find_meeting.py --select subject,start,end

    # Combine multiple filters (AND-ed together)
    python3 find_meeting.py --title "sync" --attendee "megan@contoso.com" \
        --is-teams-meeting true --start-from 2026-03-01T00:00:00
"""
import argparse
import json
import sys
import urllib.parse

from m365_common import GRAPH_BASE, graph_request, load_token_via_msal


def parse_bool(val):
    if val is None:
        return None
    v = str(val).lower()
    if v in ("true", "yes", "1", "on"):
        return True
    if v in ("false", "no", "0", "off"):
        return False
    return None


def build_filter(args):
    filters = []
    if args.keyword:
        val = args.keyword.replace("'", "''")
        filters.append(f"contains(subject,'{val}')")
    if args.title:
        val = args.title.replace("'", "''")
        filters.append(f"contains(subject,'{val}')")
    if args.start_from:
        val = args.start_from.replace("'", "''")
        filters.append(f"start/dateTime ge '{val}'")
    if args.start_to:
        val = args.start_to.replace("'", "''")
        filters.append(f"start/dateTime le '{val}'")
    if args.end_from:
        val = args.end_from.replace("'", "''")
        filters.append(f"end/dateTime ge '{val}'")
    if args.end_to:
        val = args.end_to.replace("'", "''")
        filters.append(f"end/dateTime le '{val}'")
    loc_filter = None
    if args.venue:
        val = args.venue.replace("'", "''")
        loc_filter = f"contains(location/displayName,'{val}')"
    if args.location:
        val = args.location.replace("'", "''")
        loc_filter = f"contains(location/displayName,'{val}')"
    if loc_filter:
        filters.append(loc_filter)
    if args.attendee:
        val = args.attendee.replace("'", "''")
        filters.append(f"contains(attendees/emailAddress/address,'{val}') or contains(attendees/name,'{val}')")
    return " and ".join(filters) if filters else None


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--keyword", default=None, help="Search term matched against meeting title (subject)")
    p.add_argument("--title", default=None, help="Meeting title (subject) substring filter")
    p.add_argument("--user-id", default="me", help="Graph user id (default: me)")
    p.add_argument("--start-from", default=None, help="Event start >= (ISO datetime, e.g. 2026-01-01T00:00:00)")
    p.add_argument("--start-to", default=None, help="Event start <= (ISO datetime)")
    p.add_argument("--end-from", default=None, help="Event end >= (ISO datetime)")
    p.add_argument("--end-to", default=None, help="Event end <= (ISO datetime)")
    p.add_argument("--attendee", default=None, help="Attendee email or name substring")
    p.add_argument("--is-teams-meeting", default=None, choices=["true", "false"],
                   help="Filter by Teams meeting: true/false")
    p.add_argument("--location", default=None, help="Location displayName substring")
    p.add_argument("--venue", default=None, help="Alias for --location")
    p.add_argument("--select", default="subject,start,end,location,onlineMeeting,isOnlineMeeting,attendees",
                   help="Fields to select (comma-separated)")
    args = p.parse_args()

    token = load_token_via_msal()
    user_path = f"/users/{args.user_id}" if args.user_id not in ("me", "") else "/me"
    base_events_path = f"{user_path}/events"

    is_teams_meeting = parse_bool(args.is_teams_meeting) if args.is_teams_meeting else None
    if is_teams_meeting is not None:
        args.is_teams_meeting = is_teams_meeting

    filter_expr = build_filter(args)

    expand_clause = ""
    select_clause = args.select
    if args.attendee:
        expand_clause = "&$expand=attendees($select=emailAddress,name)"
        if "attendees" not in select_clause:
            select_clause += ",attendees"

    filter_clause = f"$filter={urllib.parse.quote(filter_expr)}" if filter_expr else ""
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
            url_path = next_link.replace(GRAPH_BASE, "") if next_link.startswith(GRAPH_BASE) else next_link
        else:
            parts = [base_events_path, f"?{select_param}"]
            if filter_clause:
                parts.append(f"&{filter_clause}")
            parts.append(expand_clause)
            url_path = "".join(parts)

        result = graph_request(url_path, token)
        if result is None:
            sys.exit(1)

        events = result.get("value", [])
        all_events.extend(events)
        next_link = result.get("@odata.nextLink")
        if not next_link:
            break

    attendee_substring = args.attendee.lower() if args.attendee else None
    keyword_substring = args.keyword.lower() if args.keyword else None
    title_substring = args.title.lower() if args.title else None
    is_teams_filter = args.is_teams_meeting if (args.is_teams_meeting is not None) else None

    matches = []
    for ev in all_events:
        subject = ev.get("subject", "")
        if keyword_substring and keyword_substring not in subject.lower():
            continue
        if title_substring and title_substring not in subject.lower():
            continue
        if attendee_substring:
            attendees = ev.get("attendees", [])
            attendee_str = " ".join(
                f"{a.get('emailAddress',{}).get('address','')} {a.get('name','')}" for a in attendees
            ).lower()
            if attendee_substring not in attendee_str:
                continue
        if is_teams_filter is not None:
            ev_is_online = ev.get("isOnlineMeeting", False)
            if bool(ev_is_online) != bool(is_teams_filter):
                continue
        venue_substring = (args.venue or args.location or "").lower()
        if venue_substring:
            loc_display = ev.get("location", {}).get("displayName", "")
            if venue_substring not in loc_display.lower():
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

        if args.user_id not in ("me", ""):
            user_for_meeting = args.user_id
        else:
            user_for_meeting = "me"
        if not meeting_id and unique_candidates:
            for candidate_url in unique_candidates:
                try:
                    filter_url = urllib.parse.quote(f"JoinWebUrl eq '{candidate_url}'")
                    meeting_result = graph_request(f"/users/{user_for_meeting}/onlineMeetings?$filter={filter_url}", token)
                    if meeting_result and meeting_result.get("value"):
                        meeting_id = meeting_result["value"][0].get("id")
                        if meeting_id:
                            break
                except Exception:
                    pass

        if meeting_id and meeting_id != "unknown":
            print("Note: meeting ID available; transcript retrieval possible.")
        else:
            print("No transcription access available (no valid onlineMeeting.id or resolvable join URL).")

        matches.append({
            "title": subject,
            "meeting_id": meeting_id or "unknown",
            "start": start,
            "end": end,
            "join_web_url": join_web_url,
            "location": location_display,
            "isOnlineMeeting": ev.get("isOnlineMeeting", False),
            "attendees": ev.get("attendees", []),
        })

    result_out = {
        "filters_applied": {
            "keyword": args.keyword,
            "title": args.title,
            "start_from": args.start_from,
            "start_to": args.start_to,
            "end_from": args.end_from,
            "end_to": args.end_to,
            "attendee": args.attendee,
            "is_teams_meeting": args.is_teams_meeting,
            "location": args.location or args.venue,
        },
        "count": len(matches),
        "matches": matches,
    }
    print(json.dumps(result_out, indent=2))


if __name__ == "__main__":
    sys.exit(main() or 0)
