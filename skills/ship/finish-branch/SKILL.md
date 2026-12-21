---
name: finish-branch
description: Use this skill when a feature branch holds finished work and you must decide what happens to it next. The choices are merge it into main, push it and open a PR, keep the branch, or get rid of it. Then tidy up the branch or worktree. Triggers include "the feature is done", "merge it into main", "get rid of it", "it didn't pan out", and "clean up after yourself". Not for writing a commit message, a PR description, or release notes. Not for reviewing a diff.
compatibility: Requires work-queue and ai-path and artefact and skill-msg via uvx. Run with uvx --from chewcw-work-queue@latest work-queue && uvx --from chewcw-ai-path@latest ai-path && uvx --from chewcw-artefact@latest artefact && uvx --from chewcw-skill-msg@latest skill-msg
---

# Finish branch

Message blocks use `skill-msg render <type>` (`render <type> --help` gives values). Run it with `uvx --from chewcw-skill-msg@latest skill-msg render <type>`. If that run fails, stop and report.

## Defaults

Every question names one default on one option, marked `[default]`.
Silence takes it, and so does a run with no human present.
Say which default you took, and why, in one line.
A gate that decides whether work proceeds defaults to no.
A default never publishes, deletes, tags, merges, or rewrites shared history.

## Overview

**Core principle:** Verify tests → Detect environment → Present options → Execute choice → Clean up.

**Announce at start:** "I'm using the finish-branch skill to complete this work."

## Entry gate

- If the tree is clean, has no new commits, and the chat names no finished work, stop. Ask: "What should I finish? There is nothing new here." Do not merge or clean up on a guess. Default: stop. Name what is missing. End the run.

## Step 1: Verify Tests

Run the full suite with `uvx --from chewcw-artefact@latest artefact proof run -- <test command>` (`npm test` / `cargo test` / `pytest` / `go test ./...`). Its `Verified:` lines record the proof.

**If tests fail**, report the failures and stop — the menu comes after a green suite. Render the report with `uvx --from chewcw-skill-msg@latest skill-msg render finish-branch-tests-failing`, passing `failures` and `details`.

**If tests pass:** continue to Step 2. Run `uvx --from chewcw-artefact@latest artefact proof require` before the menu, any merge, any PR, or any done report. On failure, run the rerun command it prints and re-run Step 1.

## Step 2: Detect Environment

```bash
GIT_DIR=$(cd "$(git rev-parse --git-dir)" 2>/dev/null && pwd -P)
GIT_COMMON=$(cd "$(git rev-parse --git-common-dir)" 2>/dev/null && pwd -P)
# Capture now, inside the workspace. Step 5 changes directory.
# Cleanup (Step 6) needs this value.
WORKTREE_PATH=$(git rev-parse --show-toplevel)
```

This determines which menu to show and how cleanup works:

| State | Menu | Cleanup |
|-------|------|---------|
| `GIT_DIR == GIT_COMMON` (normal repo) | Standard 3 options | No worktree to clean up |
| `GIT_DIR != GIT_COMMON`, named branch | Standard 3 options | Provenance-based (see Step 6) |
| `GIT_DIR != GIT_COMMON`, detached HEAD | Reduced 2 options (no merge) | Externally managed — leave in place |

## Step 3: Determine Base Branch

The base branch is what this work forked from. The plan, the conversation,
or the branch upstream usually names it. If it is not known, ask:
"This branch split from <your best guess> - is that right?"
Verify before merging. Merging into the wrong base costs a lot to undo. Default: stop. Name what is missing. End the run.

## Step 4a: Offer a demo capture

Once per branch, after Step 1 is green and before the menu. Capture happens here, not later. The merge in Step 5 or cleanup in Step 6 can delete the worktree. A bundle from a different head commit is not evidence for this code.

Print the question with `uvx --from chewcw-skill-msg@latest skill-msg render finish-branch-q4a`.

- **No answer yet? Take Q4a option B and continue to Step 4 (`Q4`).** The capture never gates.
- **Q4a option A** runs `demo-evidence` before the menu. That skill asks which surface itself.
  Do not guess one here. Report a failed or partial capture in one line. The menu still appears.
- **Q4a options B and C** capture nothing now. Option C changes one line of the final report. Say that no evidence was captured. It can still be asked for before the PR opens.
- **Not offered** when the human already asked to discard the work. Never offer it twice in a run.
- **If `demo-evidence` is not installed**, name it once and go straight to the menu. Do not
  substitute a hand-rolled screenshot.

The bundle lands in the ignored `uvx --from chewcw-ai-path@latest ai-path evidence` directory in the main checkout. It outlives the worktree. This step writes no git. `ship` attaches a bundle that matches this branch and head commit.

## Step 4: Present Options

`STATE=$(ai-path scratch --name finish-branch-q4-<branch-name>.json)`

**Normal repo and named-branch worktree — present exactly these 3 options:**

`uvx --from chewcw-skill-msg@latest skill-msg chain start --map <skill-directory>/assets/chain-q4.json --state "$STATE" --value base_branch=<base> --value merge_strategy=<value>`

**Detached HEAD — present exactly these 2 options:**

`uvx --from chewcw-skill-msg@latest skill-msg chain start --map <skill-directory>/assets/chain-q4-detached.json --state "$STATE" --value base_branch=<base> --value merge_strategy=<value>`

Present the printed block as the chat message. On a reply, run:

`skill-msg chain answer --state "$STATE" --id Q4 --letter <letter>`
`skill-msg chain next --state "$STATE"`

`A` or `B` prints `merge_strategy: <value>`. Record it for the final summary. `C` deletes state, prints nothing. Detached `B` too.

Bad letter exits 1, state stays. Ask once more naming valid letters. A second bad reply or silence runs `skill-msg chain next` for the map default.

Failed chain command stops the run with a report naming the state path. No fallback prose exists. Every dev-tool call runs through `uvx --from <dist>@latest <cmd>`. A failed uvx run stops the run with a report. Missing map or unreadable state stops the run. Report the path. A stopped chain leaves state. Name it in the report.

Discard only when your human partner explicitly asks for it. See "If your human partner asks to discard the work" below.

Default: the keep option, C on a normal repo and B on a detached HEAD. Silence takes it.

## Step 4b: Merge strategy

The right strategy follows from this branch. Ask only when `Q4` gets a merge or push-and-PR choice, and only once per branch. Normally that is `Q4` option A or B. On a detached HEAD it is option A.

Before you ask, inspect the branch with `git log --oneline <base>..<branch>` and `git shortlog -sn <base>..<branch>`.
Decide if commits form one logical change. Count authors.

`Recommendation: <squash|rebase merge|merge commit> — <one-line reason from the branch shape>.`

| Signal | If yes |
|---|---|
| Is this branch one logical change, with steps that only matter as a whole? | **squash** |
| Are the commits individually meaningful, and would you want to bisect into them? | **rebase merge** |
| Might you revert this wholesale, or did several people commit to the branch? | **merge commit** |

If more than one is yes, the later row wins: branch shape beats commit shape.
The recommendation is advisory. The human answer wins.

Store the answer as `merge_strategy`: `squash`, `rebase merge`, or `merge commit`.
Say `Recommended <value> because <reason>. Selected: <value>.` Silence stores `recommended`. An explicit answer stores `selected by human`.

**Verify that the forge allows the strategy before the PR opens.** Many repositories disable rebase merge or squash merge.
Read them with `gh repo view --json` where offered.

**Say what follows the merge up front:**

| Strategy | Cleanup after the merge |
|---|---|
| Merge commit, rebase, fast-forward | the branch is an ancestor of base. `--delete-branch` deletes it |
| Squash | an identical patch on base proves the work landed. `--delete-branch` still deletes it |
| Squash with conflicts resolved differently on base, or the branch gained a commit after the squash | content differs. A human decides |


## Step 5: Execute Choice

### Keep As-Is (`Q4` option C, or `Q4` option B on a detached HEAD)

Render the report with `uvx --from chewcw-skill-msg@latest skill-msg render finish-branch-keep`, passing `name` and `path`. This choice ends the landing path here. Run no drift gate for this choice.

### Drift gate

Run the drift gate before any merge, push, or PR step.

1. Resolve the spec file from the plan index `spec:` field. Call that index file `<plan-index-file>`. With no plan, resolve the spec file that names this issue in the specs directory.
2. Refresh the target. Run `git fetch origin <base-branch>` when `origin` exists. The target ref is `origin/<base-branch>` after that run. Without that run, the target ref is `<base-branch>`.
3. Run `uvx --from chewcw-artefact@latest artefact spec drift <spec-file> --target <target-ref>`. When a plan index resolved the spec, add `--plan-index <plan-index-file>`. With no plan, omit `--plan-index`.
4. On exit 1, stop. The report is the last output. Do not merge. Do not push. Do not create a PR. Leave the branch and the worktree in place.
5. On exit 0, continue. A `CLASS: unverified` result proceeds. Name the class in the step report.

### `Q4` option A: Merge Locally

```bash
MAIN_ROOT=$(git -C "$(git rev-parse --git-common-dir)/.." rev-parse --show-toplevel)
cd "$MAIN_ROOT"
```

Apply `merge_strategy`. Run one row.

| `merge_strategy` | Action |
|---|---|
| `merge commit` | `git checkout <base-branch>`, `git pull`, then `git merge <feature-branch>` |
| `squash` | `git checkout <base-branch>`, `git pull`, then `git merge --squash <feature-branch>`, then `git commit -m "<message>"` |
| `rebase merge` | In the feature worktree, run `git rebase <base-branch>`. Run the test command. From the main root, `git checkout <base-branch>`, `git pull`, then `git merge --ff-only <feature-branch>` |

- Squash: use a clear message from the branch subjects. If none, stop and ask the human.
- Rebase conflict: stop. Do not clean up.

If tests fail on the merged result, stop. Leave the worktree and branch in place. Investigate. Nothing is pushed. The merge is local and recoverable.

Once the merged result is green, report `Merge strategy: <merge_strategy> (<selected by human|recommended>).`
Then run Step 6.

### Push and Create PR (`Q4` option B, or `Q4` option A on a detached HEAD)

```bash
git push -u origin <feature-branch>
# git push origin HEAD:refs/heads/<new-branch>
```

Then hand PR creation to the `ship` skill, sections 1 and 1b. It builds the body from repo evidence.

Pass `merge_strategy` and its source to `ship`. If the human skipped that question, pass the recommendation as `recommended`.
Report `Merge strategy: <merge_strategy> (<selected by human|recommended>).` in the final report line for this path.
It attaches images and video with `gh pr create --attach`. That flag uploads the file and rewrites the body ref to the permanent URL.

If `ship` is not installed, build the body by hand the same way. Use `--attach` for images and video only. Paste text file contents into the body. Never paste a local file path as evidence. Add the same Merge section ship section 1 defines.

Run `gh pr create --help` and `gh --version` before you trust a flag from memory. Report the URL to your human partner.

Keep the worktree — your human partner iterates on PR feedback there.

## Close the Queue Loop

If this branch belongs to a work-queue issue (a non-zero `issue:` in the plan index, or a claim this session), act now. The queue label must not outlive the branch:

- **Merged locally (`Q4` option A):** the item leaves the queue —
  `uvx --from chewcw-work-queue@latest work-queue close --issue <n> --reason done --branch <feature-branch> --base <base-branch>`.
- **PR created or branch kept (`Q4` option B or C, or `Q4` option A or B on a
  detached HEAD):** the item stays at
  `agent:build` until the PR merges. Leave the label. Say in one line that
  the item is parked on the PR. Once that PR merges, close it with
  `uvx --from chewcw-work-queue@latest work-queue close --issue <n> --reason done --pr <n>`.

`executing-plans` closes its own items. This section backs up work done outside that flow. Never write labels by hand. `work-queue` is the only writer. Its rules are printed by `uvx --from chewcw-work-queue@latest work-queue docs`.

Run it with uvx first. No local install is needed. Try `uvx --from chewcw-work-queue@latest work-queue --version`. Include that version in your report:

    uvx --from chewcw-work-queue@latest work-queue docs

Labels, gates, and drift rules are printed by `uvx --from chewcw-work-queue@latest work-queue docs`.

### If your human partner asks to discard the work

This path needs an explicit request to throw the work away. Verify first with `uvx --from chewcw-skill-msg@latest skill-msg render finish-branch-discard`, passing `name`, `commit_list`, and `path`.

Wait for that exact confirmation. When it arrives:

```bash
MAIN_ROOT=$(git -C "$(git rev-parse --git-common-dir)/.." rev-parse --show-toplevel)
cd "$MAIN_ROOT"
```

Clean up the worktree with Step 6, leaving the branch out of it. Then drop the branch with force. The work goes away on purpose, so no merge proof exists.

```bash
git branch -D <feature-branch>
```

## Step 6: Cleanup Workspace

**Runs for `Q4` option A, a verified discard, and a merged PR.**
Keep the worktree while a `Q4` option B PR (option A on a detached HEAD) is open. Keep it outright after `Q4` option C (option B on a detached HEAD).

Removal is one script. It copies ignored agent state to the main checkout. It refuses when the worktree holds uncommitted branch content. It deletes the worktree only under `.worktrees/` or `worktrees/`. Never run `git worktree remove` by hand here. It deletes `.ai/` and `.study/` without a word.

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

A conflict inside `.ai/` never stops the run. The main copy stays untouched. The branch version goes to `.ai/_incoming/<branch>/`. The report names it. Say where it is in one line.

`--delete-branch` accepts three proofs that the branch work is on base. Ancestry proves a merge commit, a rebase, or a fast-forward. An equal patch on base proves a squash merge. An equal tree proves a rebase that rewrites every commit. It prints `deleted (squashed as <sha> on <base>)` for a patch proof and `deleted (same tree as <base>)` for a tree proof.

A squash on the forge lands on `origin/<base>`. The local base can lag a merge behind. The search falls back to `origin/<base>` where that ref exists. It then prints `deleted (squashed as <sha> on origin/<base>)`. When nothing matches and the local base lags behind, it prints `kept (local <base> is behind origin/<base>; pull and re-run)`. Pull and run it again. A stale remote-tracking ref gives the old answer.

A branch with a commit after the squash does not match. A squash resolved differently on base does not match either. Both print `kept (content not on <base>)`. The branch holds work base does not. Report the line as printed. Decide with your human partner. Do not reach for `git branch -D` here.

**A PR that merges later:** its opening session is usually gone. Post-merge cleanup is `ship` section 4 when that skill runs, or this Step 6 if this session resumes.

| File | Role |
|------|------|
| `scripts/cleanup_worktree.py` | salvage ignored state, guard branch content, delete the worktree, optionally delete the merged branch |
| `scripts/test_cleanup_worktree.py` | its behaviour tests against throwaway repositories. Run it after any change to the script |

## Retrospective hook

Once per branch, after the merge or PR choice. Run the retrospective skill. It stores one file with `uvx --from chewcw-ai-path@latest ai-path put retros`. Link parked findings and the fix-round count. Skip it for trivial one-file changes.

## Report

After cleanup and the retrospective hook, render the run report with `uvx --from chewcw-skill-msg@latest skill-msg render finish-branch-summary`. Pass `(empty)` for a required field that does not apply. Omit `retrospective_path` and `retrospective_proposal` when there is no retrospective.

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
| "`git worktree remove` is one command, the script is another" | The command deletes ignored state silently. Plans, ledgers, and study notes go with it. The script copies them first. It refuses on uncommitted work. |
| "This other worktree looks stale — I'll clean it too" | Clean up only worktrees under `.worktrees/` or `worktrees/`. Everything else belongs to the host. |
| "The merged-result failure is probably flaky" | A failing merged result stops everything. Branch and worktree stay put while you investigate. |
| "The base branch is obviously main" | Verify the fork point or ask. Merging into the wrong base is expensive to undo. |
| "A demo would help here, I'll just capture it" | Ask at Step 4a, in the `Q4a` block, once. An unasked capture spends a recording on a branch that may be discarded. |
| "They didn't answer the capture question, so they want one" | Silence takes the `Q4a` default, option B. No capture happens. |
| "The PR is open now, I'll record the demo from the merged tree" | Too late: the bundle must carry this branch and this head commit, or `ship` will not attach it. |
| "The push was rejected — force-push will fix it" | A rejected push means the remote moved. Investigate. Force-push only on your human partner's explicit request. |
| "I remember `gh` has no attach flag, so I will paste the path into the body" | Run `gh pr create --help` here. `--attach` uploads the file and rewrites the body ref. A local path in the body is never evidence. |

## Next skill

- Before the options menu, if the demo option is chosen: `demo-evidence` - pass the current branch and head commit.
- If the human chooses a pull request: `ship` - hand it PR creation, sections 1 and 1b, with the branch name.
- After a merge, when `ship` runs: `ship` section 4 owns the post-merge cleanup. If `ship` does not run, step 6 of this skill does it.
