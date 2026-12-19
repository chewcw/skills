---
name: finish-branch
description: Use this skill when a feature branch holds finished work and you must decide what happens to it next. The choices are merge it into main, push it and open a PR, keep the branch, or get rid of it. Then tidy up the branch or worktree. Triggers include "the feature is done", "merge it into main", "get rid of it", "it didn't pan out", and "clean up after yourself". Not for writing a commit message, a PR description, or release notes. Not for reviewing a diff.
compatibility: Requires work-queue and ai-path and artefact and skill-msg on PATH or via uvx. Run with uvx --from chewcw-work-queue@latest work-queue && uvx --from chewcw-ai-path@latest ai-path && uvx --from chewcw-artefact@latest artefact && uvx --from chewcw-skill-msg@latest skill-msg
---

# Finish branch

## Defaults

Every question here names one default, marked `[default]` on one option.
Silence takes it. So does a run with no human present.
Say which default you took, and why, in one line.
A gate that decides whether work proceeds defaults to no.
A default never publishes, deletes, tags, merges, or rewrites shared history.

## Overview

**Core principle:** Verify tests → Detect environment → Present options → Execute choice → Clean up.

**Announce at start:** "I'm using the finish-branch skill to complete this work."

## Entry gate

- If the tree is clean with no new commits and the chat names no finished work, stop and ask: "What should I finish? There is nothing new here." Do not merge or clean up on a guess. Default: stop. Name what is missing and end the run.

## Step 1: Verify Tests

Run the full suite with `artefact proof run -- <test command>` (`npm test` / `cargo test` / `pytest` / `go test ./...`). Its `Verified:` lines record the proof.

**If tests fail**, report the failures and stop — the menu comes after a green suite:

```
Tests failing (<N> failures). Must fix before completing:

[Show failures]
```

**If tests pass:** continue to Step 2. Run `artefact proof require` before the menu, any merge, any PR, or any done report. On failure, run the rerun command it prints and re-run Step 1.

## Step 2: Detect Environment

```bash
GIT_DIR=$(cd "$(git rev-parse --git-dir)" 2>/dev/null && pwd -P)
GIT_COMMON=$(cd "$(git rev-parse --git-common-dir)" 2>/dev/null && pwd -P)
# Capture now, while still inside the workspace — Step 5 changes directory
# before cleanup (Step 6) needs this value
WORKTREE_PATH=$(git rev-parse --show-toplevel)
```

This determines which menu to show and how cleanup works:

| State | Menu | Cleanup |
|-------|------|---------|
| `GIT_DIR == GIT_COMMON` (normal repo) | Standard 3 options | No worktree to clean up |
| `GIT_DIR != GIT_COMMON`, named branch | Standard 3 options | Provenance-based (see Step 6) |
| `GIT_DIR != GIT_COMMON`, detached HEAD | Reduced 2 options (no merge) | Externally managed — leave in place |

## Step 3: Determine Base Branch

The base branch is whatever this work forked from — usually named in the
plan, the conversation, or the branch's upstream. If it is not already
known, ask: "This branch split from <your best guess> - is that right?"
Verify before merging. Merging into the wrong base is expensive to undo. Default: stop. Name what is missing and end the run.

## Step 4a: Offer a demo capture

Once per branch, after Step 1 is green and before the menu. Capture happens here and not later:
the merge in Step 5 or the cleanup in Step 6 can delete the worktree, and a bundle recorded
against a different head commit is not evidence for this code.

Print the question block with:

```bash
skill-msg question --id Q4a \
  --title "Capture a demo of this branch for the PR?" \
  --lead "Tests are green. Before the integration menu:" \
  --option "Yes — run demo-evidence now (it will ask which surface)" \
  --option "No — skip, no evidence in the PR" \
  --option "Decide later — I will not capture; you can ask any time before the PR opens" \
  --default B
```

- **No answer yet? Take Q4a option B and continue to Step 4 (`Q4`).** The capture is never a gate.
  Do not block the integration decision on this question.
- **Q4a option A** runs the `demo-evidence` skill before the menu. That skill asks which surface
  itself, so do not guess one here. A failed or partial capture is reported in one line, and the
  menu still appears.
- **Q4a options B and C** capture nothing now. Q4a option C changes one line of the final report: say that
  no evidence was captured and that it can still be asked for before the PR opens.
- **Not offered** when the human has already asked to discard the work, and not offered twice in
  a run.
- **If `demo-evidence` is not installed**, name it once and go straight to the menu. Do not
  substitute a hand-rolled screenshot.

The bundle lands in the ignored `ai-path evidence` directory, which sits in the main checkout, so it
outlives the worktree. This step writes no git. `ship` attaches the bundle when it matches this
branch and head commit.

## Step 4: Present Options

**Normal repo and named-branch worktree — present exactly these 3 options:**

Print the menu with:

```bash
skill-msg question --id Q4 \
  --title "Integration choice" \
  --lead "Implementation complete. What would you like to do?" \
  --option "Merge back to <base-branch> locally" \
  --option "Push and create a Pull Request" \
  --option "Keep the branch as-is (I'll handle it later)" \
  --default C
```

**Detached HEAD — present exactly these 2 options:**

Print the menu with:

```bash
skill-msg question --id Q4 \
  --title "Integration choice" \
  --lead "Implementation complete. You're on a detached HEAD (externally managed workspace)." \
  --option "Push as new branch and create a Pull Request" \
  --option "Keep as-is (I'll handle it later)" \
  --default B
```

Present the menu exactly as written — concise, with every option coming
Discarding the work happens only in response to your
human partner explicitly asking for it (see "If your human partner asks to
discard the work" below). A reply that names only a letter or a bare number
answers neither question. Name the pending ids (`Q4a`, `Q4`) and ask again.
Wait for their answer. The integration decision is theirs.

Default: the keep option, C on a normal repo and B on a detached HEAD. Silence takes it.

## Step 4b: Merge strategy, asked at the merge, not stored

There is no repo-wide default and there should not be. The right strategy
follows from the shape of this one branch. Ask about the strategy only when
`Q4` gets the merge choice or the push-and-PR choice, and only once per branch.
In a normal repo that is `Q4` option A or B. On a detached HEAD it is `Q4` option A.

Before you ask, inspect the branch. Read the commit count on `<base>..<branch>`
and the commit subjects. Decide whether the commits form one logical change,
and whether each commit is individually meaningful. Count the authors.
Use `git log --oneline <base>..<branch>` and `git shortlog -sn <base>..<branch>`.

State one recommendation and its reason before you ask the human to choose:
`Recommendation: <squash|rebase merge|merge commit> — <one-line reason from the branch shape>.`

| Signal | If yes |
|---|---|
| Is this branch one logical change, with steps that only matter as a whole? | **squash** |
| Are the commits individually meaningful, and would you want to bisect into them? | **rebase merge** |
| Might you revert this wholesale, or did several people commit to the branch? | **merge commit** |

If more than one is yes, the later row wins: branch shape beats commit shape.
The recommendation is advisory. The human can choose another strategy, and that
answer wins. Silence takes the recommendation.

**Verify that the forge allows it before the PR is opened.** Many repositories disable
rebase merge or squash merge. Discovering that after the PR exists wastes a
round trip. Read the repo settings (`gh repo view --json` fields where the forge
offers them) or just say the strategy you will choose and let the human verify.

**What follows the merge depends on the choice, so say it up front:**

| Strategy | Cleanup after the merge |
|---|---|
| Merge commit, rebase, fast-forward | the branch is an ancestor of base, so `--delete-branch` deletes it |
| Squash | the branch is not an ancestor, but an identical patch on base proves the work landed, so `--delete-branch` still deletes it |
| Squash with conflicts resolved differently on base, or the branch gained a commit after the squash | content differs, the branch is kept, and a human decides |

That is not a caveat bolted on afterwards: it is the contract the cleanup script
implements. State it while the human is choosing, not in the report afterwards.

## Step 5: Execute Choice

### `Q4` option A: Merge Locally

```bash
# Get main repo root for CWD safety
MAIN_ROOT=$(git -C "$(git rev-parse --git-common-dir)/.." rev-parse --show-toplevel)
cd "$MAIN_ROOT"

# Merge first — verify success before removing anything
git checkout <base-branch>
git pull
git merge <feature-branch>

# Verify tests on merged result
<test command>
```

If tests fail on the merged result: stop, leave the worktree and branch in
place, and investigate — nothing has been pushed, so the merge is local
and recoverable.

Once the merged result is green: run Step 6. Its `--delete-branch` deletes the
feature branch after the worktree is gone, which is the order git requires.

### Push and Create PR (`Q4` option B, or `Q4` option A on a detached HEAD)

```bash
git push -u origin <feature-branch>
# From a detached HEAD, name the new branch on the remote:
# git push origin HEAD:refs/heads/<new-branch>
```

Then hand PR creation to the `ship` skill, sections 1 and 1b. It builds the body from repo evidence.
It attaches images and video with `gh pr create --attach`. That flag uploads the file and rewrites the body ref to the permanent URL.

If `ship` is not installed, build the body the same way by hand. Still use `--attach` for images and video only.
Put text file contents in the body in a fenced text block. Never paste a local file path into the body as evidence.

If you think a flag is missing, run `gh pr create --help` and `gh --version` first and trust that output over memory. Report the URL to your human partner.

Keep the worktree — your human partner iterates on PR feedback there.

### Keep As-Is (`Q4` option C, or `Q4` option B on a detached HEAD)

Report: "Keeping branch <name>. Worktree preserved at <path>."

## Close the Queue Loop

If this branch's work belongs to a work-queue issue (a non-zero `issue:` in
the plan index, or a claim made this session), the label must not outlive
the branch:

- **Merged locally (`Q4` option A):** the item leaves the queue —
  `work-queue close --issue <n> --reason done --branch <feature-branch> --base <base-branch>`.
- **PR created or branch kept (`Q4` option B or C, or `Q4` option A or B on a
  detached HEAD):** the item stays at
  `agent:build` until the PR merges. Leave the label. Say in one line that
  the item is parked on the PR. Once that PR merges, close it with
  `work-queue close --issue <n> --reason done --pr <n>`.

`executing-plans` closes its own items. This section is the backstop for
work done outside that flow. Never write labels by hand — `work-queue` is the
only writer, and `work-queue docs` prints the rules it enforces.

Run it with uvx first — no local install needed. Verify with
`uvx --from chewcw-work-queue@latest work-queue --version`, and print that version in
your report:

    uvx --from chewcw-work-queue@latest work-queue docs

Commands in this skill show the bare name. Run each with the uvx prefix unless
the tool is already on PATH. Install locally (`uv tool install
chewcw-work-queue@latest`) only when uvx is missing or the tool will run many times in
one job. The labels, gates and drift rules are printed by `work-queue docs`.

### If your human partner asks to discard the work

This path exists only as a response to an explicit request to throw the
work away. Verify first:

```
This will permanently delete:
- Branch <name>
- All commits: <commit-list>
- Worktree at <path>

Type 'discard' to confirm.
```

Wait for that exact confirmation. When it arrives:

```bash
MAIN_ROOT=$(git -C "$(git rev-parse --git-common-dir)/.." rev-parse --show-toplevel)
cd "$MAIN_ROOT"
```

Then clean up the worktree with Step 6, leaving the branch out of it, and
drop the branch with force: the work is being thrown away on purpose, so no merge
proof exists to verify.

```bash
git branch -D <feature-branch>
```

## Step 6: Cleanup Workspace

**Runs for `Q4` option A, a verified discard, and a PR that has merged.**
Keep the worktree while a PR from `Q4` option B (`Q4` option A on a detached
HEAD) is open. Keep the worktree outright after `Q4` option C (`Q4` option B
on a detached HEAD).

Removal is one script. It copies the ignored agent state out of the worktree into
the main checkout, refuses when the worktree holds uncommitted branch content, and
deletes the worktree only when it sits under `.worktrees/` or `worktrees/`. Never
run `git worktree remove` by hand here: it deletes `.ai/` and `.study/` without a
word.

**If `GIT_DIR == GIT_COMMON`:** Normal repo, no worktree to clean up. Skip to the
retrospective hook.

**If `WORKTREE_PATH` is under `.worktrees/` or `worktrees/`:** we own the removal.

```bash
python3 <skill-directory>/scripts/cleanup_worktree.py --delete-branch "$WORKTREE_PATH"
```

**Otherwise:** the host environment owns this workspace. Salvage, then let the host
delete it:

```bash
python3 <skill-directory>/scripts/cleanup_worktree.py --keep-worktree "$WORKTREE_PATH"
```

Exit 0 means the salvage already ran. If the platform has a workspace-exit tool,
use it.

Read the exit code before going on:

| Exit | Meaning | Do |
|------|---------|-----|
| 0 | swept, then deleted or left to the host | report how many files moved |
| 4 | uncommitted branch content | stop. The worktree stays. Show the blocked paths |
| 5 | a conflict outside `.ai/` | stop. The worktree stays. A human picks a version |

A conflict inside `.ai/` never stops the run. The main copy is left untouched and
the branch's version is filed under `.ai/_incoming/<branch>/`, which the report
names. Say where it is in one line.

`--delete-branch` accepts three proofs that the branch's work is on base. The branch
is an ancestor of it (a merge commit, a rebase or fast-forward). A commit on base
carries exactly the same patch (a squash merge, which ancestry cannot see). Or the
branch tree equals the base tree (a rebase merge that rewrites every commit). It
prints `deleted (squashed as <sha> on <base>)` for the patch proof. It prints
`deleted (same tree as <base>)` for the tree proof.

A squash made on the forge lands on `origin/<base>` first, so the local base can be a
merge behind. The search falls back to `origin/<base>` when that ref exists, and then
prints `deleted (squashed as <sha> on origin/<base>)`. When nothing matches and the local
base is behind, it prints `kept (local <base> is behind origin/<base>; pull and re-run)`.
Pull and run it again. The script calls no network, so a stale remote-tracking ref gives
the old answer instead of removing the wrong branch.

A branch that gained a commit after the squash, or a squash whose conflicts were
resolved differently, does not match and prints `kept (content not on <base>)`.
That is expected: the branch holds work base does not. Report the line as printed
and decide with your human partner. Do not reach for `git branch -D` here.

**A PR that merges later:** the session that opened it is usually gone by then.
The post-merge cleanup is `ship` section 4 when that skill runs, or this Step 6 if
this session is resumed. Either way the command is the same one.

| File | Role |
|------|------|
| `scripts/cleanup_worktree.py` | salvage ignored state, guard branch content, delete the worktree, optionally delete the merged branch |
| `scripts/test_cleanup_worktree.py` | its behaviour tests against throwaway repositories. Run it after any change to the script |

## Retrospective hook

Once per branch, after the merge or PR choice is done. Run the retrospective skill. It stores one file with `ai-path put retros`. Link parked findings and the fix-round count. Skip it for trivial one-file changes.

## Quick Reference

| Choice | Merge | Push | Keep Worktree | Cleanup Branch |
|--------|-------|------|---------------|----------------|
| Q4a. Demo capture | - | - | yes | - |
| Q4 option A. Merge locally | yes (strategy per Step 4b) | - | - | yes |
| Q4 option B. Create PR | on the forge | yes | yes | - |
| Q4 option B merges later | on the forge | - | - | yes (squash included) |
| Q4 option C. Keep as-is | - | - | yes | - |
| Discard (explicit request only) | - | - | - | yes (force) |

On a detached HEAD, the push choice is `Q4` option A and the keep choice is `Q4` option B.

## Common Rationalizations

| Excuse | Reality |
|--------|---------|
| "Tests passed earlier this session" | Run the suite on the tree you are about to integrate. A green run only proves the tree it ran on. |
| "'Yeah, get rid of it' counts as confirmation" | Only the typed word `discard` authorizes deletion. |
| "The PR is up, so the worktree is clutter now" | PR feedback gets fixed in that worktree. It stays until the work lands. |
| "`git worktree remove` is one command, the script is another" | The command deletes ignored state silently: plans, ledgers, study notes. The script copies them first and refuses on uncommitted work. |
| "This other worktree looks stale — I'll clean it too" | Clean up only worktrees under `.worktrees/` or `worktrees/`. Everything else belongs to the host. |
| "The merged-result failure is probably flaky" | A failing merged result stops everything. Branch and worktree stay put while you investigate. |
| "The base branch is obviously main" | Verify the fork point or ask. Merging into the wrong base is expensive to undo. |
| "A demo would help here, I'll just capture it" | Ask at Step 4a, in the `Q4a` block, once. An unasked capture spends a recording on a branch that may be about to be discarded. |
| "They didn't answer the capture question, so they want one" | Silence takes the `Q4a` default, option B. No capture happens. |
| "The PR is open now, I'll record the demo from the merged tree" | Too late: the bundle must carry this branch and this head commit, or `ship` will not attach it. |
| "The push was rejected — force-push will fix it" | A rejected push means the remote moved. Investigate. Force-push only on your human partner's explicit request. |
| "I remember `gh` has no attach flag, so I will paste the path into the body" | Run `gh pr create --help` on this machine. `--attach` uploads the file and rewrites the body ref. A local path in the body is never evidence. |

## Next skill

- Before the options menu, if the demo option is chosen: `demo-evidence` - pass the current branch and head commit.
- If the human chooses a pull request: `ship` - hand it PR creation, sections 1 and 1b, with the branch name.
- After a merge, when `ship` runs: `ship` section 4 owns the post-merge cleanup. If `ship` does not run, step 6 of this skill does it.
