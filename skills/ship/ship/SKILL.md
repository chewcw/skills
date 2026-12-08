---
name: ship
description: Produce the shipping artifacts for finished work — PR description from the commit range, changelog entry, release notes — verify the merge landed green, and clean up the branch and worktree after it merges. Use when a PR is about to be created (finish-branch option 2), when the user says "open the PR", "write the release notes", "ship it", or after a merge to confirm the result.
---

# Ship

The work is verified and reviewed; this skill makes it legible to everyone
outside the session. Mechanics only — tagging, publishing, and deploying
always wait for an explicit human request in this session.

## Preconditions

Run `verify-completion` first if it has not run on this tree in
this session. A red suite stops everything here.

Stop rule: this skill writes text. It never runs `git tag`, `npm publish`, or any deploy command. Those wait for an explicit human request in this session. Say the draft is ready and stop.

**When the human then asks for the release itself**, that is the `release` skill, not this one: version, tag, publish, deploy, rollout, rollback plan. Say which one you are switching to. If `release` is not installed, do the same steps by hand from this file's stop rule and say so.

## 1. PR Description

Write it from evidence already in the repo, not from chat memory:

- `git log --oneline <base>..HEAD` — the commit list.
- `git diff --stat <base>..HEAD` — the scope.
- The plan's `00-index.md` goal line, or the spec's `## Problem Statement`,
  or the issue body — the "why".

Structure:

```
## What
One paragraph: the outcome, in behavior terms.

## Why
The problem, one or two sentences. Link the issue number; the plan's
`issue:` field has it.

## How
Three to five bullets, the load-bearing decisions only (an approach worth
recording, a trade-off, a constraint honored). Not a file list.

## Tests
The exact command run and the counts from the last green run.

## Review
One line: loop used (code-review / dual-blind-review), open findings parked with
rulings, or "clean".
```

Create it with:

```bash
gh pr create --base <base-branch> --title "<what>" --body "$(cat PR_BODY.md)"
```

When no `gh` CLI exists, use the forge creation URL from push output.

Match the repo's PR template if one exists. Every claim in the description
must trace to an artifact — no "improves performance" without the number.

## 2. Changelog

Only if the repo keeps one (`CHANGELOG.md` or `changelog/`):

- Add one entry per user-visible change, under the unreleased/tip heading.
- Behavior language, not commit language ("Search now matches partial
  words", not "fix search regex bug").
- Internal-only changes (refactors, test moves) get no entry. If the file
  format is unclear from existing entries, follow the most recent ones.

## 3. Release Notes (only on explicit human request)

When the human asks for a release: draft the notes from the changelog range
and the merged PRs since the last tag (`git tag` + `git log <last-tag>..HEAD
--oneline`). Show the draft. The human cuts the tag and publishes; this
skill never runs `git tag`, `npm publish`, or any deploy command itself.

## Secrets pass

Run before push or PR create. Check the diff for keys, tokens, and passwords:

```bash
git diff --stat <base>..HEAD
git diff <base>..HEAD | grep -iE "api[_-]?key|secret|token|password" || true
```

A hit stops the push. Remove the secret, clean history for that file, re-check.

## 4. Post-Merge Verification

After a merge lands (option 1 of finish-branch, or the PR
merged on the forge):

- On a local merge: run the full test suite on the merged result once. Green
  → report done.
- On a forge merge: check CI status on the merge commit (`gh pr checks` or
  the checks page). Red CI on the merge → investigate before anything else
  uses the base branch.

One line either way: what was checked and what it returned.

## 5. Post-Merge Cleanup

A merge ends the branch, not only the review. This skill is the one that hears
about the merge, so it is the one that runs the cleanup.

Confirm the merge state first:

```bash
gh pr view <n> --json state,mergedAt   # or the forge's equivalent
```

Anything but `MERGED` stops here. Then:

Capture the output and the exit code before any pipe. Do not run the command through `tail` and then read `$?`; that reads the status of `tail`.

```bash
out=$(python3 <skill-directory>/scripts/cleanup_worktree.py --delete-branch --branch <branch> 2>&1); status=$?
printf '%s\n' "$out"
```

It copies the ignored agent state (`.ai/plans`, `.ai/sdd`, `.study`) into the main
checkout, refuses to remove a worktree that holds uncommitted work, and deletes the
branch only when it is provably merged.

Copy the `copied`, `identical`, `conflict`, and `blocked` lines into the reply. Do not say that all agent state lives in the main checkout unless those lines show the state was copied or counted as identical.

If the work came from a plan directory, check its scratch directory too. Run this command with the plan directory name, without a leading date.

```bash
plan_slug=<plan-dir-name>
sdd_root=$(ai-path sdd)
find "$sdd_root" -maxdepth 2 -type d \
  \( -path "$sdd_root/$plan_slug" -o -path "$sdd_root/_done/$plan_slug" -o -path "$sdd_root/_done/*-$plan_slug" \) -print
```

When the command prints no path, write `no sdd trail for <plan>` in the reply and name where the task records went. When it prints a path, write that path in the reply. A claim about agent state without this check is not a close report.

| Exit | Meaning | Do |
|------|---------|-----|
| 0 | cleaned | say what was copied and whether the branch went |
| 4 | uncommitted branch content | stop, show the paths, do not force |
| 5 | a refused file, including a `.ai` link to another directory | stop, a human picks a version |
| 2 | no worktree for that branch | nothing to clean; say so and stop |

A squash merge prints `kept (not merged into main)`: the branch is not an ancestor
of the base, so no safe delete exists. Report it, and delete the branch by hand now
that the merge is confirmed.

`scripts/cleanup_worktree.py` is a vendored copy of the finishing skill's script.
Keep the two identical: the repo gate fails when their bodies drift.

## Common Rationalizations

| Excuse | Reality |
|--------|---------|
| "The commits speak for themselves" | Reviewers and release readers do not read 14 commits. The description is the diff's contract with strangers. |
| "I remember what this feature is for" | You have session context; the PR reader does not. Write from the plan/spec/issue, the same rule as comment-context-audit. |
| "I'll add the changelog entry later" | Later never carries the behavior language this merge just taught you. Write it now or not at all. |
| "It merged, we're done" | A red merge commit poisons every branch that forks from it. Check once. |
| "Merged means released" | Merging changes a branch; releasing changes an environment. The `release` skill owns the second. |
| "The branch is merged, so deleting it is safe" | Only when the merge is proved. Use the script's `--delete-branch`, not `git branch -D`. |
