---
name: commit
description: Write a commit message for staged git changes and create the commit. Use when the user asks to commit, write a commit message, or says "commit my changes" / "commit the staged files". Only commits what is already staged — never stages files.
compatibility: Requires artefact and ai-path via uvx. Run with uvx --from chewcw-artefact@latest artefact && uvx --from chewcw-ai-path@latest ai-path
---

# Commit

Write and create a commit for staged changes only.

## Defaults

Facts come from git. No question asks for the staged set.
Amending waits for an explicit ask.

## Preconditions

1. Confirm the working directory is a git repository. If not, stop and report it.
2. List staged files with `git diff --cached --name-only`. If empty, stop and tell the user to `git add` first.
3. Never stage anything yourself — never run `git add`, `git commit -a`, or any flag/command that includes unstaged files.

## Gather context

Run these before writing the message — do not ask the user for what git already shows:

- `git log -5 --oneline` — match the recent title style/format.
- `git diff --cached --stat` — scope of the change.
- `git diff --cached` — the actual staged content. Never use `git diff` or `git diff HEAD` for this. Those can show unstaged work.

## Write the message

- Title: maximum 50 characters. Imperative mood, no trailing period. The installed `commit-msg` hook enforces this limit and the body limit. Follow the format seen in the recent log where consistent.
- Body (only when the change needs explanation beyond the title): wrap at 72 characters. The hook exempts lines that contain a URL. Say what and why, not how.
- Keep the message self-contained. A reader with only this repo must understand it.
- Do not write "per the plan", "as discussed", or "as specified".
- Do not write "final fix" when the message does not name prior attempts.
- Do not write ticket or session IDs with no lookup path in the repo.
- State what changed and why in the message itself.

Bad title: `fix stuff as discussed`
Good title: `Fix session race before write lock fires`

## Create the commit

- Run `uvx --from chewcw-artefact@latest artefact hooks install` once per repository to install the `commit-msg` and `pre-commit` hooks.
- Commit with plain `git commit` (with `-m`/`-F` as needed) so only staged files are included.
- The installed `pre-commit` hook runs `uvx --from chewcw-artefact@latest artefact plan verify` for staged files inside a sealed plan directory. Re-seal an approved plan edit with `uvx --from chewcw-artefact@latest artefact plan seal <plan-dir>`.
- Do not add files that are not already staged. Do not amend unless asked.
