---
name: executing-plans
description: Use this skill to run a written implementation plan in this session. Work through its tasks one at a time, with a review checkpoint between tasks. The signal against subagent-driven-development is that one session does every task and pauses at each checkpoint. Subagent-driven-development instead sends one fresh subagent for each independent task. This skill also triggers on "run the plan", "execute the plan at .ai/plans/...", and "run task 2 of the plan".
compatibility: Requires work-queue and ai-path and artefact and skill-msg on PATH or via uvx. Run with uvx --from chewcw-work-queue@latest work-queue && uvx --from chewcw-ai-path@latest ai-path && uvx --from chewcw-artefact@latest artefact && uvx --from chewcw-skill-msg@latest skill-msg
---

# Executing Plans

Message blocks use `uvx --from chewcw-skill-msg@latest skill-msg render <type>` (`render <type> --help` gives values). Run it with `uvx --from chewcw-skill-msg@latest skill-msg render <type>`. If that run fails, stop and report.

## Defaults

Every question here names one default, marked `[default]` on one option.
Silence takes it. So does a run with no human present.
Say which default you took, and why, in one line.
A gate that decides whether work proceeds defaults to no.
A default never publishes, deletes, tags, merges, or rewrites shared history.

## Overview

Load the plan's index and one task file at a time, choose a workspace, review critically, execute all tasks, report when complete.

**Announce at start:** "I'm using the executing-plans skill to implement this plan."

Read the project glossary once at start with `uvx --from chewcw-ai-path@latest ai-path get glossary --name GLOSSARY.md`. Use its terms in reports. If the glossary skill is not installed, read `docs/glossary/GLOSSARY.md` directly and continue. Do not write the glossary here.

## Entry gate

- If the chat has no plan dir (`00-index.md` path) and no issue number at `agent:build`, stop and ask: "Which plan should I run? Give me the plan dir or the issue number." Do not move on until you get it.
- Do not glob plan dirs. Do not list recent plans. Do not pick one.

## Claim first

The queue is the `work-queue` command. `claim` prints the artefact you are about to work from, and
`next:` names the skill to run after this one. Never apply a label by hand.

Run it with uvx first — no local install needed. Verify it with
`uvx --from chewcw-work-queue@latest work-queue --version`:

    uvx --from chewcw-work-queue@latest work-queue docs

The labels, gates and drift rules are printed by `uvx --from chewcw-work-queue@latest work-queue docs`.

The rung is the promise: `agent:plan` means a spec exists, `agent:build` means the plan is sealed.
`claim` exits 0 even when the artefact is missing, so read its `artefact:` line. That line,
not the label, says whether the work can start. A finding outside the plan is captured and
parked, never fixed in this branch.

### Plan facts

A plan states facts about the live repo. Examples are a free number, a file inventory,
and a call site. Another branch can spend that number or delete that file before Task 1.
Re-read them now. `subagent-driven-development` runs this same step before its first
dispatch.

Four questions, one command each. Compare every answer with what the plan states.

```bash
git ls-remote --tags origin
git merge-base --is-ancestor <base> origin/<default> && echo on-branch || echo behind
python3 -c 'import json,urllib.request;print(json.load(urllib.request.urlopen("https://pypi.org/pypi/<dist>/json"))["info"]["version"])'
git ls-tree -r --name-only HEAD && git grep -n '<symbol>'
```

- Tags: list the series of the tool the plan names. A number already on origin is spent.
- Registry: print the published version. A spent number can be published anyway.
- Merge state: a `base` that is not an ancestor of the default branch is stale.
- Files and symbols: every path and symbol a task names must resolve at HEAD.

A plan states a bump kind, not a number. Two cases still need this step. The first is a
plan older than that rule, which states a number. The second is a release task, which
resolves the number at run time and consumes it a few steps later. For the second case,
re-read the tag list just before the tag is cut.

A mismatch splits two ways.

- Mechanical: a renamed file or a moved path. Amend the task brief. Record one ledger line
  that names the command and its output.
- Semantic: a symbol or interface the plan assumes is gone. Stop and report. That
  amendment is a design change, so it belongs to a plan revision.

A spent number is neither. Stop and report it, so the release task can resolve a new one.
Never retag, delete a tag, or republish. Do not reuse a spent number.

Before you claim, make sure the plan still matches the code.

- Read `spec:` and `base:` from `00-index.md`.
- Run the `spec-revalidate` skill against the spec that `spec:` names.
- Stop when the report needs an answer from the user.

A plan with neither field is older than this step. Warn once and carry on.

Without `spec-revalidate`, run the drift procedure by hand. Each command answers one question.

```bash
git merge-base --is-ancestor <base> HEAD && echo on-branch || echo diverged
git log --oneline <base>..HEAD -- <path> [<path> ...]
git grep -n '<symbol>' -- <path>
```

Stop on a non-empty log until the user answers.

If the plan belongs to an issue (its `00-index.md` has a non-zero `issue:`), claim it before touching code:

```bash
uvx --from chewcw-work-queue@latest work-queue claim --stage agent:build --issue <n>
```

Exit 1 means another runner holds it. Stop. `claim` prints the plan directory. If that directory disagrees with the plan you were handed, stop and ask. Two plans for one issue is drift. `uvx --from chewcw-work-queue@latest work-queue verify` will report it either way.

The ledger is `$(uvx --from chewcw-ai-path@latest ai-path sdd --name <plan-name>)/progress.md`. Write every ledger entry with `uvx --from chewcw-artefact@latest artefact plan progress --plan <plan-dir>`. Never create `progress.md` in the plan directory. That directory is the sealed artefact.

When every task is done and the work is merged or handed off, close the loop:

```bash
uvx --from chewcw-work-queue@latest work-queue close --issue <n> --reason done
```

That comments, closes, and strips the queue label, so the item leaves the queue instead of sitting at `agent:build` looking unstarted.

**A finding outside the plan** never goes into the branch. Record it and park it, so it
is not lost and the task you claimed does not widen. `/skill:capture` does this when it is
installed. When it is not, do it directly:

```bash
uvx --from chewcw-work-queue@latest work-queue create --title "<what>" --body-file /tmp/finding.md --kind kind:bug
uvx --from chewcw-work-queue@latest work-queue park --issue <N> --to human:triage --reason "found outside the plan"
```

`kind:bug` when something is wrong, `kind:feature` when the finding names a wanted change.
The title says what you saw. The label says what it is.

The body says what you saw, where you saw it, and why it is not being fixed now. Do not
write `## Outcome` or `## Boundary`: those headings are what make an issue look scoped.

**Note:** This skill works better with subagents. Claude Code, Codex CLI, Codex App, Copilot CLI, Gemini CLI, and Pi with pi-mysubagent qualify. Run this skill in the controller session. See your platform's subagent docs. If subagents are available, use subagent-driven-development instead.

## When the plan is gone

The claim line names a plan directory. A missing directory, or a `SEAL.sha256` that fails, is not a build failure. The item belongs one rung lower.

1. Run `uvx --from chewcw-work-queue@latest work-queue move --issue <n> --to agent:plan --spec <the spec from the claim> --reason "plan lost: <what is missing>"`.
2. Hand off to `writing-plans`. It writes a fresh plan and seals it.
3. Do not release the claim. The item stays yours until the move.

Never re-seal a plan that is already gone. Re-planning from the spec is the next step.

## The Process

### Step 1: Choose the Workspace

Decide where this plan's code gets written **before** touching a file. The
decision is yours to make. This skill defines one question with three answers
so every agent asks the same thing the same way.

**Never start implementation on `main` / `master` / `develop` without your human partner's explicit consent.**

#### Step 1.0: Skip the Ask

Do **not** ask when any of these hold:

| Condition | Test | Action |
|---|---|---|
| Already in a linked worktree | `GIT_DIR != GIT_COMMON` (Step 1.1), and not a submodule | Proceed. Report which worktree |
| Workspace owned by the harness | herdr session worktree, a platform-provided throwaway checkout, or another environment-managed workspace | Proceed. Report the workspace |
| Preference already declared | your instructions this session named a mode ("use a worktree", "just make a branch", "skip worktrees") | Honor it verbatim. Do not re-ask |
| Non-interactive session | CI, `claude -p`, a scheduled run, or any run with no human to answer | Take the default: **option 2, new branch in place**. Report which mode you took and why |

Everything else asks.

#### Step 1.1: Detect Current State

```bash
GIT_DIR=$(cd "$(git rev-parse --git-dir)" 2>/dev/null && pwd -P)
GIT_COMMON=$(cd "$(git rev-parse --git-common-dir)" 2>/dev/null && pwd -P)
BRANCH=$(git branch --show-current)          # empty means detached HEAD
STATUS=$(git status --porcelain | wc -l)      # count of changed/untracked entries
ROOT=$(git rev-parse --show-toplevel)
```

`GIT_DIR != GIT_COMMON` is also true inside a **submodule**. Before treating
that as an existing worktree, verify:

```bash
git rev-parse --show-superproject-working-tree 2>/dev/null   # any output = submodule, not a worktree
```

A submodule is a normal repo checkout for this skill's purposes — you still ask.

#### Step 1.2: Ask

Render this block with `uvx --from chewcw-skill-msg@latest skill-msg render executing-plans-isolation`, passing `root`, `branch`, `branch_name`, and `state`. Do not add, drop, merge, or reword an option. If the answer is unclear, ask once more about the answer itself — do not repeat the whole block.

Default: option 2, a new branch in place.

Slot rules:

- `<branch>`: the current branch name. On a detached HEAD, write
  `detached HEAD` in place of the name.
- `<N>`: the `git status --porcelain` count from Step 1.1. Write `clean` when
  it is 0, otherwise `<N> uncommitted files`.
- `<branch-name>`: built by the rule in Step 1.2.1. Name it before you ask. Do not ask the human partner to invent it.

**Omit option 3 when `<branch>` is `main`, `master`, or `develop`.** In that
case present only options 1 and 2, and add this line directly after the
`Current state:` line:

Render this line with `uvx --from chewcw-skill-msg@latest skill-msg render executing-plans-isolation-protected`, passing `branch`.

Asking this way keeps option 3 available by explicit request while never
offering it as the default on a protected branch.

#### Step 1.2.1: Name the Branch

Every branch and worktree this skill creates is named `<type>/<feature-name>`.

| Part | Rule |
|---|---|
| `<feature-name>` | The plan directory name (`uvx --from chewcw-ai-path@latest ai-path plans` prints it) with its leading `YYYY-MM-DD-HHMMSS-` stripped. For a plan directory with the old shape, strip its leading `YYYY-MM-DD-` instead. `…/2026-11-10-120000-answer-reference-links/` and `…/2026-11-10-answer-reference-links/` both become `answer-reference-links` |
| `<type>` | `feat` by default. `fix` when the plan's goal is a bug fix. `chore` when the plan only touches docs, tooling, or config. `hotfix` only when your human partner says the fix is urgent |
| Full name | `feat/answer-reference-links` |

No plan directory, because the plan was pasted into chat or saved elsewhere?
Slugify the plan's title: lowercase it, replace every run of non-alphanumeric
characters with one `-`, trim leading and trailing `-`, cap at 50 characters.

`refactor` and `docs` are not valid branch types under Conventional Branch.
Put that work under `chore`.

Worktree placement: single source of truth is `git-worktrees`. If that skill is not found, fallback to `.worktrees/` at the project root. So
`feat/answer-reference-links` lives at `.worktrees/feat/answer-reference-links` in fallback mode.

Verify the name before you present it:

```bash
BRANCH="feat/answer-reference-links"
git check-ref-format --branch "$BRANCH" || echo "invalid branch name"
git branch --list "$BRANCH"   # any output = the name is taken
```

If the name is taken, append `-2`, then `-3`, until it is free. Never reuse,
reset, or force-move an existing branch.

Never name a branch `main`, `master`, `develop`, or a bare type with no
feature name.

#### Step 1.3: Act on the Answer

**Option 1 — worktree.** Use git-worktrees — it is the single source of truth for placement. If that skill is not found, fallback to `.worktrees/<branch-name>` at the project root. When the skill exists it owns the
mechanics and must run in this order:

1. Prefer a **native worktree tool** if the platform provides one — a tool
   named something like `EnterWorktree`, `WorktreeCreate`, a `/worktree`
   command, a `--worktree` flag, or herdr's workspace/worktree feature. Native
   tools own directory placement, branching, and cleanup. If you bypass them, your
   harness cannot see the state they left.
2. Only with no native tool, fall back to `git worktree add`. That skill
   covers directory selection, the `git check-ignore` safety test, dependency
   install, and the clean-baseline test run.

**Option 2 — new branch in place.** [default]

```bash
git checkout -b <branch-name>
```

Uncommitted changes follow you onto the new branch. Report them so nothing
surprises your human partner at finish time.

**Option 3 — work in place.** Create nothing. Report the branch you are on and
that no isolation was added.

Then run Steps 2 and 3 of git-worktrees — **Project
Setup** and **Prove a Clean Baseline** — regardless of which option was chosen.
Install dependencies and run the project's test suite to verify a clean
baseline. A dirty baseline makes every later failure ambiguous. If tests fail,
report the failures and ask whether to proceed.

#### Step 1.4: Restate the Choice

State the decision in one line as part of your running narration, so it is in
the transcript and later steps can rely on it:

Render the isolation line with `uvx --from chewcw-skill-msg@latest skill-msg render executing-plans-isolated-line`, passing `isolation` as one of `worktree at <path>`, `new branch <branch-name> in place`, or `none, working in place on <branch>`. For a worktree, use the `git-worktrees` path, or `.worktrees/<branch-name>` if that skill is not found.

The main checkout's `.ai/` holds every plan and every spec.
Never delete or move it, and clear scratch only under `.ai/sdd/<plan-name>/`.

Skip this line only in a case Step 1.0 already covered — and then say which
skip condition applied.

### Step 2: Load and Review Plan

1. Read the plan directory (`$(uvx --from chewcw-ai-path@latest ai-path plans)/<plan-name>`): start with `00-index.md` (goal, constraints, conventions, task table)
2. Review critically — identify any questions or concerns about the plan
3. If concerns: Raise them with your human partner before starting
4. If no concerns: Run `uvx --from chewcw-artefact@latest artefact plan verify <plan-dir>`. Fix the failed files as it prints, then create todos for the plan's tasks and proceed

### Step 3: Execute Tasks

For each task:
1. Mark as in_progress
2. Read that task's file (`NN-<task>.md`) plus the index's Global Constraints and Conventions. Never load all task files at once
3. Follow each step exactly (the task file has bite-sized steps)
4. Run verifications as specified
5. Record `uvx --from chewcw-artefact@latest artefact plan progress --plan <plan-dir> --task <N> --status complete --note "<summary>"`, then mark as completed

The plan index Decisions line may name an Accepted ADR. A conflict with that ADR stops the task. A missing ADR file stops the task too. Escalate both cases to the human. Edit no ADR file.

### Step 4: Verify and Review

Before the finish step, two gates run on the whole branch:

1. **Verification:** Use the `verify-completion` skill (if it is not installed, run the full suite and re-verify every Deliverable manually with the same evidence block). It runs
   the full suite on the current tree, re-verifies every plan Deliverable and
   Acceptance statement against a passing test, and reports the evidence
   block. A red suite or an unmatched criterion stops here — fix or stop, no
   partial done.
2. **Review:** Run the `code-review` skill on the whole branch
   (`MERGE_BASE..HEAD`), with the plan index as conventions anchor. If missing, or no reviewer can be dispatched, self-review the diff with the payload. Report the gate and why. Findings settle before Step 5. Parked rulings ride with the branch.

Unplanned or single-task work done in this session also exits through both
gates, at whatever scale fits.

### Step 5: Complete Development

After all tasks complete and verified:
- Announce: "I'm using the finish-branch skill to complete this work."
- **REQUIRED SUB-SKILL:** Use finish-branch (if it is not installed, verify tests, present the merge/PR options, and clean up manually)
- Follow that skill to verify tests, present options, execute choice

After finish, run one retrospective per plan, not per task. The finish skill calls it. That file is stored with `uvx --from chewcw-ai-path@latest ai-path put retros`, and Phase D of intent-to-scopes reads it on the next re-triage.

All three workspace modes are supported downstream. That skill reads git state,
not this skill's decision: a normal repo with a feature branch, a linked
worktree on a named branch, and a detached HEAD each get the right menu and
cleanup path.

## When to Stop and Ask for Help

**STOP executing immediately when:**
- Hit a blocker (missing dependency, test fails, instruction unclear)
- Plan has critical gaps preventing starting
- You don't understand an instruction
- Verification fails repeatedly

**Ask for clarification rather than guessing.**

## When to Revisit Earlier Steps

**Return to Step 2 when:**
- Partner updates the plan based on your feedback
- Fundamental approach needs rethinking

**Don't force through blockers** — stop and ask.

## Quick Reference

| Situation | Action |
|---|---|
| Already in a linked worktree | Skip the ask (Step 1.0) |
| In a submodule | Treat as a normal repo. Ask |
| Harness-provided workspace | Skip the ask (Step 1.0) |
| Preference declared in instructions | Honor it. Do not ask again |
| Non-interactive session | Option 2, new branch in place |
| Branch name needed | `<type>/<feature-name>` per Step 1.2.1 |
| Name already exists | Append `-2`, `-3`. Never reuse a branch |
| Native worktree tool exists | Use it. Never run `git worktree add` around it |
| No native tool | `git worktree add` per git-worktrees, or `.worktrees/<branch-name>` if skill not found |
| On `main`/`master`/`develop` | Omit option 3. Ask for explicit consent |
| Baseline tests fail | Report failures + ask before writing code |

## Common Rationalizations

| Excuse | Reality |
|---|---|
| "The user said 'go ahead', that's consent to work here" | "Go ahead" answers the task, not the isolation question. Ask Step 1.2 once. Only an explicit "work on `<branch>` anyway" authorizes option 3. |
| "A worktree is obviously safer, I'll just make one" | Isolation is your human partner's call, not a safety detail. Present all three options and wait. |
| "The tree is dirty, I'll stash and make a worktree" | Stashing loses the human partner's uncommitted work if anything goes wrong. Report the count and let them choose. |
| "They already answered this an hour ago" | A stated preference in instructions is a skip (Step 1.0). An answer to a past question in chat is not — re-ask. |
| "We're on a detached HEAD, so I must use a worktree" | Detached HEAD is just another state. Options 2 and 3 both work. The finish skill already narrows the menu. |
| "I'll pick a worktree and mention it in passing at the end" | Isolation is settled before code is written, by question. Announcing it afterwards is not a choice. |
| "This is a one-file fix, the question is overkill" | The friction is the point. Two extra seconds buys a workspace every later step can assume. |

## Remember
- Settle the workspace before writing any code, with the literal question
- Honor skip conditions instead of re-asking
- Never start implementation on `main`/`master`/`develop` without explicit consent
- Review plan critically first
- Follow plan steps exactly
- Don't skip verifications
- Reference skills when plan says to
- Stop when blocked, don't guess
- Claim before building, close when done, or the label lies about the state

## Next skill

Run these in order after all tasks complete:

1. `verify-completion` - pass the current tree and the plan index. Stop on a red suite or an unmatched criterion.
2. `code-review` - pass the whole-branch diff range and the plan index. Its findings settle before the finish step.
3. `finish-branch` - announce it, then follow it. It presents the options and executes the choice.
4. `retrospective` - after the finish step, once per plan. Pass the finished plan.