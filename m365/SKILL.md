---
name: m365
description: M365 skill for Microsoft 365 auth, calendar, Teams, SharePoint, Graph, meeting transcripts, and recordings. 
triggers: calendar event, Teams meeting, SharePoint download, Graph token, authenticate M365, meeting lookup, transcript retrieval
user_locked: true
---

# Universal Microsoft 365 (M365) Skill

Handles authentication, meeting lookups, transcripts, SharePoint/Teams recording downloads, and any Microsoft Graph work through four bundled CLI entry points plus a shared helper module.

Always check `scripts/.state/last_login_result.json` before any Graph call. Reuse the saved `access_token`, `client_id`, `tenant_id`, and `scope`. If the saved token includes `OnlineMeetingTranscript.Read.All`, reuse it rather than requesting new scopes.

## Scripts

- `scripts/m365_common.py` — shared helpers used by all Graph scripts: MSAL token loading (`load_token_via_msal`), authenticated Graph GET (`graph_request`), and file-path constants (`scripts/.state/`)
- `scripts/m365_login.py` — OAuth device-code login, silent refresh, writes `scripts/.state/last_login_result.json`; token cache in `scripts/.state/token_cache.json`
- `scripts/get_meeting_transcript.py` — MISSING. Skill references transcript retrieval via `/onlineMeetings/{id}/transcripts`, but the script is not present; no CLI subcommand downloads transcripts solely through this skill.
- `scripts/calendar_cli.py` — General-purpose calendar CLI for any agent. Subcommands: `event` (list/create/update/delete + recurring/reminders/sensitivity/timezone/attendees/attachments), `ooof` (get/set automatic replies), `calendar` (list calendars), `freebusy` (schedule/getAvailability), `notifications` (delta changes), `search` (keyword/time/attendee filters). Outputs JSON. Uses `m365_common` auth; never references `m365_login.py` in output. Exit codes: 0/1/2.
- `scripts/sharepoint_cli.py` — SharePoint site/drive/item/download CLI (`sites`, `drives`, `items`, `download`, `update-item`). Uses `m365_common` auth with `Sites.Read.All`, `Files.ReadWrite.All`. Does NOT search docs by keyword; only lists sites (`/sites`) and list items by site/list ID. Must be used before claiming no site access exists.
- `scripts/teams_cli.py` — Microsoft Teams CLI for any agent. Subcommands: `list-joined-teams` (GET /me/joinedTeams), `create-meeting` (POST /me/onlineMeetings), `post-channel-message` (POST /teams/{team-id}/channels/{channel-id}/messages), `post-meeting-link` (combined meeting + post), `get-presence` (GET /me/presence), `set-presence` (POST /me/presence/setPresence — note: POST, not PATCH; `sessionId` must be the app GUID from the saved `client_id`, `availability`/`activity` must be a valid MS-documented pair, and `Offline` does not pair with any tested activity for this registered app). Uses `m365_common` auth. Requires scopes: `Teams.Read.All`, `Calendars.ReadWrite`, `ChannelMessage.Send`, `Presence.ReadWrite`. Outputs JSON; exit codes 0/1/2. Has comprehensive help texts (`--help` and per-subcommand `--help`) describing endpoints, permissions, args, and output format.
- `scripts/sharepoint-downloader/bin.js` — Node/TS CLI (Playwright) to download video (MP4), audio (M4A), and transcripts (JSON/VTT/grouped) from SharePoint/Teams recording URLs. One-time `node scripts/sharepoint-downloader/bin.js login` saves a persistent browser session to `scripts/sharepoint-downloader/.auth/` (git-ignored). Run `node scripts/sharepoint-downloader/bin.js --help` for full usage — the help text is the authoritative doc (commands, flags, exit codes, limitations). Independent of MSAL/Graph auth — do not pass Graph tokens to it.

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

## Calendar queries (any agent)

ALWAYS interpret the user's calendar query as Kuala Lumpur (MYT / Asia/Kuala_Lumpur, UTC+8) timezone. When creating events, reading times, or interpreting `--start` / `--end`, assume the user's context is Kuala Lumpur time unless explicitly stated otherwise. Use `--timezone "Asia/Kuala_Lumpur"` or `"Singapore Standard Time"` / `"Pacific Standard Time"` mapped accordingly for event creation.

For any calendar-related work (list events, create/update/delete, out-of-office, free/busy, notifications, search), use `python3 scripts/calendar_cli.py <subcommand>`.

Always check auth first (`scripts/.state/last_login_result.json`). The CLI reads the saved token via MSAL (`load_token_via_msal`); it never references `m365_login.py` in its output. It exits with JSON and code 1 if auth is missing.

Key subcommands:
- `event list` — read events; `event create/update/delete` with flags (`--event-id`, `--recurring`, `--reminder`, `--sensitivity`, `--timezone`, `--attendee`, `--attachment-file`)
- `ooof --get` / `--set` — automatic replies (`/me/mailboxSettings`)
- `calendar` — list calendars (`/me/calendars`)
- `freebusy --user-id me --start ... --end ...` — schedule/getAvailability
- `notifications` — delta change notifications
- `search --keyword ... [--start-from ... --end-to ... --attendee ... --is-teams true/false --venue ... --location ... --user-id ... --select ...]` — event search with attendee/Teams/venue filters, pagination (20-page cap), and meeting-ID resolution (`onlineMeeting.id` → `/onlineMeetings`). Outputs JSON: `filters_applied`, `count`, `matches` (`title`, `meeting_id`, `start`, `end`, `join_web_url`, `location`, `isOnlineMeeting`, `attendees`).

Output is JSON. Exit codes: 0 = success, 1 = auth/graph error, 2 = bad invocation.

## Calendar event creation (direct Graph — when CLI broken)

When `calendar.py event create` is unavailable (import failure or missing flags for `showAs`/timezone), use MSAL silent refresh + `urllib.request` POST to `/me/calendar/events`. Always include:
- `subject`, `start` (`dateTime` + `timeZone`), `end` (`dateTime` + `timeZone`)
- `showAs`: `oof` for out-of-office, `busy`, `tentative`, `free`, or `workingElsewhere`
- `timezone`: name from IANA (e.g. `Pacific Standard Time`); default to user's zone or `UTC`
- `body`: `{"contentType":"HTML","content":"..."}` optional

After POST, verify the response JSON has `showAs` matching the request and `id` present; if `showAs` is missing, the event may not reflect the intended status.

## Finding a meeting by keyword/title

Use `python3 scripts/calendar_cli.py search` with optional filters (all AND-ed together):
- `--keyword` / `--title`: substring on `subject` (`--keyword`)
- `--start-from` / `--end-to`: ISO datetime range filters (`start-from` / `end-to`)
- `--attendee`: attendee email/name substring (forces `attendees` `$expand`)
- `--is-teams true` or `false`: `isOnlineMeeting` filter (client-side only)
- `--location` / `--venue`: `location/displayName` filter (`--venue` alias)
- `--user-id`: query another user's calendar (default `me`)
- `--select`: comma-separated fields to return (default includes `onlineMeeting`, `isOnlineMeeting`, `attendees`)
- If none provided, paginates through all events (`@odata.nextLink`, capped at 20 pages)

Output is JSON: `filters_applied`, `count`, and `matches` (each with `title`, `meeting_id`, `start`, `end`, `join_web_url`, `location`, `isOnlineMeeting`, `attendees`).

- Always-on rules for `search`:
- Do NOT include `isOnlineMeeting` in `$filter`; it does NOT support filtering (`ErrorInvalidProperty`) and must be filtered client-side.
- Do NOT include `joinWebUrl` or `joinUrl` in `$select` for events (`Microsoft.OutlookServices.Event` rejects both — triggers `RequestBroker--ParseUri` or `ErrorInvalidProperty`). The `$select` should stay to event-supported fields only (`subject,start,end,location,onlineMeeting,isOnlineMeeting,attendees`).
- Resolve meeting ID only from `onlineMeeting.id`. If `id` is `null` or missing, transcript retrieval is blocked; never invent an ID. Report `"No transcription access available"`.
- If `onlineMeeting.id` is null but event has `onlineMeeting.joinUrl` or event-level `joinUrl`, attempt resolution via `/users/{user}/onlineMeetings?$filter=JoinWebUrl eq '...'`. If resolution fails, still report `"No transcription access available"`.
- Caveat (verified via CLI): when the meeting organizer differs from the token user, `/users/{user}/onlineMeetings?$filter=JoinWebUrl eq '...'` cannot resolve the meeting ID; output remains `meeting_id: "No transcription access available"`.
- Extract join URLs from `onlineMeeting.joinUrl` first, then fall back to event-level `joinUrl`. Deduplicate candidates before filtering.

## Testing

```bash
# Python scripts (from skill root)
cd scripts && ./.venv/bin/python -m pytest ..

# sharepoint-downloader (Node/TS)
cd scripts/sharepoint-downloader && npm test && npm run typecheck
```

The Node suite covers transcript conversion, DASH parsing (SEA + DRM fixtures), retry/backoff, AES decryption, mux box building, filename sanitization, capture helpers, and CLI dispatch (browser/network mocked — no live calls needed).

## Transcript retrieval

- `scripts/get_meeting_transcript.py` does NOT exist. There is no bridge from `calendar_cli.py search`'s `meeting_id` output to a downloaded transcript file using only this skill's CLI.
- The skill's docs reference `/onlineMeetings/{id}/transcripts`, but solely using the bundled Python CLI cannot retrieve or download the transcript.
- For video/audio/transcript download, use the separate `scripts/sharepoint-downloader/bin.js` (Node/TS CLI, Playwright-based). It is independent of MSAL/Graph auth: run `node scripts/sharepoint-downloader/bin.js login` once to save a persistent browser session (`scripts/sharepoint-downloader/.auth/`), then provide the SharePoint/Teams recording URL (not the Graph meeting ID) to download MP4/M4A/JSON/VTT. See `node scripts/sharepoint-downloader/bin.js --help` for authoritative usage.
- Actual working path: `python3 scripts/calendar_cli.py search ...` (to locate event and `join_web_url`) → manually obtain SharePoint recording URL → `node scripts/sharepoint-downloader/bin.js` with that URL. There is no automated meeting-ID → transcript-file pipeline within this skill.

## References

- `references/scopes.md` — full scope list; always merge transcript scopes rather than replacing saved scopes.

## Security notes

- `scripts/.state/token_cache.json` and `access_token` are secrets — don't print them unnecessarily.
- Don't commit state files — everything in `scripts/.state/` (`last_login_result.json`, `token_cache.json`, `device_flow_prompt.json`) is git-ignored.
