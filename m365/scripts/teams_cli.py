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
    if not result or not result.get("access_token"):
        print(json.dumps({"status":"error","message":"Auth missing or invalid. Check .state/last_login_result.json"}), file=sys.stderr)
        sys.exit(1)
    return result


def cmd_list_teams(args):
    token = load_token()
    url = "/me/joinedTeams"
    resp = graph_request(url, token["access_token"])
    print(json.dumps(resp, indent=2))


def cmd_create_meeting(args):
    token = load_token()
    url = "/me/onlineMeetings"
    payload = {"startDateTime": args.start, "endDateTime": args.end, "subject": args.subject}
    req = urllib.request.Request(
        "https://graph.microsoft.com/v1.0/me/onlineMeetings",
        data=json.dumps(payload).encode(),
        headers={"Authorization":"Bearer "+token["access_token"],"Content-Type":"application/json"},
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
        headers={"Authorization":"Bearer "+token["access_token"],"Content-Type":"application/json"},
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
        headers={"Authorization":"Bearer "+token["access_token"],"Content-Type":"application/json"},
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
        headers={"Authorization":"Bearer "+token["access_token"],"Content-Type":"application/json"},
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
    resp = graph_request(url, token["access_token"])
    print(json.dumps(resp, indent=2))


def cmd_set_presence(args):
    token = load_token()
    url = "/me/presence"
    payload = {}
    if args.activity: payload["activity"] = args.activity
    if args.availability: payload["availability"] = args.availability
    if args.status_message: payload["statusMessage"] = {"message": {"content": args.status_message}}
    req = urllib.request.Request(
        "https://graph.microsoft.com/v1.0/me/presence",
        data=json.dumps(payload).encode() if payload else None,
        headers={"Authorization":"Bearer "+token["access_token"],"Content-Type":"application/json"},
        method="PATCH"
    )
    try:
        with urllib.request.urlopen(req) as r:
            resp = json.loads(r.read())
    except urllib.error.HTTPError as e:
        resp = None
        print(f"Graph API error ({e.code}): {e.read().decode()}", file=sys.stderr)
    print(json.dumps(resp, indent=2))


def main():
    parser = argparse.ArgumentParser(description="Microsoft Teams CLI")
    sub = parser.add_subparsers(dest="cmd")

    # list-joined-teams
    sub.add_parser("list-joined-teams", help="List joined teams")

    # create-meeting
    p = sub.add_parser("create-meeting", help="Create online meeting")
    p.add_argument("--subject", required=True)
    p.add_argument("--start", required=True)
    p.add_argument("--end", required=True)

    # post-channel-message
    p = sub.add_parser("post-channel-message", help="Post message to channel")
    p.add_argument("--team-id", required=True)
    p.add_argument("--channel-id", required=True)
    p.add_argument("--body", required=True)

    # post-meeting-link
    p = sub.add_parser("post-meeting-link", help="Create meeting and post link to channel")
    p.add_argument("--team-id", required=True)
    p.add_argument("--channel-id", required=True)
    p.add_argument("--subject", required=True)
    p.add_argument("--start", required=True)
    p.add_argument("--end", required=True)

    # get-presence
    sub.add_parser("get-presence", help="Get user presence")

    # set-presence
    p = sub.add_parser("set-presence", help="Set user presence")
    p.add_argument("--activity", default=None)
    p.add_argument("--availability", default=None)
    p.add_argument("--status-message", default=None)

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
