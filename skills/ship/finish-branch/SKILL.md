---
name: finish-branch
description: Use this skill when a feature branch holds finished work and you must decide what happens to it next. The choices are merge it into main, push it and open a PR, keep the branch, or get rid of it. Triggers include "the feature is done", "merge it into main", "get rid of it", and "it didn't pan out". Not for writing a commit message, a PR description, or release notes. Not for reviewing a diff. Not for cleanup after a merge.
compatibility: Requires work-queue and ai-path and artefact and skill-msg via uvx. Run with uvx --from chewcw-work-queue@latest work-queue && uvx --from chewcw-ai-path@latest ai-path && uvx --from chewcw-artefact@latest artefact && uvx --from chewcw-skill-msg@latest skill-msg
---

# Finish branch

Message blocks use `skill-msg render <type>` (`render <type> --help` gives values). Run it with `uvx --from chewcw-skill-msg@latest skill-msg render <type>`. If that run fails, stop and report. A human-facing rendered block is chat text to print in the reply.

## Defaults

Every question names one default on one option, marked `[default]`.
Silence takes it, and so does a run with no human.
Say which default you took, and why, in one line.
A gate that decides whether work proceeds defaults to no.
A default never publishes, deletes, tags, merges, or rewrites shared history.

## Overview

**Core principle:** Verify tests → Detect environment → Present options → Execute choice.

**Announce at start:** "I'm using the finish-branch skill to complete this work."

## Entry gate

- If the tree is clean, has no commits, and the chat names no finished work, stop. Ask: "What should I finish? There is nothing new here." Do not merge or clean up on a guess. Default: stop. Name what is missing. End the run.

## Step 1: Verify Tests

Run the suite with `uvx --from chewcw-artefact@latest artefact proof run -- <test command>` (`npm test` / `cargo test` / `pytest` / `go test ./...`). Its `Verified:` lines record the proof.

**If tests fail**, report the failures and stop — the menu comes after a green suite. Render the report in the reply with `uvx --from chewcw-skill-msg@latest skill-msg render finish-branch-tests-failing`, passing `failures` and `details`.

**If tests pass:** continue to Step 2. Run `uvx --from chewcw-artefact@latest artefact proof require` before the menu, merge, PR, or done report. On failure, run the rerun command it prints and re-run Step 1.

## Step 2: Detect Environment

```bash
GIT_DIR=$(cd "$(git rev-parse --git-dir)" 2>/dev/null && pwd -P)
GIT_COMMON=$(cd "$(git rev-parse --git-common-dir)" 2>/dev/null && pwd -P)
# Capture inside the workspace. Step 5 changes directory.
WORKTREE_PATH=$(git rev-parse --show-toplevel)
```

Determines the menu:

| State | Menu |
|-------|------|
| `GIT_DIR == GIT_COMMON` (normal repo) | Standard 3 options |
| `GIT_DIR != GIT_COMMON`, named branch | Standard 3 options |
| `GIT_DIR != GIT_COMMON`, detached HEAD | Reduced 2 options (no merge) |

## Step 3: Determine Base Branch

Derive the base branch from repo facts. Sources in order: plan (plan frontmatter or plan text), chat, branch upstream.
Read upstream with `git rev-parse --abbrev-ref --symbolic-full-name @{upstream}`.
Run a fork-point test on every candidate with `git merge-base --is-ancestor <candidate> <branch>`.
Passing candidates survive.
Zero or several surviving candidates stop the run with a report naming the candidates and survivors.
Take one surviving candidate. State: `Took base <base> because <source and fork check>. Reply <other base> to change it.`
With no human, that line stays in the final summary.
Verify before merging.

## Step 4a: Take no demo capture

Take no demo capture. The capture never gates. Continue to Step 4b, Step 4 (`Q4`).

Say: `Took no demo capture because the capture never gates. Reply Q4a A to capture before the PR opens.`

- Say that line. Never offer capture twice.
- Say nothing here when the human asked to discard the work.
- On a `Q4a A` reply, run `demo-evidence` before the PR opens.
- **If `demo-evidence` is not installed**, name it and go to the menu. Do not
  substitute a screenshot.

The bundle lands in the ignored `uvx --from chewcw-ai-path@latest ai-path evidence` directory in the main checkout. It outlives the worktree. This step writes no git. `ship` attaches a bundle that matches this branch and head commit.
## Step 4b: Merge strategy

The table decides before Step 4 passes `merge_strategy` to chain start.
No strategy ask is rendered.
Inspect branch with `git log --oneline <base>..<branch>` and `git shortlog -sn <base>..<branch>`.
Count authors.

| Signal | If yes |
|---|---|
| Is this branch one logical change, with steps that only matter as a whole? | **squash** |
| Are the commits individually meaningful, and would you want to bisect into them? | **rebase merge** |
| Might you revert this wholesale, or did several people commit to the branch? | **merge commit** |

Run the signals in table order. On conflict, the later row wins: branch shape beats commit shape.

Store the value as `merge_strategy`: `squash`, `rebase merge`, or `merge commit`.
State: `Took merge_strategy <value> because <reason>. Reply <other strategy> to change it.`
With no human, that line stays in the final summary.

**Verify the forge allows the strategy before the PR opens.** Many repositories disable rebase merge or squash merge.
Read them with `gh repo view --json` where offered.
If the forge does not allow it, stop and report that strategy refusal.

**Say what follows the merge:**

| Strategy | What the merge proves |
|---|---|
| Merge commit, rebase, fast-forward | the branch is an ancestor of base |
| Squash | an identical patch on base proves the work landed |
| Squash with conflicts resolved differently on base, or the branch gained a commit after the squash | content differs. A human decides |

## Step 4: Present Options

`STATE=$(ai-path scratch --name finish-branch-q4-<branch-name>.json)`

**Normal repo and named-branch worktree — present these 3 options:**

`skill-msg chain start --map <skill-directory>/assets/chain-q4.json --state "$STATE" --value base_branch=<base> --value merge_strategy=<value>`

**Detached HEAD — present these 2 options:**

`skill-msg chain start --map <skill-directory>/assets/chain-q4-detached.json --state "$STATE" --value base_branch=<base> --value merge_strategy=<value>`

Present the printed block as the message. On a reply, run:

`skill-msg chain answer --state "$STATE" --id Q4 --letter <letter>`
`skill-msg chain next --state "$STATE"`

`A` or `B` prints `merge_strategy: <value>`. Record it for the final summary. `C` deletes state, prints nothing. Detached `B`.

Bad letter exits 1, state stays. Ask, naming valid letters. A second bad reply or silence runs `skill-msg chain next` for the map default.

Silence takes the keep strategy.

Failed chain command stops the run with a report naming the state path. No fallback prose exists. Every dev-tool call runs through `uvx --from <dist>@latest <cmd>`. A failed uvx run stops the run with a report. Missing map or unreadable state stops the run. Report the path. A stopped chain leaves state. Name it in the report.

Discard only when your human partner asks for it. See "If your human partner asks to discard the work" below.

Default: the keep option, C on a normal repo and B on a detached HEAD. Silence takes it.

## Step 5: Execute Choice

### Keep As-Is (`Q4` option C, or `Q4` option B on a detached HEAD)

Render the report in the reply with `uvx --from chewcw-skill-msg@latest skill-msg render finish-branch-keep`, passing `name` and `path`. This choice ends the landing path and runs no drift gate.

### Drift gate

Run the drift gate before merge, push, or PR step.

1. Resolve the spec file from the plan index `spec:` field. Call that index file `<plan-index-file>`. With no plan, resolve the spec file naming this issue in the specs directory.
2. Refresh the target. Run `git fetch origin <base-branch>` when `origin` exists. The target ref is `origin/<base-branch>`. Without that run, the target ref is `<base-branch>`.
3. Run `uvx --from chewcw-artefact@latest artefact spec drift <spec-file> --target <target-ref>`. When a plan index resolved the spec, add `--plan-index <plan-index-file>`. With no plan, omit `--plan-index`.
4. On exit 1, stop. The report is the output. Do not merge. Do not push. Do not create a PR. Leave the branch and the worktree.
5. On exit 0, continue. A `CLASS: unverified` result proceeds. Name the class in the step report.
6. Record the class and output as `drift_result` for `ship`.

### `Q4` option A: Merge Locally

```bash
MAIN_ROOT=$(git -C "$(git rev-parse --git-common-dir)/.." rev-parse --show-toplevel)
cd "$MAIN_ROOT"
```

Apply `merge_strategy`. Run one row.

| `merge_strategy` | Action |
|---|---|
| `merge commit` | `git checkout <base-branch>`, `git pull`, `git merge <feature-branch>` |
| `squash` | `git checkout <base-branch>`, `git pull`, `git merge --squash <feature-branch>`, `git commit -m "<message>"` |
| `rebase merge` | In the feature worktree, run `git rebase <base-branch>`. Run the test command. From the main root, `git checkout <base-branch>`, `git pull`, `git merge --ff-only <feature-branch>` |

- Squash: use a message from the branch subjects. If none, stop and ask the human.
- Rebase conflict: stop. Do not clean up.

If tests fail on the merged result, stop. Leave the worktree and branch. Investigate. Nothing is pushed. The merge is local and recoverable.

Once the result is green, report `Merge strategy: <merge_strategy>.`
Report the merge result and hand cleanup to the `branch-cleanup` skill. If branch-cleanup is not installed, leave the worktree in place and report that cleanup needs it.

### Push and Create PR (`Q4` option B, or `Q4` option A on a detached HEAD)

Before the push, count the branch. Run `git diff --shortstat <base-branch>..<feature-branch>`.
Say: "Branch size: <files> files, <lines> changed lines."
Above 10 files or 400 lines, run `stacked-prs` with `<base-branch>` first.
On yes, stop here. `stacked-prs` owns the split and each `ship` handoff.
On no, push below. With no `stacked-prs` skill, say the recommendation, name the skill, and push below.

```bash
git push -u origin <feature-branch>
# git push origin HEAD:refs/heads/<new-branch>
```

Hand PR creation to the `ship` skill, sections 1 and 1b. It builds the body from repo evidence.

Pass `merge_strategy`, `branch_size`, and `drift_result` to `ship`.
Report `Merge strategy: <merge_strategy>.` in the report line.
It attaches images and video with `gh pr create --attach`. That flag uploads the file and rewrites the body ref to the permanent URL.

If `ship` is not installed, build the body by hand. Use `--attach` for images and video only. Paste text file contents into the body. Never paste a local file path as evidence. Add the Merge section ship section 1 defines.

Run `gh pr create --help` and `gh --version` before trusting memory. Report the URL to your human partner.

Keep the worktree — your human partner iterates on PR feedback.

### If your human partner asks to discard the work

Discard waits for a confirmation after a human ask.

This path needs an explicit request to throw the work away. Verify in the reply with `uvx --from chewcw-skill-msg@latest skill-msg render finish-branch-discard`, passing `name`, `commit_list`, and `path`.

Wait for confirmation. When it arrives:

```bash
MAIN_ROOT=$(git -C "$(git rev-parse --git-common-dir)/.." rev-parse --show-toplevel)
cd "$MAIN_ROOT"
```

Hand the worktree reclaim to the `branch-cleanup` skill for this verified discard, with no merged-proof branch delete. If branch-cleanup is not installed, leave the worktree in place and report that cleanup needs it. Then force-delete the branch. The work goes away, so no merge proof exists.

```bash
git branch -D <feature-branch>
```

## Retrospective hook

Once per branch, after the merge or PR choice. Run the retrospective skill. It stores one file with `uvx --from chewcw-ai-path@latest ai-path put retros`. Link parked findings and the fix-round count. Skip it for one-file changes.

## Report

Run `uvx --from chewcw-work-queue@latest work-queue --version` first. Include that version in your report. After the landing choice and the retrospective hook, render the report in the reply with `uvx --from chewcw-skill-msg@latest skill-msg render finish-branch-summary`. Pass `(empty)` for a field that does not apply. Omit `retrospective_path` and `retrospective_proposal` when there is no retrospective.

## Quick Reference

| Choice | Merge | Push | Keep Worktree |
|--------|-------|------|---------------|
| Q4 option A. Merge locally | yes (strategy per Step 4b) | - | - |
| Q4 option B. Create PR | on the forge | yes | yes |
| Q4 option B merges later | on the forge | - | - |
| Q4 option C. Keep as-is | - | - | yes |
| Discard (explicit request only) | - | - | - |

On a detached HEAD, the push choice is `Q4` option A and the keep choice is `Q4` option B.

## Common Rationalizations

| Excuse | Reality |
|--------|---------|
| "Tests passed earlier this session" | Run the suite on the tree you are about to integrate. A green run proves the tree it ran on. |
| "'Yeah, get rid of it' counts as confirmation" | Only the typed word `discard` authorizes deletion. |
| "The PR is up, so the worktree is clutter now" | PR feedback gets fixed in that worktree. It stays until the work lands. |
| "This other worktree looks stale — I'll clean it too" | Clean up only worktrees under `.worktrees/` or `worktrees/`. Everything else belongs to the host. |
| "The merged-result failure is probably flaky" | A failing merged result stops everything. Branch and worktree stay put while you investigate. |
| "The base branch is main" | Verify the fork point. Take a base only when one candidate survives. |
| "A demo would help here, I'll capture it" | Say the no-capture line at Step 4a. Capture only on a `Q4a A` reply. |
| "They didn't answer the capture question, so they want one" | Silence takes the no-capture line. No capture happens. |
| "The PR is open now, I'll record the demo from the merged tree" | Too late: the bundle must carry this branch and this head commit, or `ship` will not attach it. |
| "The push was rejected — force-push will fix it" | A rejected push means the remote moved. Investigate. Force-push only on your human partner's explicit request. |
| "I remember `gh` has no attach flag, so I will paste the path into the body" | Run `gh pr create --help`. `--attach` uploads the file and rewrites the body ref. A local path in the body is never evidence. |

## Next skill

- On a `Q4a A` reply, before the PR opens: `demo-evidence` - pass the current branch and head commit.
- If the human chooses a pull request: `ship` - hand it PR creation, sections 1 and 1b, with the branch name.
- After a merge: pass the merge result to `branch-cleanup`. It owns post-merge verification, queue close-out, and cleanup. If branch-cleanup is not installed, leave the worktree in place and report that cleanup needs it.
