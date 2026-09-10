#!/usr/bin/env python3
"""Microsoft Teams CLI for Microsoft 365 (Graph API)."""
import argparse
import urllib.request
import json
import os
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

try:
    from m365_common import load_token_via_msal, graph_request
except ImportError as e:
    print(json.dumps({"status":"error","message":"Failed to import m365_common: "+str(e)}), file=sys.stderr)
    sys.exit(2)

AUTH_FILE = os.path.join(os.path.dirname(SCRIPT_DIR), ".state", "last_login_result.json")
GRAPH_BASE = "https://graph.microsoft.com/v1.0"


def load_token():
    result = load_token_via_msal()
    # load_token_via_msal may return a raw access_token string or a dict
    if isinstance(result, dict):
        access_token = result.get("access_token")
    else:
        access_token = result
    if not access_token:
        print(json.dumps({"status":"error","message":"Auth missing or invalid. Check .state/last_login_result.json"}), file=sys.stderr)
        sys.exit(1)
    # Return the raw token string consistently for all callers
    return access_token


def cmd_list_teams(args):
    token = load_token()
    url = "/me/joinedTeams"
    resp = graph_request(url, token)
    print(json.dumps(resp, indent=2))


def cmd_create_meeting(args):
    token = load_token()
    url = "/me/onlineMeetings"
    payload = {"startDateTime": args.start, "endDateTime": args.end, "subject": args.subject}
    req = urllib.request.Request(
        "https://graph.microsoft.com/v1.0/me/onlineMeetings",
        data=json.dumps(payload).encode(),
        headers={"Authorization":"Bearer " + token, "Content-Type":"application/json"},
        method="POST"
    )
    try:
        with urllib.request.urlopen(req) as r:
            resp = json.loads(r.read())
    except urllib.error.HTTPError as e:
        resp = None
        print(f"Graph API error ({e.code}): {e.read().decode()}", file=sys.stderr)
    print(json.dumps(resp, indent=2))


def cmd_post_channel_message(args):
    token = load_token()
    url = f"https://graph.microsoft.com/v1.0/teams/{args.team_id}/channels/{args.channel_id}/messages"
    payload = {"body": {"contentType": "text", "content": args.body}}
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode(),
        headers={"Authorization":"Bearer " + token, "Content-Type":"application/json"},
        method="POST"
    )
    try:
        with urllib.request.urlopen(req) as r:
            resp = json.loads(r.read())
    except urllib.error.HTTPError as e:
        resp = None
        print(f"Graph API error ({e.code}): {e.read().decode()}", file=sys.stderr)
    print(json.dumps(resp, indent=2))


def cmd_post_meeting_link(args):
    import urllib.request
    token = load_token()
    meeting_req = urllib.request.Request(
        "https://graph.microsoft.com/v1.0/me/onlineMeetings",
        data=json.dumps({"startDateTime": args.start, "endDateTime": args.end, "subject": args.subject}).encode(),
        headers={"Authorization":"Bearer " + token, "Content-Type":"application/json"},
        method="POST"
    )
    try:
        with urllib.request.urlopen(meeting_req) as r:
            meeting_resp = json.loads(r.read())
    except urllib.error.HTTPError as e:
        meeting_resp = None
        print(f"Graph API error ({e.code}): {e.read().decode()}", file=sys.stderr)
    join_url = meeting_resp.get("joinUrl", "") if meeting_resp else ""
    msg_req = urllib.request.Request(
        f"https://graph.microsoft.com/v1.0/teams/{args.team_id}/channels/{args.channel_id}/messages",
        data=json.dumps({"body":{"contentType":"text","content":"Meeting link: "+join_url}}).encode(),
        headers={"Authorization":"Bearer " + token, "Content-Type":"application/json"},
        method="POST"
    )
    try:
        with urllib.request.urlopen(msg_req) as r:
            msg_resp = json.loads(r.read())
    except urllib.error.HTTPError as e:
        msg_resp = None
        print(f"Graph API error ({e.code}): {e.read().decode()}", file=sys.stderr)
    print(json.dumps({"meeting": meeting_resp, "message": msg_resp}, indent=2))


def cmd_get_presence(args):
    token = load_token()
    url = "/me/presence"
    resp = graph_request(url, token)
    print(json.dumps(resp, indent=2))


def cmd_set_presence(args):
    token = load_token()
    # Official endpoint: POST /me/presence/setPresence (or /users/{id}/presence/setPresence)
    # Method is POST (not PATCH). Body must include sessionId (app GUID), availability, activity.
    payload = {
        "sessionId": args.session_id or "teams-cli-session",
        "availability": args.availability or "Available",
        "activity": args.activity or args.availability or "Available",
    }
    if args.expiration_duration:
        payload["expirationDuration"] = args.expiration_duration
    req = urllib.request.Request(
        "https://graph.microsoft.com/v1.0/me/presence/setPresence",
        data=json.dumps(payload).encode(),
        headers={"Authorization":"Bearer " + token, "Content-Type":"application/json"},
        method="POST"
    )
    try:
        with urllib.request.urlopen(req) as r:
            resp = json.loads(r.read()) if r.read() else {"status":"updated","presenceUrl":"/me/presence/setPresence"}
    except urllib.error.HTTPError as e:
        resp = None
        print(f"Graph API error ({e.code}): {e.read().decode()}", file=sys.stderr)
    print(json.dumps(resp, indent=2))


def main():
    parser = argparse.ArgumentParser(
        description=(
            "Microsoft Teams CLI — manage Teams via Microsoft Graph API.\n\n"
            "Usage: python3 scripts/teams_cli.py <subcommand> [options]\n"
            "Requires saved auth (scripts/m365_login.py or .state/last_login_result.json).\n"
            "Subcommands: list-joined-teams | create-meeting | post-channel-message | post-meeting-link | get-presence | set-presence\n"
            "Output: JSON to stdout. Exit codes: 0=success, 1=auth/graph error, 2=bad invocation."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = parser.add_subparsers(dest="cmd", title="subcommands", help="Available commands")

    # list-joined-teams
    sub.add_parser(
        "list-joined-teams",
        help="List joined Microsoft Teams. Graph endpoint: GET /me/joinedTeams. Returns JSON array of team objects (id, displayName, description). Requires Teams.Read.All or User.Read.All. No extra args.",
    )

    # create-meeting
    p = sub.add_parser(
        "create-meeting",
        help="Create an online meeting. Graph endpoint: POST /me/onlineMeetings. Returns JSON with meeting id, joinUrl, start/end. Requires Calendars.ReadWrite.",
    )
    p.add_argument(
        "--subject", required=True, metavar="TEXT",
        help="Meeting subject/title (e.g. 'Sprint Planning'). Required. String.",
    )
    p.add_argument(
        "--start", required=True, metavar="ISO",
        help="Meeting start time in ISO 8601 format (e.g. '2026-09-10T14:00:00'). Required.",
    )
    p.add_argument(
        "--end", required=True, metavar="ISO",
        help="Meeting end time in ISO 8601 format (e.g. '2026-09-10T15:00:00'). Required.",
    )

    # post-channel-message
    p = sub.add_parser(
        "post-channel-message",
        help="Send a text message to a team channel. Graph endpoint: POST /teams/{team-id}/channels/{channel-id}/messages. Returns JSON message object (id, replyToId). Requires ChannelMessage.Send.",
    )
    p.add_argument(
        "--team-id", required=True, metavar="GUID",
        help="Team GUID (e.g. '19:xyz@thread.tacv2'). Required. Obtain via list-joined-teams.",
    )
    p.add_argument(
        "--channel-id", required=True, metavar="GUID",
        help="Channel GUID within the team. Required.",
    )
    p.add_argument(
        "--body", required=True, metavar="TEXT",
        help="Message body content (plain text). Required.",
    )

    # post-meeting-link
    p = sub.add_parser(
        "post-meeting-link",
        help="Combined flow: create a meeting (POST /me/onlineMeetings) then post its joinUrl to a channel (POST /teams/{team-id}/channels/{channel-id}/messages). Returns combined JSON: {'meeting': {...}, 'message': {...}}. Requires both Calendars.ReadWrite and ChannelMessage.Send.",
    )
    p.add_argument("--team-id", required=True, metavar="GUID", help="Target team GUID for the message. Required.")
    p.add_argument("--channel-id", required=True, metavar="GUID", help="Target channel GUID. Required.")
    p.add_argument("--subject", required=True, metavar="TEXT", help="Meeting subject. Required.")
    p.add_argument("--start", required=True, metavar="ISO", help="Meeting start ISO datetime. Required.")
    p.add_argument("--end", required=True, metavar="ISO", help="Meeting end ISO datetime. Required.")

    # get-presence
    sub.add_parser(
        "get-presence",
        help="Retrieve current user's presence status. Graph endpoint: GET /me/presence. Returns JSON with activity, availability, statusMessage. Requires Presence.Read or Presence.Read.All.",
    )

    # set-presence
    p = sub.add_parser(
        "set-presence",
        help="Update the current user's presence via POST /me/presence/setPresence. Returns 200 OK on success. Requires Presence.ReadWrite or Presence.ReadWrite.All. Body requires sessionId (app GUID), availability, activity; optional expirationDuration (PT5M-PT4H).",
    )
    p.add_argument(
        "--activity", default=None, metavar="VALUE",
        help="Activity value: e.g. 'Available', 'Busy', 'Away', 'InACall', 'InAMeeting', 'Presenting', 'DoNotDisturb'. Optional.",
    )
    p.add_argument(
        "--availability", default=None, metavar="VALUE",
        help="Availability value: 'Available', 'Busy', 'Away', 'DoNotDisturb', 'Offline'. Optional.",
    )
    p.add_argument(
        "--session-id", default="teams-cli-session", metavar="GUID",
        help="Application session ID (required by Graph). Default: 'teams-cli-session'. String.",
    )
    p.add_argument(
        "--expiration-duration", default=None, metavar="ISO",
        help="Session expiration duration in ISO 8601 duration format (e.g. 'PT1H' = 1 hour, 'PT5M' = 5 minutes). Range: PT5M to PT4H. Optional.",
    )

    args = parser.parse_args()
    if not args.cmd:
        parser.print_help()
        sys.exit(2)

    func_map = {
        "list-joined-teams": cmd_list_teams,
        "create-meeting": cmd_create_meeting,
        "post-channel-message": cmd_post_channel_message,
        "post-meeting-link": cmd_post_meeting_link,
        "get-presence": cmd_get_presence,
        "set-presence": cmd_set_presence,
    }
    func_map[args.cmd](args)


if __name__ == "__main__":
    main()
