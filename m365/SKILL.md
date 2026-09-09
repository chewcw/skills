---
name: m365
---

# Universal Microsoft 365 (M365) Skill

Handles authentication, meeting lookups, transcripts, SharePoint/Teams recording downloads, and any Microsoft Graph work through four bundled CLI entry points plus a shared helper module.

Always check `scripts/.state/last_login_result.json` before any Graph call. Reuse the saved `access_token`, `client_id`, `tenant_id`, and `scope`. If the saved token includes `OnlineMeetingTranscript.Read.All`, reuse it rather than requesting new scopes.

## Scripts

- `scripts/m365_common.py` — shared helpers used by all Graph scripts: MSAL token loading (`load_token_via_msal`), authenticated Graph GET (`graph_request`), and file-path constants (`scripts/.state/`)
- `scripts/m365_login.py` — OAuth device-code login, silent refresh, writes `scripts/.state/last_login_result.json`; token cache in `scripts/.state/token_cache.json`
- `scripts/find_meeting.py` — Search calendar events with flexible filters (title/keyword, time windows, attendee, Teams-meeting flag, location) and resolve meeting IDs
- `scripts/get_meeting_transcript.py` — Retrieve meeting transcription via Graph (`/onlineMeetings/{id}/transcripts`)
- `scripts/sharepoint-downloader/main.py` — Download video (MP4), audio (M4A), and transcript (JSON/VTT/grouped VTT) from SharePoint/Teams recording pages; uses agent-browser (headless Chrome CDP CLI) for video session capture, MSAL auth for transcripts. Details in `scripts/sharepoint-downloader/README-cli.md`

## Authentication (always first)

Before any Graph call, check `scripts/.state/last_login_result.json`. If `status: "success"`, reuse `access_token`, `client_id`, `tenant_id`, and `scope`. Only ask the user for missing values or new scopes needed.

If no valid token exists, run from the skill directory:

```bash
# Before any script run, activate the scripts/ venv and install packages there
# (never system-wide). The venv lives at scripts/.venv.
source scripts/.venv/bin/activate
pip install msal            # + cryptography for sharepoint-downloader
                            # + pytest for running the test suite

python3 scripts/m365_login.py \
  --client-id "<CLIENT_ID>" \
  --tenant-id "<TENANT_ID>" \
  --scopes "Mail.Read Calendars.ReadWrite User.Read"
```

Login behavior: tries MSAL silent acquisition from the persisted cache first, and only falls back to the interactive device-code flow when no cached account exists or the refresh token is dead. The device-code prompt is written to `scripts/.state/device_flow_prompt.json` the moment it's issued, so background callers can poll it instead of waiting for the run to finish.

## Finding a meeting by keyword/title

Run `scripts/find_meeting.py` with optional filters (all AND-ed together):
- `--keyword` / `--title`: substring on `subject`
- `--start-from` / `--start-to` / `--end-from` / `--end-to`: ISO datetime range filters
- `--attendee`: attendee email/name substring (forces `attendees` `$expand`)
- `--is-teams-meeting true` or `false`: `isOnlineMeeting` filter (client-side only)
- `--location` / `--venue`: `location/displayName` filter (`--venue` is an alias)
- `--user-id`: query another user's calendar (default `me`)
- `--select`: comma-separated fields to return
- If none provided, paginates through all events (`@odata.nextLink`, capped at 20 pages)

Output is JSON: `filters_applied`, `count`, and `matches` (each with `title`, `meeting_id`, `start`, `end`, `join_web_url`, `location`, `isOnlineMeeting`, `attendees`).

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

Before running, activate `scripts/.venv` (e.g. `source scripts/.venv/bin/activate`) and install required libraries into the virtual environment (`pip install msal` inside `scripts/.venv`), not system-wide.

Requires transcript scopes (`callTranscript.Read.All`, `OnlineMeetingTranscript.Read.All`) — already included in saved token. Never fabricate transcript content if the endpoint returns no file; always report "No transcription access available" when `onlineMeeting.id` is missing or transcript retrieval fails.

## Downloading a SharePoint/Teams recording

For recorded meetings hosted in SharePoint/Stream, use the downloader CLI (`scripts/sharepoint-downloader/`):

```bash
python3 scripts/sharepoint-downloader/main.py \
  --video-url "<sharepoint stream url>" \
  --format video-audio --filename out --transcript-format vtt
```

- `--format video-audio|audio-m4a|video-only` (default `video-audio`), `--transcript-format json|vtt|vtt-grouped` (default `vtt`), `--filename` (output base), `--concurrency 1|2|4|8|16` (default 4).
- Auth reuses `scripts/.state/` via `load_token_via_msal()`; video additionally requires agent-browser (`npm i -g agent-browser && agent-browser install`) to capture the session-bound `x-spopactoken` — never extract cookies or service workers. Transcript-only use works without agent-browser.
- Module layout: `dash_parser.py` (manifest + AES-128-CBC key/IV), `segment_fetcher.py` (retry + decrypt), `mux_builder.py` (fMP4 → flat MP4), `transcript_converter.py` (VTT/grouped VTT), `video_download.py`, `transcript_download.py`, `drm.py`.
- Hard-DRM streams (Widevine/PlayReady/FairPlay) are rejected clearly; AES-128-CBC (DASH-SEA) segments are decrypted locally.
- Concurrency budget: default 4 segments in-flight, max 16; 429/503 retry honors `Retry-After`, exponential backoff capped at 30s, max 6 attempts.
- If segment fetches return 401, the `x-spopactoken` expired — re-run the CLI to recapture a fresh session.

## Testing

```bash
cd scripts/sharepoint-downloader
../../scripts/.venv/bin/python -m pytest .
```

45 tests cover CLI args, auth integration, transcript conversion, DASH parsing, retry/backoff, AES decryption, mux box building, DRM detection, and end-to-end dispatch (browser/network mocked — no live calls needed).

## References

- `references/scopes.md` — full scope list; always merge transcript scopes rather than replacing saved scopes.
- `references/graph-event-resolution.md` — Graph event/meeting ID resolution notes, including the `urllib` fallback when `msal` is not importable.
- See Microsoft Graph docs: `onlineMeeting` resource (`id`, `joinUrl`, `joinWebUrl`, `videoTeleconferenceId`) vs calendar `Event` resource (`onlineMeeting` nested object, `joinUrl` event property). They use different property names for similar concepts; mix-ups trigger API errors.

## Security notes

- `scripts/.state/token_cache.json` and `access_token` are secrets — don't print them unnecessarily.
- Don't commit state files — everything in `scripts/.state/` (`last_login_result.json`, `token_cache.json`, `device_flow_prompt.json`) is git-ignored.
