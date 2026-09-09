#!/usr/bin/env python3
"""CLI to retrieve Teams meeting ID and transcription via Microsoft Graph (real HTTP calls).

Usage:
    # Resolve a meeting ID from its join URL, then fetch meeting info + transcripts
    # (requires a previous m365_login.py device login)
    python3 get_meeting_transcript.py \
        --join-url "https://teams.microsoft.com/l/meetup-join/19:meeting_abc123@thread.v2/0?context={...}"

    # Fetch meeting info and transcripts using a user id + known online meeting ID
    python3 get_meeting_transcript.py \
        --user-id 6b6c2e6f-0000-0000-0000-000000000000 \
        --online-meeting-id MSoxYjIzNDk...long_id_here

    # Resolve from join URL AND specify the user id explicitly
    python3 get_meeting_transcript.py \
        --user-id adele@contoso.com \
        --join-url "https://teams.microsoft.com/l/meetup-join/19:meeting_abc123@thread.v2/0"

    # Just resolve the meeting ID from a join URL (no user-id; prints ID only)
    python3 get_meeting_transcript.py \
        --join-url "https://teams.microsoft.com/l/meetup-join/19:meeting_abc123@thread.v2/0"

Typical workflow:
    1. python3 m365_login.py                 # one-time device-code login
    2. python3 find_meeting.py --title "1:1" # find the meeting, copy meeting_id
    3. python3 get_meeting_transcript.py --user-id me --online-meeting-id <meeting_id>

Output prints the resolved meeting ID, meeting info JSON, the transcripts list,
and each transcript's transcriptContentUrl (which can be fetched to download the
transcript content).
"""  # noqa: EXE001
import argparse
import json

from m365_common import graph_request, load_token_via_msal


def main():
    parser = argparse.ArgumentParser(
        description="Retrieve meeting ID and transcription via Microsoft Graph."
    )
    parser.add_argument("--user-id", help="Graph user id (from /me)")
    parser.add_argument("--online-meeting-id", help="Meeting ID")
    parser.add_argument("--join-url", help="Meeting joinWebUrl")
    args = parser.parse_args()

    token = load_token_via_msal()

    meeting_id = args.online_meeting_id
    if args.join_url and not meeting_id:
        path = f"/communications/onlineMeetings/getAllMeetings?filter=joinWebUrl eq '{args.join_url}'"
        result = graph_request(path, token)
        if result and result.get("value"):
            meeting_id = result["value"][0].get("id")
            print(f"Resolved meeting ID from joinUrl: {meeting_id}")
        else:
            print("Failed to resolve meeting ID from joinUrl.")

    if args.user_id and meeting_id:
        result = graph_request(f"/users/{args.user_id}/onlineMeetings/{meeting_id}", token)
        print("Meeting info:", json.dumps(result, indent=2) if result else "None")

    if args.user_id and meeting_id:
        result = graph_request(
            f"/users/{args.user_id}/onlineMeetings/{meeting_id}/transcripts", token
        )
        print("Transcripts:", json.dumps(result, indent=2) if result else "None")
        if result and result.get("value"):
            for t in result["value"]:
                print("  transcriptContentUrl:", t.get("transcriptContentUrl"))


if __name__ == "__main__":
    main()
