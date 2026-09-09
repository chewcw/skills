---
name: m365
---

# Universal Microsoft 365 (M365) Skill

Handles authentication, meeting lookups, transcripts, and any Microsoft Graph work through three bundled scripts.

Always check `scripts/.state/last_login_result.json` before any Graph call. Reuse the saved `access_token`, `client_id`, `tenant_id`, and `scope`. If the saved token includes `OnlineMeetingTranscript.Read.All`, reuse it rather than requesting new scopes.

## Scripts

- `scripts/m365_common.py` — shared helpers used by all Graph scripts: MSAL token loading (`load_token_via_msal`), authenticated Graph GET (`graph_request`), and file-path constants
- `scripts/m365_login.py` — OAuth device-code login, silent refresh, writes `scripts/.state/last_login_result.json`
- `scripts/get_meeting_transcript.py` — Retrieve meeting transcription via Graph (`/onlineMeetings/{id}/transcripts`)
- `scripts/find_meeting.py` — Search calendar events by title keyword (`contains(subject,...)`) and resolve meeting IDs
- `scripts/sharepoint-downloader/main.py` — Download video (MP4), audio (M4A), and transcript (JSON/VTT/grouped VTT) from SharePoint/Teams recording pages; uses agent-browser (headless Chrome CDP CLI) for video session capture, MSAL auth for transcripts. See `scripts/sharepoint-downloader/README-cli.md`

## Authentication (always first)

Before any Graph call, check `scripts/.state/last_login_result.json`. If `status: "success"`, reuse `access_token`, `client_id`, `tenant_id`, and `scope`. Only ask the user for missing values or new scopes needed.

If no valid token exists, run from the skill directory:

```bash
# Before any script run, activate venv and install packages locally
source .venv/bin/activate
pip install msal

python3 scripts/m365_login.py \
  --client-id "<CLIENT_ID>" \
  --tenant-id "<TENANT_ID>" \
  --scopes "Mail.Read Calendars.ReadWrite User.Read"
```

## Finding a meeting by keyword/title

Run `scripts/find_meeting.py` with optional filters:
- `--keyword` / `--title`: substring on `subject`
- `--start-from` / `--start-to`: event start range
- `--end-from` / `--end-to`: event end range
- `--attendee`: attendee email/name substring
- `--is-teams-meeting true` or `false`: `isOnlineMeeting` filter (client-side only)
- `--location` / `--venue`: `location/displayName` filter
- If none provided, paginates through all events (`@odata.nextLink`)

Always-on rules for this script:
- Do NOT include `isOnlineMeeting` in `$filter`; it does NOT support filtering (`ErrorInvalidProperty`) and must be filtered client-side.
- Do NOT include `joinWebUrl` or `joinUrl` in `$select` for events (`Microsoft.OutlookServices.Event` rejects both — triggers `RequestBroker--ParseUri` or `ErrorInvalidProperty`). The `$select` should stay to event-supported fields only (`subject,start,end,location,onlineMeeting,isOnlineMeeting,attendees`).
- Resolve meeting ID only from `onlineMeeting.id`. If `id` is `null` or missing (common when the event has no linked online meeting), transcript retrieval is blocked; never invent an ID and never fabricate transcript content. Report "No transcription access available".
- If `onlineMeeting.id` is null but the event has `onlineMeeting.joinUrl` or event-level `joinUrl`, attempt to resolve the meeting ID via `/users/{user}/onlineMeetings?$filter=JoinWebUrl eq '...'`. If resolution fails (e.g., organizer-ID mismatch between token and endpoint, or no meeting record found), still report "No transcription access available" — do not invent content.
- Extract join URLs from `onlineMeeting.joinUrl` first, then fall back to event-level `joinUrl`. Deduplicate candidates before filtering.

## Getting a meeting transcription

Run from the skill directory:

```bash
python3 scripts/get_meeting_transcript.py --user-id <id> --online-meeting-id <id>
```

Before running, activate `.venv` (e.g. `source .venv/bin/activate`) and install required libraries into the virtual environment (`pip install msal` inside `.venv`), not system-wide.

Requires transcript scopes (`callTranscript.Read.All`, `OnlineMeetingTranscript.Read.All`) — already included in saved token. Never fabricate transcript content if the endpoint returns no file; always report "No transcription access available" when `onlineMeeting.id` is missing or transcript retrieval fails.

## Downloading a SharePoint/Teams recording

For recorded meetings hosted in SharePoint/Stream, use the downloader CLI:

```bash
python3 scripts/sharepoint-downloader/main.py \
  --video-url "<sharepoint stream url>" \
  --format video-audio --filename out --transcript-format vtt
```

- Auth reuses `scripts/.state/` via `load_token_via_msal()`; video additionally requires agent-browser (`npm i -g agent-browser && agent-browser install`) to capture the session-bound `x-spopactoken` — never extract cookies or service workers.
- Hard-DRM streams (Widevine/PlayReady/FairPlay) are rejected clearly; AES-128-CBC (DASH-SEA) segments are decrypted locally.
- Concurrency budget: default 4 segments in-flight, max 16.

## References

- `references/scopes.md` — full scope list; always merge transcript scopes rather than replacing saved scopes.
- See Microsoft Graph docs: `onlineMeeting` resource (`id`, `joinUrl`, `joinWebUrl`, `videoTeleconferenceId`) vs calendar `Event` resource (`onlineMeeting` nested object, `joinUrl` event property). They use different property names for similar concepts; mix-ups trigger API errors.

## Security notes

- `scripts/.state/token_cache.json` and `access_token` are secrets — don't print them unnecessarily.
- Don't commit state files — everything in `scripts/.state/` (`last_login_result.json`, `token_cache.json`, `device_flow_prompt.json`) is git-ignored.
