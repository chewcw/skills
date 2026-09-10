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
        help=(
            "GET /me/joinedTeams — list direct team memberships. "
            "Response: 200 OK; collection of team objects. Only these fields are populated: id, displayName, description, isArchived, tenantId (all others returned as null). "
            "Permissions (least privileged): Team.ReadBasic.All (delegated). No query parameters supported (OData $select/$filter not supported by this endpoint). "
            "No arguments required. Output: JSON array under value key (e.g. {\"value\":[{\"id\":\"...\",\"displayName\":\"...\"}]})."
        ),
    )

    # create-meeting
    p = sub.add_parser(
        "create-meeting",
        help=(
            "POST /me/onlineMeetings — create a standalone online meeting (not calendar-backed). "
            "Request body (JSON): startDateTime (ISO 8601, required), endDateTime (ISO 8601, required), subject (string, required). Optional fields: joinMeetingIdSettings {isPasscodeRequired: bool}, meetingTemplateId (GUID), isEndToEndEncryptionEnabled (bool), allowedPresenters (enum). "
            "Response: 201 Created. Returns onlineMeeting object with id, startDateTime, endDateTime, joinWebUrl, audioConferencing, chatInfo {threadId, messageId}, participants {organizer}, joinMeetingIdSettings {isPasscodeRequired, joinMeetingId, passcode}. "
            "Permissions: OnlineMeetings.ReadWrite (delegated, least privileged); OnlineMeetings.ReadWrite.All (application for /users/{userId}). Note: application permissions for /me require an app access policy."
        ),
    )
    p.add_argument(
        "--subject", required=True, metavar="TEXT",
        help="Meeting subject/title. Required. String. Example: 'Sprint Planning'. Included in POST body as 'subject'.",
    )
    p.add_argument(
        "--start", required=True, metavar="ISO",
        help="Meeting start time in ISO 8601 format (e.g. '2026-09-10T14:00:00'). Required. Passed to POST body 'startDateTime'. Must include timezone offset or be in UTC if preferred.",
    )
    p.add_argument(
        "--end", required=True, metavar="ISO",
        help="Meeting end time in ISO 8601 format (e.g. '2026-09-10T15:00:00'). Required. Passed to POST body 'endDateTime'. Must be after --start.",
    )

    # post-channel-message
    p = sub.add_parser(
        "post-channel-message",
        help=(
            "POST /teams/{team-id}/channels/{channel-id}/messages — send text message to a team channel. "
            "Request body (JSON): body {contentType: 'text' or 'html', content: string} — body is mandatory; only body property is required. Optional fields: attachments, mentions, repliesToId (for reply threads), importance ('normal' or 'urgent'). For import scenarios: createdDateTime + from {user: {id, displayName}} (requires Teamwork.Migrate.All permission and channel in migration mode). "
            "Response: 201 Created. Returns chatMessage object (id, replyToId, createdDateTime, messageType, from {user}, body {contentType, content}, webUrl, channelIdentity {teamId, channelId}). "
            "Permissions: ChannelMessage.Send (least privileged delegated). Note: Group.ReadWrite.All is backward-compatible but deprecated for this endpoint."
        ),
    )
    p.add_argument(
        "--team-id", required=True, metavar="GUID",
        help="Team GUID (e.g. '19:xyz@thread.tacv2' or UUID like 'fbe2bf47-16c8-47cf-b4a5-4b9b187c508b'). Required. Obtain via list-joined-teams (--id field in response). Used in URL path /teams/{team-id}/channels/{channel-id}/messages.",
    )
    p.add_argument(
        "--channel-id", required=True, metavar="GUID",
        help="Channel GUID within the team (e.g. '19:4a95f7d8db4c4e7fae857bcebe0623e6@thread.tacv2'). Required. Used in URL path. Obtain from team/channel listing or from team properties.",
    )
    p.add_argument(
        "--body", required=True, metavar="TEXT",
        help="Message body content (plain text). Required. Passed as JSON: {'body': {'contentType':'text', 'content': '<value>'}}. For HTML messages, contentType can be 'html'. Only the 'body' property is mandatory in the POST request body; attachments/mentions/repliesToId are optional extensions.",
    )

    # post-meeting-link
    p = sub.add_parser(
        "post-meeting-link",
        help=(
            "Combined flow: creates an online meeting (POST /me/onlineMeetings with startDateTime/endDateTime/subject) then posts its joinWebUrl to a team channel (POST /teams/{team-id}/channels/{channel-id}/messages with body {content: 'Meeting link: ' + joinUrl}). "
            "Returns combined JSON: {'meeting': {onlineMeeting response}, 'message': {chatMessage response}}. "
            "Requires: Calendars.ReadWrite (or OnlineMeetings.ReadWrite) + ChannelMessage.Send. Note: the meeting is standalone (not calendar-backed) and won't appear in the user's calendar."
        ),
    )
    p.add_argument("--team-id", required=True, metavar="GUID", help="Target team GUID for posting the meeting link message. Required. Same format as --team-id for post-channel-message.")
    p.add_argument("--channel-id", required=True, metavar="GUID", help="Target channel GUID for posting the meeting link message. Required.")
    p.add_argument("--subject", required=True, metavar="TEXT", help="Meeting subject/title. Required. Passed to POST /me/onlineMeetings body 'subject'.")
    p.add_argument("--start", required=True, metavar="ISO", help="Meeting start time in ISO 8601 format. Required. Passed to 'startDateTime'.")
    p.add_argument("--end", required=True, metavar="ISO", help="Meeting end time in ISO 8601 format. Required. Passed to 'endDateTime'.")

    # get-presence
    sub.add_parser(
        "get-presence",
        help=(
            "GET /me/presence — retrieve current user's presence. Response: 200 OK; presence object with fields: id (user GUID), availability (string: 'Available', 'Busy', 'Away', 'DoNotDisturb', 'Offline'), activity (string: 'Available', 'InACall', 'InAMeeting', 'Presenting', 'Away', etc.), outOfOfficeSettings {message: string|null, isOutOfOffice: bool}, sequenceNumber (string), workLocation {workLocationType: string, source: 'automatic', placeId: GUID|null}. "
            "Can also use /users/{id}/presence or /communications/presences/{id}. Permissions (least privileged): Presence.Read (delegated for /me); Presence.Read.All (delegated for other users); Presence.Read.All (application). Note: application permissions cannot access /me paths."
        ),
    )

    # set-presence
    p = sub.add_parser(
        "set-presence",
        help=(
            "POST /me/presence/setPresence — update user's presence session (method is POST, not PATCH). Request body must include: sessionId (string, application GUID — REQUIRED; default 'teams-cli-session'), availability (string enum: 'Available', 'Busy', 'Away', 'DoNotDisturb', 'Offline'), activity (string enum matching availability combinations per MS docs, e.g. 'Available', 'InACall', 'InAMeeting', 'Presenting', 'Away', 'BeRightBack', 'OffWork'). Optional: expirationDuration (ISO 8601 duration, PT5M-PT4H, default 5 min if omitted). "
            "Response: 200 OK (empty body or presence object). Permissions: Presence.ReadWrite (delegated, least privileged); Presence.ReadWrite.All (application — but /me is NOT allowed with application permissions). Note: sessionId must be the application's ID."
        ),
    )
    p.add_argument(
        "--activity", default=None, metavar="VALUE",
        help="Activity value (string). Optional but strongly recommended (defaults to --availability if omitted). Supported values (must match availability per MS docs): 'Available', 'InACall', 'InAConferenceCall', 'InAMeeting', 'Presenting', 'Away', 'BeRightBack', 'OffWork', 'DoNotDisturb'. Passed to request body 'activity'.",
    )
    p.add_argument(
        "--availability", default=None, metavar="VALUE",
        help="Availability value (string enum): 'Available', 'Busy', 'Away', 'DoNotDisturb', 'Offline'. Optional (defaults to 'Available' if omitted). Passed to request body 'availability'. Must be paired with a compatible 'activity' value.",
    )
    p.add_argument(
        "--session-id", default="teams-cli-session", metavar="GUID",
        help="Application session ID (REQUIRED by Graph POST /me/presence/setPresence). Must be the application's GUID or a consistent identifier. Default: 'teams-cli-session'. String. Example real app GUID format: '22553876-f5ab-4529-bffb-cfe50aa89f87'.",
    )
    p.add_argument(
        "--expiration-duration", default=None, metavar="ISO",
        help="Session expiration duration in ISO 8601 duration format (e.g. 'PT5M' = 5 minutes, 'PT1H' = 1 hour, 'PT4H' = 4 hours). Range: PT5M to PT4H. Optional; if omitted, default is 5 minutes (PT5M). Passed to request body 'expirationDuration'.",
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
