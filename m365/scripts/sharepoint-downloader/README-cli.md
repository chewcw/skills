# SharePoint/Teams Recording Downloader CLI

Downloads video (MP4), audio (M4A), and transcript (JSON / VTT / grouped VTT)
from SharePoint/Teams recording pages. Part of the `m365` skill; reuses its
auth patterns.

## Installation

```bash
cd scripts
source .venv/bin/activate        # use the skill's venv, not system Python
pip install msal cryptography    # already installed if m365_login.py was used
```

Optional (video download only): [agent-browser](https://agent-browser.dev)
(`npm i -g agent-browser && agent-browser install`) provides the headless
browser session used to capture the short-lived `x-spopactoken`. Transcript
download works without it. Playwright is deliberately NOT used.

## Auth

Run the skill's device-code login once; the CLI reuses the saved token with
MSAL silent refresh (no cookie/service-worker extraction, per SKILL.md):

```bash
python3 scripts/m365_login.py \
  --client-id "<CLIENT_ID>" --tenant-id "<TENANT_ID>" \
  --scopes "Mail.Read Calendars.ReadWrite User.Read"
```

State lives in `scripts/.state/` (`last_login_result.json`, `token_cache.json`)
and is git-ignored. Transcript retrieval needs
`OnlineMeetingTranscript.Read.All` / `CallTranscript.Read.All`; merge these
into the saved scope list rather than replacing it (see `references/scopes.md`).

## Usage

```bash
# Video + audio (MP4), transcript as VTT
python3 scripts/sharepoint-downloader/main.py \
  --video-url "https://contoso.sharepoint.com/.../stream.aspx" \
  --format video-audio --filename out --transcript-format vtt

# Audio only (M4A)
python3 scripts/sharepoint-downloader/main.py \
  --video-url "<url>" --format audio-m4a --filename out

# Video only, 8 concurrent segment downloads
python3 scripts/sharepoint-downloader/main.py \
  --video-url "<url>" --format video-only --concurrency 8 --filename out

# Transcript only (json | vtt | vtt-grouped)
python3 scripts/sharepoint-downloader/main.py \
  --video-url "<url>" --transcript-format vtt-grouped --filename out
```

Options: `--format video-audio|audio-m4a|video-only` (default `video-audio`),
`--transcript-format json|vtt|vtt-grouped` (default `vtt`), `--filename`
(output base name), `--concurrency 1|2|4|8|16` (default 4).

## How it works

1. **Session capture** (video only): agent-browser opens the recording page,
   reads `window.g_fileInfo.videoManifestUrl` from the DOM, and captures the
   session-bound `x-spopactoken` from observed network requests.
2. **DASH parse**: the manifest is parsed for video/audio tracks, segment
   URLs, and AES-128-CBC (`urn:mpeg:dash:sea:2012`) key/IV info.
3. **Fetch**: init + media segments download with retry (429/503 honor
   `Retry-After`; exponential backoff capped at 30s; max 6 attempts).
4. **Decrypt**: AES-128-CBC segments are decrypted with the `cryptography`
   library (equivalent of the extension's `crypto.subtle.decrypt`).
5. **Mux**: fragmented MP4 tracks are rebuilt into a flat MP4
   (`mux_builder.py`, port of `mux-worker.js`).
6. **Transcript**: fetched via MSAL-authed Graph/SharePoint endpoints and
   converted to VTT or speaker-grouped text (`transcript_converter.py`).

## Testing

```bash
cd scripts/sharepoint-downloader
../../scripts/.venv/bin/python -m pytest .
```

## Limitations

- Hard-DRM streams (Widevine `edef8ba9-...`, PlayReady `9a04f079-...`,
  FairPlay `94ce86fb-...`) are detected and rejected before download.
- When no transcript exists, the CLI reports "No transcription access
  available" — it never fabricates content (SKILL.md rule).
- The `x-spopactoken` is short-lived; if segment fetches 401, re-run the CLI
  to recapture a fresh session.
