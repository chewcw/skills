#!/usr/bin/env python3
"""Microsoft Teams CLI for Microsoft 365 (Graph API)."""  # noqa: EXE001

import argparse
import json
import os
import sys
import urllib.request

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

try:
    from m365_common import load_token, graph_request, GRAPH_BASE
except ImportError as e:
    print(
        json.dumps(
            {"status": "error", "message": "Failed to import m365_common: " + str(e)}
        ),
        file=sys.stderr,
    )
    sys.exit(2)


def cmd_list_teams(args):
    token = load_token()
    url = "/me/joinedTeams"
    resp = graph_request(url, token)
    print(json.dumps(resp, indent=2))


def cmd_create_meeting(args):
    token = load_token()
    url = "/me/onlineMeetings"
    payload = {
        "startDateTime": args.start,
        "endDateTime": args.end,
        "subject": args.subject,
    }
    req = urllib.request.Request(
        "https://graph.microsoft.com/v1.0/me/onlineMeetings",
        data=json.dumps(payload).encode(),
        headers={
            "Authorization": "Bearer " + token,
            "Content-Type": "application/json",
        },
        method="POST",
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
        headers={
            "Authorization": "Bearer " + token,
            "Content-Type": "application/json",
        },
        method="POST",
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
        data=json.dumps(
            {
                "startDateTime": args.start,
                "endDateTime": args.end,
                "subject": args.subject,
            }
        ).encode(),
        headers={
            "Authorization": "Bearer " + token,
            "Content-Type": "application/json",
        },
        method="POST",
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
        data=json.dumps(
            {"body": {"contentType": "text", "content": "Meeting link: " + join_url}}
        ).encode(),
        headers={
            "Authorization": "Bearer " + token,
            "Content-Type": "application/json",
        },
        method="POST",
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


def cmd_set_work_location(args):
    token = load_token()
    payload = {"workLocationType": args.location}
    if args.place_id:
        payload["placeId"] = args.place_id
    req = urllib.request.Request(
        "https://graph.microsoft.com/v1.0/me/presence/setAutomaticLocation",
        data=json.dumps(payload).encode(),
        headers={
            "Authorization": "Bearer " + token,
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req) as r:
            resp = {
                "status": "updated",
                "code": r.status,
                "workLocationType": args.location,
                "message": "Automatic work location set",
            }
    except urllib.error.HTTPError as e:
        resp = {"status": "error", "code": e.code, "message": e.read().decode()}
    print(json.dumps(resp, indent=2))


def cmd_set_presence(args):
    token = load_token()
    payload = {
        "availability": args.availability or "Available",
        "activity": args.activity or args.availability or "Available",
    }
    if args.expiration_duration:
        payload["expirationDuration"] = args.expiration_duration
    req = urllib.request.Request(
        "https://graph.microsoft.com/v1.0/me/presence/setUserPreferredPresence",
        data=json.dumps(payload).encode(),
        headers={
            "Authorization": "Bearer " + token,
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req) as r:
            resp = (
                json.loads(r.read())
                if r.read()
                else {
                    "status": "updated",
                    "presenceUrl": "/me/presence/setUserPreferredPresence",
                }
            )
    except urllib.error.HTTPError as e:
        resp = None
        print(f"Graph API error ({e.code}): {e.read().decode()}", file=sys.stderr)
    print(json.dumps(resp, indent=2))


def cmd_list_channels(args):
    token = load_token()
    team_id = args.team_id
    select = args.select or "id,displayName,description,webUrl"
    url = f"/teams/{team_id}/channels?$select={select}"
    if args.top:
        url += f"&$top={args.top}"
    resp = graph_request(url, token)
    print(json.dumps(resp, indent=2))


def cmd_list_channel_messages(args):
    token = load_token()
    team_id = args.team_id
    channel_id = args.channel_id
    top = args.top or 50
    select = (
        args.select
        or "id,createdDateTime,lastModifiedDateTime,from,body,attachments,mentions,replyToId,webUrl"
    )
    url = f"/teams/{team_id}/channels/{channel_id}/messages?$top={top}&$select={select}"
    resp = graph_request(url, token)
    print(json.dumps(resp, indent=2))


def main():
    parser = argparse.ArgumentParser(
        description=(
            "Microsoft Teams CLI — manage Teams via Microsoft Graph API.\n\n"
            "Usage: python3 scripts/teams_cli.py <subcommand> [options]\n"
            "Requires saved auth (scripts/m365_login.py or .state/last_login_result.json).\n"
            "Subcommands: list-joined-teams | create-meeting | post-channel-message | post-meeting-link | get-presence | set-work-location | set-presence | list-channels | list-channel-messages\n"
            "Output: JSON to stdout. Exit codes: 0=success, 1=auth/graph error, 2=bad invocation."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = parser.add_subparsers(
        dest="cmd", title="subcommands", help="Available commands"
    )

    sub.add_parser(
        "list-joined-teams",
        help=(
            "GET /me/joinedTeams — list direct team memberships. "
            "Response: 200 OK; collection of team objects. Only these fields are populated: id, displayName, description, isArchived, tenantId (all others returned as null). "
            "Permissions (least privileged): Team.ReadBasic.All (delegated). No query parameters supported (OData $select/$filter not supported by this endpoint). "
            'No arguments required. Output: JSON array under value key (e.g. {"value":[{"id":"...","displayName":"..."}]}).'
        ),
    )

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
        "--subject",
        required=True,
        metavar="TEXT",
        help="Meeting subject/title. Required. String. Example: 'Sprint Planning'. Included in POST body as 'subject'.",
    )
    p.add_argument(
        "--start",
        required=True,
        metavar="ISO",
        help="Meeting start time in ISO 8601 format (e.g. '2026-09-10T14:00:00'). Required. Passed to POST body 'startDateTime'. Must include timezone offset or be in UTC if preferred.",
    )
    p.add_argument(
        "--end",
        required=True,
        metavar="ISO",
        help="Meeting end time in ISO 8601 format (e.g. '2026-09-10T15:00:00'). Required. Passed to POST body 'endDateTime'. Must be after --start.",
    )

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
        "--team-id",
        required=True,
        metavar="GUID",
        help="Team GUID (e.g. '19:xyz@thread.tacv2' or UUID like 'fbe2bf47-16c8-47cf-b4a5-4b9b187c508b'). Required. Obtain via list-joined-teams (--id field in response). Used in URL path /teams/{team-id}/channels/{channel-id}/messages.",
    )
    p.add_argument(
        "--channel-id",
        required=True,
        metavar="GUID",
        help="Channel GUID within the team (e.g. '19:4a95f7d8db4c4e7fae857bcebe0623e6@thread.tacv2'). Required. Used in URL path. Obtain from team/channel listing or from team properties.",
    )
    p.add_argument(
        "--body",
        required=True,
        metavar="TEXT",
        help="Message body content (plain text). Required. Passed as JSON: {'body': {'contentType':'text', 'content': '<value>'}}. For HTML messages, contentType can be 'html'. Only the 'body' property is mandatory in the POST request body; attachments/mentions/repliesToId are optional extensions.",
    )

    p = sub.add_parser(
        "post-meeting-link",
        help=(
            "Combined flow: creates an online meeting (POST /me/onlineMeetings with startDateTime/endDateTime/subject) then posts its joinWebUrl to a team channel (POST /teams/{team-id}/channels/{channel-id}/messages with body {content: 'Meeting link: ' + joinUrl}). "
            "Returns combined JSON: {'meeting': {onlineMeeting response}, 'message': {chatMessage response}}. "
            "Requires: Calendars.ReadWrite (or OnlineMeetings.ReadWrite) + ChannelMessage.Send. Note: the meeting is standalone (not calendar-backed) and won't appear in the user's calendar."
        ),
    )
    p.add_argument(
        "--team-id",
        required=True,
        metavar="GUID",
        help="Target team GUID for posting the meeting link message. Required. Same format as --team-id for post-channel-message.",
    )
    p.add_argument(
        "--channel-id",
        required=True,
        metavar="GUID",
        help="Target channel GUID for posting the meeting link message. Required.",
    )
    p.add_argument(
        "--subject",
        required=True,
        metavar="TEXT",
        help="Meeting subject/title. Required. Passed to POST /me/onlineMeetings body 'subject'.",
    )
    p.add_argument(
        "--start",
        required=True,
        metavar="ISO",
        help="Meeting start time in ISO 8601 format. Required. Passed to 'startDateTime'.",
    )
    p.add_argument(
        "--end",
        required=True,
        metavar="ISO",
        help="Meeting end time in ISO 8601 format. Required. Passed to 'endDateTime'.",
    )

    sub.add_parser(
        "get-presence",
        help=(
            "GET /me/presence — retrieve current user's presence. Response: 200 OK; presence object with fields: id (user GUID), availability (string: 'Available', 'Busy', 'Away', 'DoNotDisturb', 'Offline'), activity (string: 'Available', 'InACall', 'InAMeeting', 'Presenting', 'Away', etc.), outOfOfficeSettings {message: string|null, isOutOfOffice: bool}, sequenceNumber (string), workLocation {workLocationType: string, source: 'automatic', placeId: GUID|null}. "
            "Can also use /users/{id}/presence or /communications/presences/{id}. Permissions (least privileged): Presence.Read (delegated for /me); Presence.Read.All (delegated for other users); Presence.Read.All (application). Note: application permissions cannot access /me paths."
        ),
    )

    p = sub.add_parser(
        "set-work-location",
        help=(
            "POST /me/presence/setAutomaticLocation — set the user's automatic work location signal. "
            "Request body (JSON): workLocationType (required enum: 'office', 'remote', 'timeOff'), placeId (optional GUID for office location). "
            "This updates the automatic layer; manual/scheduled settings can still override. Response: 200 OK. "
            "Permissions: Presence.ReadWrite (delegated, least privileged)."
        ),
    )
    p.add_argument(
        "--location",
        required=True,
        metavar="TYPE",
        choices=["office", "remote", "timeOff"],
        help="Work location type: office, remote, or timeOff. Required. Passed as 'workLocationType'.",
    )
    p.add_argument(
        "--place-id",
        default=None,
        metavar="GUID",
        help="Place identifier GUID (optional, mainly for office locations). Passed as 'placeId'.",
    )
    p.set_defaults(func=cmd_set_work_location)

    p = sub.add_parser(
        "set-presence",
        help=(
            "POST /users/{id}/presence/setUserPreferredPresence (use /me/presence/setUserPreferredPresence for current user) — set preferred availability/activity. "
            "Request body (JSON): availability (string enum: 'Available', 'Busy', 'Away', 'DoNotDisturb', 'Offline', 'BeRightBack'), activity (string enum matching MS combos: 'Available', 'InACall', 'InAMeeting', 'Presenting', 'Away', 'BeRightBack', 'OffWork', 'DoNotDisturb'), expirationDuration (ISO 8601 duration, optional; defaults: 1 day for DoNotDisturb/Busy, 7 days for others). "
            "Response: 200 OK. Note: preferred presence takes effect only when at least one presence session exists (e.g., user signed in on Teams client or setPresence session active); otherwise shows Offline. "
            "Permissions: Presence.ReadWrite (delegated, least privileged); Presence.ReadWrite.All (application — but /me is NOT allowed with application permissions)."
        ),
    )
    p.add_argument(
        "--activity",
        default=None,
        metavar="VALUE",
        help="Activity value (string). Optional but strongly recommended (defaults to --availability if omitted). Supported values per MS docs: 'Available', 'InACall', 'InAConferenceCall', 'InAMeeting', 'Presenting', 'Away', 'BeRightBack', 'OffWork', 'DoNotDisturb'. Must match availability combo rules (e.g. 'Available' with 'Available', 'Busy' with 'InACall'/'InAConferenceCall', 'DoNotDisturb' with 'Presenting'). Passed to request body 'activity'.",
    )
    p.add_argument(
        "--availability",
        default=None,
        metavar="VALUE",
        help="Availability value (string enum): 'Available', 'Busy', 'Away', 'DoNotDisturb', 'Offline', 'BeRightBack'. Optional (defaults to 'Available' if omitted). Passed to request body 'availability'. Must be paired with a compatible 'activity' value per MS presence combo rules.",
    )
    p.add_argument(
        "--expiration-duration",
        default=None,
        metavar="ISO",
        help="Session expiration duration in ISO 8601 duration format (e.g. 'PT8H' = 8 hours, 'PT5M' = 5 minutes, 'PT1H' = 1 hour). Range: typically PT5M to PT4H+; MS docs say default is 1 day for DoNotDisturb/Busy, 7 days for others. Optional.",
    )

    p = sub.add_parser(
        "list-channels",
        help="List channels for a team. GET /teams/{team-id}/channels. Requires Channel.ReadBasic.All.",
    )
    p.add_argument("--team-id", required=True, metavar="GUID", help="Team ID")
    p.add_argument(
        "--select",
        default="id,displayName,description,webUrl",
        metavar="FIELDS",
        help="Comma-separated fields to select",
    )
    p.add_argument(
        "--top", type=int, default=None, metavar="N", help="Max number of channels"
    )
    p.set_defaults(func=cmd_list_channels)

    p = sub.add_parser(
        "list-channel-messages",
        help="List messages in a team channel. GET /teams/{team-id}/channels/{channel-id}/messages",
    )
    p.add_argument("--team-id", required=True, metavar="GUID", help="Team ID")
    p.add_argument("--channel-id", required=True, metavar="GUID", help="Channel ID")
    p.add_argument("--top", type=int, default=50, metavar="N", help="Max messages")
    p.add_argument(
        "--select",
        default="id,createdDateTime,lastModifiedDateTime,from,body,attachments,mentions,replyToId,webUrl",
        metavar="FIELDS",
        help="Comma-separated fields",
    )
    p.set_defaults(func=cmd_list_channel_messages)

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
        "set-work-location": cmd_set_work_location,
        "set-presence": cmd_set_presence,
        "list-channels": cmd_list_channels,
        "list-channel-messages": cmd_list_channel_messages,
    }
    func_map[args.cmd](args)


if __name__ == "__main__":
    main()
