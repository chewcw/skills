---
name: m365-device-login
description: Log in to a Microsoft 365 / Outlook / Graph account using the OAuth device-code flow, with automatic token caching and silent refresh. Use this skill whenever the user wants to authenticate to Microsoft Graph, Outlook, Exchange Online, Teams, SharePoint, or any M365 API using a client ID and tenant ID they provide — including phrases like "log me into Outlook", "connect to my M365 account", "get a Graph access token", "device code login", or any task that requires calling Microsoft Graph on the user's behalf. Also use this any time an existing M365/Graph access token might have expired and needs silent renewal or re-login before doing further work (sending mail, reading calendar, querying SharePoint, etc.). Works with any coding agent/harness, not tied to a specific tool.
---

# Microsoft 365 Device-Code Login

Gets an agent a valid Microsoft Graph access token for a user's M365 account,
using the OAuth 2.0 device-code flow, with automatic caching and silent
refresh so the human only has to do the interactive login once (until their
refresh token itself expires or is revoked).

## Prerequisites (ask the user for these if missing)

- **Client ID** and **Tenant ID** of an Azure AD app registration that:
  - Is registered as a **public client** (Authentication → "Allow public
    client flows" = Yes). Device code flow will fail without this.
  - Has the **delegated Graph permissions** the task needs (e.g.
    `Mail.Read`, `Mail.ReadWrite`, `Calendars.ReadWrite`, `User.Read`,
    `Sites.Read.All`, etc.), granted (admin consent may be required
    depending on tenant policy).
- The **scopes** actually needed for the task at hand — don't request more
  than necessary.
- `msal` available to run the script under. **Do not install it
  system-wide.** Create a dedicated virtual environment next to the script
  (once) and install `msal` into that instead:

  ```bash
  python3 -m venv .venv
  ./.venv/bin/pip install --quiet msal
  ```

  Then always invoke the script with that venv's interpreter, e.g.
  `./.venv/bin/python3 scripts/m365_login.py ...`. Reuse the same `.venv`
  on subsequent runs — only create it once per machine/checkout, and skip
  the `venv`/`pip install` steps if `.venv` already exists and importing
  `msal` in it succeeds.

If the user hasn't set up the app registration yet, tell them what's needed
above rather than guessing — this skill assumes the app already exists.

## How it works

`scripts/m365_login.py` is a single, self-contained script that:

1. Loads a persisted MSAL token cache (if one exists next to the script).
2. Tries a **silent** token acquisition first. MSAL transparently uses the
   stored **refresh token** to mint a fresh access token if the cached one
   expired — no user interaction needed. This covers the common case.
3. Only if that fails (no cached account yet, or the refresh token itself is
   dead/revoked — e.g. after ~90 days, a password reset, or admin
   revocation) does it fall back to the **interactive device-code flow**,
   which requires a human to visit a URL and type in a short code.
4. Persists the token cache and writes a small `last_login_result.json`
   with the access token + metadata, so you (the agent) never have to touch
   MSAL internals directly — just read that file.

All state files default to living **next to the script** (one fixed
location, not scattered):

| File | Purpose |
|---|---|
| `token_cache.json` | MSAL's serialized cache (access + refresh tokens). Persists across runs. Treat as a secret. |
| `last_login_result.json` | Outcome of the most recent run: `status`, `access_token`, `expires_on`, `scope`, `account_username`, `obtained_via`. |
| `device_flow_prompt.json` | Written **immediately** when an interactive login is needed, containing `verification_uri` and `user_code` — written before the script blocks waiting on the user. |

## Step-by-step: what you (the agent) should do

**Step 1 — Always try running the script first.** You don't know in
advance whether this will resolve instantly (silent/cached — typically
under 2 seconds) or require an interactive device-code login (which can
take the user several minutes, and the flow's code is only valid for ~15
minutes). Plan for both.

```bash
./.venv/bin/python3 scripts/m365_login.py \
  --client-id "<CLIENT_ID>" \
  --tenant-id "<TENANT_ID>" \
  --scopes "Mail.Read Mail.ReadWrite Calendars.ReadWrite User.Read"
```

(Set up `.venv` once as described in Prerequisites if it doesn't exist yet.)

**Step 2 — Run it in a way that can't block your whole turn.** Since you
can't know ahead of time which path it'll take, launch it as a
non-blocking/background process if your environment supports one (e.g. a
background shell, `run_in_background`, or shelling out with output
redirected to a log file and the process disowned). Redirect stdout/stderr
to a log file either way — you'll want it for troubleshooting.

If your harness genuinely has no way to run a command in the background,
run it synchronously but budget for it possibly taking several minutes, and
make sure the user knows a browser step may be coming before you start.

**Step 3 — Check for the fast path first.** Poll for `last_login_result.json`
for a few seconds after launching. If it appears with `"status": "success"`
and `"obtained_via": "silent"`, you're done — read the access token from
there and proceed with the actual M365 work. No user interaction needed,
nothing to relay.

**Step 4 — Handle the interactive path.** If `device_flow_prompt.json`
appears before a result file does, that means silent renewal failed and the
user needs to log in again. Read `verification_uri` and `user_code` from it
and tell the user clearly, e.g.:

> To reconnect your Microsoft 365 account, go to **{verification_uri}** and
> enter the code **{user_code}**. This code expires in about 15 minutes.

Then keep polling `last_login_result.json` (every ~5–10 seconds) until it
appears, checking `status`. Don't spam the user with progress updates —
one heads-up is enough; just come back once it resolves. If several minutes
pass with the process still running and no result file, it's fine to check
in once, but don't hammer the poll faster than every few seconds.

**Step 5 — Read the outcome.**
- `status: "success"` → use `access_token` as a Bearer token for Microsoft
  Graph calls (`https://graph.microsoft.com/v1.0/...`), and note
  `expires_on` (unix epoch) if you need to know when it'll need renewing —
  though in practice you'll just re-run this same script next time, which
  will renew it silently.
- `status: "error"` → check `error` / `error_description` and the log file.
  Common causes are in Troubleshooting below.

**Step 6 — Never re-run with `--force-device-flow`** unless silent renewal
is truly broken (e.g. the user explicitly says they want to switch accounts,
or you've confirmed the refresh token is dead) — it forces an unnecessary
interactive login even when a valid cached session exists.

## Security notes

- `token_cache.json` and the `access_token` field contain live credentials.
  Don't print the raw access or refresh token into chat, logs the user
  didn't ask to see, or anywhere else beyond what's needed to make the API
  call. It's fine to mention *that* login succeeded and for which account
  (`account_username`), just not the token value itself.
- Don't commit `token_cache.json` or `last_login_result.json` to version
  control if this skill's folder happens to live inside a repo.

## Troubleshooting

- **`AADSTS7000218` / "public client flow not enabled"** — the app
  registration needs "Allow public client flows" turned on.
- **`AADSTS65001` / consent required** — the requested scopes need admin or
  user consent that hasn't been granted yet; check the app's API
  permissions in Azure AD.
- **`authorization_pending` repeatedly then `expired_token`** — the user
  didn't complete the login within the code's validity window; just restart
  from Step 1.
- **Silent acquisition always fails even right after a successful login** —
  check that `--cache-file` (default: `token_cache.json` next to the
  script) is actually being reused across runs and isn't getting wiped
  between invocations.
- **`invalid_client` / wrong tenant** — double-check `--tenant-id`; using
  `common` when the app is single-tenant-only (or vice versa) can cause
  this.
