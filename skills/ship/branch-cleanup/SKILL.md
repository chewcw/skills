---
name: branch-cleanup
description: Reclaim a finished worktree and delete a merged branch after the work lands. Use it after a merge lands or a verified discard lands here. It shows the merged result passes, closes the queue item, salvages ignored agent state, and reclaims the worktree only under .worktrees/ or worktrees/. It deletes a branch only with merged proof from the script. Triggers include "clean up after the merge", "reclaim the worktree", and "delete the merged branch". Triggers include "verify the merge landed" and "close the queue item after the merge". Not for merge strategy, PR writing, review, or the discard ask.
compatibility: Requires ai-path and work-queue via uvx. Run with uvx --from chewcw-ai-path@latest ai-path && uvx --from chewcw-work-queue@latest work-queue
---

# Branch cleanup

## Defaults

Every question names one default, marked `[default]`.
Silence takes it, and so does a run with no human.
Say which default you took, and why, in one line.
A gate that decides whether work proceeds defaults to no.
A default never publishes, deletes, tags, merges, or rewrites shared history.

## Overview

**Core principle:** Salvage ignored agent state, guard branch content, then reclaim the worktree and delete the merged branch when proof holds.

**Announce at start:** "I'm using the branch-cleanup skill to clean up this worktree."

## Entry gate

- If the chat, `ship`, or `finish-branch` names none of a merged PR number, a merged branch name, a local merge, or a verified discard, stop. Ask: "Which merged PR number, merged branch name, local merge, or verified discard should I clean up?" Default: stop. Name what is missing. End the run.

## When to run

Run for a merged PR, a local merge, or a verified discard from `finish-branch`.
Keep the worktree while a `Q4` option B PR is open. Keep it after `Q4` option C.
The discard ask stays in `finish-branch`. Do not ask for discard confirmation here.
A PR that merges later starts fresh here from its PR number or branch name.

## Post-merge verification

- For a PR number, resolve it to the head branch. Run `gh pr view <n> --json headRefName,state,mergedAt`. Take `headRefName` as the branch for the `--branch` cleanup form. Stop and name the missing fact if `headRefName` is missing. Stop when the PR is not merged.
- Run `uvx --from chewcw-work-queue@latest work-queue wait --pr <n> --timeout 600 --interval 60`. Green exits 0. On red, name the failing test. Investigate and stop. On timeout, name the recheck. Report and stop.
- Read the spec against the merged tree. Resolve the spec from the plan index or from the specs directory by issue. Read each user story against the merged tree. A failed step means the landing is not done.
- On a failed step print this exact line and stop. `Revert. Triage cause. Do not clean up the branch.` Run no cleanup. Close nothing. Run `retrospective`. The cause names the missed gate. If `retrospective` is not installed, record the cause in the report and stop.
- For a branch name or local merge skip the wait command. Read the merged tree against the spec by the same rule. The cleanup script merged proof still gates branch deletion.

## Cleanup script

Run the script in this skill folder for a worktree under `.worktrees/` or `worktrees/`:

```bash
python3 <skill-directory>/scripts/cleanup_worktree.py --delete-branch "$WORKTREE_PATH"
```

The `--branch` form finds the worktree in a fresh session:

```bash
python3 <skill-directory>/scripts/cleanup_worktree.py --delete-branch --branch <feature-branch>
```

Use `--keep-worktree` when the host environment owns the workspace:

```bash
python3 <skill-directory>/scripts/cleanup_worktree.py --keep-worktree "$WORKTREE_PATH"
```

Add `--dry-run` to report the result with no change. Omit `--delete-branch` to keep the branch.

The script copies ignored agent state to the main checkout. The sweep covers the ai dirs and `.study/`.
It refuses when the worktree holds uncommitted branch content. It refuses removal with exit 8 while a spec, plan, or evidence file clears none of the three routes.
It deletes the worktree only under `.worktrees/` or `worktrees/`.
Never run `git worktree remove`. The command deletes ignored state silently.
The host owns any other workspace. Salvage it, let the host delete it.
Never delete a worktree outside `.worktrees/` or `worktrees/`.

## Exit codes

Read the exit code first.

| Exit | Meaning | Do |
|------|---------|-----|
| 0 | swept, deleted, or left to the host | report how many files moved |
| 4 | uncommitted branch content | stop. The worktree stays. Show the blocked paths |
| 5 | a conflict outside the ai dirs | stop. The worktree stays. A human picks a version |
| 8 | uncleared artefacts in the worktree | stop. The worktree and branch stay. Publish, waive, or copy each listed path. Re-run. |

Exit 0 with `--keep-worktree` means the salvage ran. If the platform has a workspace-exit tool, use it.

A conflict inside the ai dirs never stops the run. The main copy stays untouched. The branch version goes to the cleanup script's incoming dir under the resolved ai root. The report names it. Say where it is in one line.

`--delete-branch` accepts three proofs that the branch work is on base. Ancestry proves a merge commit, a rebase, or a fast-forward. An equal patch on base proves a squash merge. An equal tree proves a rebase that rewrites every commit. It prints `deleted (squashed as <sha> on <base>)` for a patch proof and `deleted (same tree as <base>)` for a tree proof.

A squash on the forge lands on `origin/<base>`. The local base can lag a merge behind. The search falls back to `origin/<base>` where that ref exists. It prints `deleted (squashed as <sha> on origin/<base>)`. When nothing matches and the local base lags behind, it prints `kept (local <base> is behind origin/<base>; pull and re-run)`. Pull and run it. A stale remote-tracking ref gives the old answer.

A branch with a commit after the squash does not match. A squash resolved differently on base does not match. Both print `kept (content not on <base>)`. The branch holds work base does not. Report the line as printed. Decide with your human partner. Do not reach for `git branch -D`.

Report the `copied`, `identical`, `conflict`, `blocked`, `uncleared`, `removed`, and `branch` lines. Do not claim agent state lives in main checkout unless those lines show it copied or identical.

## Queue close-out

- Close only after verification passes. Close only after the cleanup script exits 0.
- For a merged PR run `uvx --from chewcw-work-queue@latest work-queue close --issue <n> --reason done --pr <n>`.
- For a local merge run `uvx --from chewcw-work-queue@latest work-queue close --issue <n> --reason done --branch <feature-branch> --base <base-branch>`. Take the base from the PR base, the plan, or the chat. If none gives the base, stop and name the missing base.
- For a verified discard close nothing. Run the reclaim with no `--delete-branch` form. `finish-branch` keeps the force drop after its own confirmation.

## Script tests

Run the behaviour tests after any change to the script:

```bash
python3 <skill-directory>/scripts/test_cleanup_worktree.py
```

| File | Role |
|------|------|
| `scripts/cleanup_worktree.py` | salvage ignored state, guard branch content, delete the worktree, optionally delete the merged branch |
| `scripts/test_cleanup_worktree.py` | its behaviour tests against throwaway repositories |

## Common Rationalizations

| Excuse | Reality |
|--------|---------|
| "The merge landed, so deleting the branch is safe" | Use the script's `--delete-branch` only after merged proof. Never use `git branch -D`. |
| "`git worktree remove` is one command, the script is another" | The command deletes ignored state silently. Plans, ledgers, and study notes go with it. The script copies them. It refuses on uncommitted work. |
| "This other worktree looks stale — I'll clean it too" | Clean up only worktrees under `.worktrees/` or `worktrees/`. Everything else belongs to the host. |
| "The PR is up, so the worktree is clutter now" | PR feedback gets fixed in that worktree. It stays until the work lands. |
| "A squash merged it, so `git branch -D` is fine" | Use the script's merged proof. It keeps a branch that gained a commit after the squash. |
