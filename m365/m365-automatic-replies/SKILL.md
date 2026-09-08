---
name: m365-automatic-replies
description: Configure Outlook / Microsoft 365 automatic replies (out-of-office / OOO / vacation responder) via Microsoft Graph — check the current status, turn it on or off, or schedule it for a date range with custom internal/external messages. Use this skill whenever the user wants to set an out-of-office message, enable/disable automatic replies, check whether their auto-reply is currently on, or schedule a vacation responder for their Outlook/M365 mailbox. This skill depends on the m365-device-login skill for authentication — it does not perform login itself, so make sure a valid Microsoft Graph access token (scope MailboxSettings.ReadWrite) is obtained via that skill first.
---

# Outlook Automatic Replies (Out-of-Office)

Gets or sets the "Automatic Replies" setting on an M365/Outlook mailbox via
Microsoft Graph (`GET`/`PATCH .../mailboxSettings`).

## Dependency: authentication comes from the m365-device-login skill

This skill does **not** log the user in itself — it only talks to Graph
once it already has a valid access token. Before running anything here:

1. Check your available skills for **m365-device-login**. If it isn't
   available/installed, tell the user it's required for this to work and
   stop — don't attempt to reimplement login logic in this skill.
2. Run that skill to obtain a token whose scopes include
   `MailboxSettings.ReadWrite` (it's part of that skill's example scope
   set already — if the app registration's grant doesn't include it,
   authentication will succeed but the Graph calls below will 403).
3. That skill writes its outcome to a `last_login_result.json` file
   (located next to its own script). Note that file's path — you'll pass
   it straight into this skill's script.

Locate the m365-device-login skill's own installed directory from your
skills listing rather than assuming a fixed path — installations can live
in different places depending on the environment.

## Running this skill's script

`scripts/outlook_auto_reply.py` needs only the Python standard library —
no packages to install, no venv needed for this one.

It never performs login on its own; give it a token one of these ways:
- `--token-file <path>` — any JSON file with an `access_token` field. This
  is the easy path: just point it straight at the m365-device-login
  skill's `last_login_result.json`.
- `--access-token <token>` — the raw token string.
- `GRAPH_ACCESS_TOKEN` environment variable.

### Check current status first (recommended before changing anything)

```bash
python3 scripts/outlook_auto_reply.py --token-file <path-to-last_login_result.json> get
```

Prints the current `automaticRepliesSetting` (status, audience, messages,
schedule if any) and saves it to `last_operation_result.json` next to this
script.

### Schedule an out-of-office for a date range

This mailbox is fixed to **UTC+08:00** (Malaysia/Singapore) and a
**Monday–Friday work week**, so you only need to supply the away dates —
timezone and message text are automatic:

```bash
python3 scripts/outlook_auto_reply.py --token-file <path> set \
  --status scheduled \
  --start 2026-08-25 --end 2026-08-25 \
  --external-audience all
```

- `--start`/`--end` accept a bare date (`YYYY-MM-DD`, which becomes
  00:00:00 for start / 23:59:59 for end) or a full ISO datetime if a
  specific time of day is needed. For a single day away, use the same
  date for both.
- The reply message is **always** generated automatically as:
  `"I am out of office and will be back on <date>"`, where `<date>` is the
  next working day after `--end`, skipping Saturday/Sunday (e.g. an `--end`
  of Friday resolves to the following Monday). Don't pass `--message` for
  scheduled replies — it's ignored (the script prints a note if you do).
- Timezone defaults to `Singapore Standard Time` (UTC+08:00) automatically;
  no need to pass `--timezone` unless this ever needs to change.
- The generated message is plain text, so it's wrapped into a minimal HTML
  body automatically — no `--raw-html` needed for this case.

### Turn it on indefinitely (no end date)

There's no "away date" to compute a return date from here, so `--message`
still needs to be provided explicitly for this case:

```bash
python3 scripts/outlook_auto_reply.py --token-file <path> set \
  --status alwaysEnabled --message "Please contact my manager for anything urgent."
```

### Turn it off

```bash
python3 scripts/outlook_auto_reply.py --token-file <path> set --status disabled
```

### Shared mailbox (optional)

If the user is configuring a shared mailbox they have delegated access to
rather than their own, add `--user <email-or-UPN>` (default is `me`, the
signed-in account).

## Before running `set`, confirm with the user

For a scheduled OOO, the message and timezone are fixed — you only need:
- The away date(s) (`--start`/`--end`). If it's a single day, use it for
  both. Remember `--end` drives the auto-computed return date, so make
  sure it's the *last* day away, not the first day back.
- Who outside the org should get a reply (`none` / `contactsOnly` / `all`)
  — this affects whether unknown senders outside the company see the OOO
  text at all. Default is `all`.

For `alwaysEnabled` (no end date), you still need actual message text from
the user since there's no away-date to compute a return date from.

## Reading the result

Both `get` and `set` write `last_operation_result.json` next to the script
and print the outcome. `http_status: 200` with `status_ok: true` means it
worked — report back the resulting `automaticRepliesSetting` in plain
language (e.g. "Automatic replies are on, back message set to 'I am out
of office and will be back on 31st of August', scheduled through Aug 28").

## Troubleshooting

- **HTTP 401** — the access token expired or is invalid. Go back to the
  m365-device-login skill and get a fresh one (it'll usually renew
  silently); don't try to patch around this here.
- **HTTP 403** — the token's scopes don't include `MailboxSettings.ReadWrite`,
  or (if using `--user` for a shared mailbox) the account lacks delegated
  access to that mailbox. Re-run the login skill with that scope included,
  or check the app registration's granted permissions.
- **HTTP 400 with a message about `scheduledStartDateTime`** — usually a
  malformed date/time or unrecognized time zone name; double check
  `--start`/`--end`/`--timezone`.
- **Connection error to graph.microsoft.com** — network/proxy/firewall
  issue reaching Graph; not something this script can work around.
