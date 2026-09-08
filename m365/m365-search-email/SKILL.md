---
name: m365-search-email
description: Search an Outlook / Microsoft 365 mailbox for emails matching a subject keyword and get the Outlook web link to open the matching message. Use this skill whenever the user wants to find an email by its title/subject, get a link to a specific email, look something up in their inbox/sent items/drafts/deleted items/archive/junk/a custom folder, or asks things like "find the email about X", "get me the link to that email titled Y", or "search my mailbox for...". This skill depends on the m365-device-login skill for authentication — it does not perform login itself, so make sure a valid Microsoft Graph access token (scope Mail.Read or Mail.ReadWrite) is obtained via that skill first.
---

# Outlook Email Search (by subject)

Searches a mailbox's subject lines for a keyword via Microsoft Graph and
returns each match's `webLink` — the URL that opens that exact message in
Outlook on the web.

## Dependency: authentication comes from the m365-device-login skill

This skill does **not** log the user in itself. Before running anything
here:

1. Check your available skills for **m365-device-login**. If it isn't
   available/installed, tell the user it's required and stop.
2. Run that skill to obtain a token whose scopes include `Mail.Read` (or
   `Mail.ReadWrite`) — it's part of that skill's example scope set already.
3. Note the path to that skill's `last_login_result.json` (next to its own
   script) — you'll pass it into this skill's script.

Locate the m365-device-login skill's installed directory from your skills
listing rather than assuming a fixed path.

## Step-by-step

**Step 1 — Get the keyword.** Use whatever title/subject keyword the user
gave you. If they haven't given one yet, ask.

**Step 2 — Ask which folder(s) to search**, unless the user already said
(e.g. "search my sent items for..."). Offer the common options and let
them pick one, several, or "all":

- Inbox
- Sent Items
- Drafts
- Deleted Items
- Archive
- Junk Email
- All of the above (whole mailbox)
- A specific custom folder (if they mention one by name)

If they name a **custom folder** (not one of the well-known ones above),
run `list-folders` first to find its Graph folder ID by matching
`displayName` (case-insensitively) against what they said, then use
`--folder-id` with that ID. If it's not at the top level, mention to the
user that only top-level folders are listed by default and ask them to
confirm the parent folder, or fall back to `--folder all` if they're not
sure where it lives.

```bash
python3 scripts/search_email.py --token-file <path-to-last_login_result.json> list-folders
```

**Step 3 — Run the search.** Well-known folders accept these aliases
(comma-separate to search several at once):
`inbox`, `sent`, `drafts`, `deleted`, `archive`, `junk`, `outbox`, `all`.

```bash
# Single folder
python3 scripts/search_email.py --token-file <path> search \
  --keyword "invoice" --folder inbox

# Multiple folders at once
python3 scripts/search_email.py --token-file <path> search \
  --keyword "quarterly report" --folder inbox,sent

# Whole mailbox
python3 scripts/search_email.py --token-file <path> search \
  --keyword "invoice" --folder all

# Custom folder by ID (from list-folders)
python3 scripts/search_email.py --token-file <path> search \
  --keyword "invoice" --folder-id <id-from-list-folders>
```

Results come back sorted most-recent-first and are also saved to
`last_search_result.json` next to the script. Each result has `index`,
`subject`, `receivedDateTime`, `from`, `webLink`, `folder`, and `id`.

**Step 4 — Present results and let the user pick:**

- **0 results** — tell the user nothing matched that keyword in the
  folder(s) searched, and suggest trying a different keyword or a broader
  folder scope (e.g. `all`).
- **1 result** — no need to make them choose; just confirm it's the right
  email (show the subject/date/sender) and give them the `webLink`.
- **Several results** — list the subjects (with date and sender) so the
  user can identify the right one, then ask them to pick by number. If
  there are more than a comfortable number to read at once (roughly 10),
  show the first ~10, and offer to show more if the one they want isn't
  there yet — don't dump 50 titles in one message. Once they pick, give
  them that email's `webLink`.

Never fabricate a `webLink` — only ones returned by the script are valid.

## Notes

- The keyword search only matches the **subject** line (via Graph's
  `$search=subject:...`), not the email body — this is intentional, since
  the user is searching by "email title".
- Search results are ranked by relevance, not date, when only one folder
  is searched; when merging results from multiple folders this script
  re-sorts everything by received date (most recent first) so the combined
  list makes sense.
- `--max-results` caps the total returned (default 50). If `truncated:
  true` appears in the result, there were more matches than the cap —
  mention this to the user if it seems relevant (e.g. they may want a more
  specific keyword).

## Troubleshooting

- **HTTP 401** — the access token expired or is invalid. Go back to the
  m365-device-login skill for a fresh one (it usually renews silently).
- **HTTP 403** — the token's scopes don't include `Mail.Read`/
  `Mail.ReadWrite`, or (for `--user` on a shared mailbox) the account lacks
  delegated access to it. Re-run the login skill with that scope included.
- **HTTP 400 on `$search`** — very unusual keyword characters can trip up
  Graph's search syntax; try quoting or simplifying the keyword.
- **Connection error to graph.microsoft.com** — network/proxy/firewall
  issue; not something this script can work around.
