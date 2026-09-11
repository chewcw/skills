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
- `scripts/calendar_cli.py` — Calendar + mail CLI. Subcommands: `event` (list/create/update/delete), `ooof`, `calendar`, `freebusy`, `notifications`, `search`, `calendarview`, `mail` (`schedule` / `list` / `get` / `search`). Mail uses `Mail.Send` + `Mail.Read`; outputs include `conversationId`, `parentFolderId`, `webLink`, `isRead`, `isDraft`, `importance`, `hasAttachments`, `categories`, `bodyPreview`, `flag`.
- `scripts/sharepoint_cli.py` — SharePoint site/drive/item/download CLI (`sites`, `drives`, `items`, `download`, `update-item`). Uses `m365_common` auth with `Sites.Read.All`, `Files.ReadWrite.All`. Does NOT search docs by keyword; only lists sites (`/sites`) and list items by site/list ID. Must be used before claiming no site access exists.
- `scripts/teams_cli.py` — Microsoft Teams CLI for any agent. Subcommands: `list-joined-teams` (GET /me/joinedTeams), `create-meeting` (POST /me/onlineMeetings), `post-channel-message` (POST /teams/{team-id}/channels/{channel-id}/messages), `post-meeting-link` (combined meeting + post), `get-presence` (GET /me/presence), `set-presence` (POST /me/presence/setPresence — note: POST, not PATCH; `sessionId` must be the app GUID from the saved `client_id`, `availability`/`activity` must be a valid MS-documented pair, and `Offline` does not pair with any tested activity for this registered app). Uses `m365_common` auth. Requires scopes: `Teams.Read.All`, `Calendars.ReadWrite`, `ChannelMessage.Send`, `Presence.ReadWrite`. Outputs JSON; exit codes 0/1/2. Has comprehensive help texts (`--help` and per-subcommand `--help`) describing endpoints, permissions, args, and output format.
- `scripts/browser/bin.js` — Node/TS CLI (Playwright) unified browser automation: `login`, `download`, `inspect`. One-time `node scripts/browser/bin.js login` saves a persistent browser session to `scripts/browser/src/browser/.auth/` (git-ignored). `download` fetches video (MP4), audio (M4A), transcripts (JSON/VTT/grouped) from SharePoint/Teams recording URLs. `inspect` captures a SharePoint stream URL from an Outlook event URL (from `calendar_cli.py search`). Run `node scripts/browser/bin.js --help` for full usage — the help text is the authoritative doc (commands, flags, exit codes, limitations). Independent of MSAL/Graph auth — do not pass Graph tokens to it.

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
- `search --keyword ... [--start-from ... --end-to ... --attendee ... --is-teams true/false --venue ... --location ... --user-id ... --select ...]` — event search with attendee/Teams/venue filters, pagination (20-page cap), and meeting-ID resolution (`onlineMeeting.id` → `/onlineMeetings`). Outputs JSON: `filters_applied`, `count`, `matches` (`title`, `meeting_id`, `start`, `end`, `outlook_url`, `join_web_url`, `location`, `isOnlineMeeting`, `attendees`).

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

Output is JSON: `filters_applied`, `count`, and `matches` (each with `title`, `meeting_id`, `start`, `end`, `outlook_url`, `join_web_url`, `location`, `isOnlineMeeting`, `attendees`).

- Always-on rules for `search`:
- Do NOT include `isOnlineMeeting` in `$filter`; it does NOT support filtering (`ErrorInvalidProperty`) and must be filtered client-side.
- Do NOT include `joinWebUrl` or `joinUrl` in `$select` for events (`Microsoft.OutlookServices.Event` rejects both — triggers `RequestBroker--ParseUri` or `ErrorInvalidProperty`). The `$select` should stay to event-supported fields only (`subject,start,end,location,onlineMeeting,isOnlineMeeting,attendees`).
- Resolve meeting ID only from `onlineMeeting.id`. If `id` is `null` or missing, transcript retrieval is blocked; never invent an ID. Report `"No transcription access available"`.
- If `onlineMeeting.id` is null but event has `onlineMeeting.joinUrl` or event-level `joinUrl`, attempt resolution via `/users/{user}/onlineMeetings?$filter=JoinWebUrl eq '...'`. If resolution fails, still report `"No transcription access available"`.
- Caveat (verified via CLI): when the meeting organizer differs from the token user, `/users/{user}/onlineMeetings?$filter=JoinWebUrl eq '...'` cannot resolve the meeting ID; output remains `meeting_id: "No transcription access available"`.
- Extract join URLs from `onlineMeeting.joinUrl` first, then fall back to event-level `joinUrl`. Deduplicate candidates before filtering.

## Meeting transcript workflow (mandatory)

Whenever the user asks for the transcript (or video/audio/transcript) of a specific meeting, ALWAYS follow this 3-step chain. Do NOT use Graph `onlineMeeting/transcripts` — use browser automation end-to-end.

1. Search the meeting to get its Outlook URL:
```bash
source scripts/.venv/bin/activate
python3 scripts/calendar_cli.py search --keyword "<meeting keywords from user>"
```
Output JSON: `count`, `matches` (each with `title`, `start`, `end`, `outlook_url` (= Graph `webLink`), `meeting_id`, `join_web_url`, `location`, `isOnlineMeeting`, `attendees`).
- If `count == 0`: report no match, suggest broader keywords or `--start-from/--end-to` range.
- If `count > 1`: STOP and ask the user to pick from `title` + `start` list. Never auto-pick.
- If `count == 1`: take its `outlook_url` to step 2.

2. Resolve the SharePoint recording URL from the Outlook URL:
```bash
node scripts/browser/bin.js inspect "<outlook_url>" --timeout 90
```
Prints the SharePoint `stream.aspx?...` URL to stdout. Flow: opens Outlook event -> clicks `View recap` (opens Teams recap popup) -> clicks `Watch in browser` (`[data-tid="recap-open-in-stream-button"]`) -> waits for load -> copies address -> returns. If it fails, retry with `--headed` for debug.

3. Download using browser defaults (follow CLI defaults unless user overrides):
```bash
node scripts/browser/bin.js download "<sharepoint_url>"
```
Defaults: `--format all` (video-audio + transcript), `--transcript-format vtt-grouped`, `--out ./downloads`, `--concurrency 4`, `--timeout 60`. Use `--format transcript` only when user explicitly wants transcript-only. See `node scripts/browser/bin.js --help` for authoritative flags.

Auth: `browser` uses its own Playwright profile (`scripts/browser/src/browser/.auth/`), independent of MSAL/Graph. If `inspect`/`download` reports missing session, run `node scripts/browser/bin.js login` once, then retry.

## Mail commands (`mail` subcommand)

`calendar_cli.py mail` supports four sub-actions (`schedule`, `list`, `get`, `search`). Requires `Mail.Send` (schedule) and `Mail.Read` (list/get/search); `get_token()` includes both.

- `mail schedule --to EMAIL --subject TEXT [--body ...] [--send-at "..."] [--draft]` — `POST /me/messages` with `singleValueExtendedProperties` (`String {66f3a34c-4fc9-462e-a9aa-3ad34c142aa7} Name SingleSendReceive`). Creates a draft (`isDraft: true`) that sends at `--send-at`.
- `mail list [--top N]` — `GET /me/messages` with `$select=...` (default `id,conversationId,parentFolderId,subject,from,toRecipients,ccRecipients,bccRecipients,receivedDateTime,sentDateTime,isRead,isDraft,importance,hasAttachments,categories,bodyPreview,flag,webLink`). Output: `message_id`, `conversationId`, `parentFolderId`, `subject`, `from`, `toRecipients`, `receivedDateTime`, `sentDateTime`, `isRead`, `isDraft`, `importance`, `hasAttachments`, `categories`, `bodyPreview`, `flag`, `webLink`.
- `mail get --message-id <GUID>` — single message with same fields; includes `webLink` (Outlook web URL, e.g. `https://outlook.office365.com/owa/?ItemID=...`).
- `mail search --keyword ... [--from-email ...] [--received-after ...] [--received-before ...] [--top N]` — `GET /me/messages` with `$filter` (`contains(subject,'...')`, `contains(from/emailAddress/address,'...')`, `receivedDateTime ge/le`). Same output fields including `conversationId`, `parentFolderId`, `webLink`.

Always check the response has `status: ok` and `message_id` present; `isDraft` indicates draft state.

## References

- `references/scopes.md` — full scope list; always merge transcript scopes rather than replacing saved scopes.

## Security notes

- `scripts/.state/token_cache.json` and `access_token` are secrets — don't print them unnecessarily.
- Don't commit state files — everything in `scripts/.state/` (`last_login_result.json`, `token_cache.json`, `device_flow_prompt.json`) is git-ignored.
