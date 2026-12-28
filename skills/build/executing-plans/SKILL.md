---
name: executing-plans
description: Use this skill to run a written implementation plan in this session. Work through its tasks one at a time, with a review checkpoint between tasks. The signal against subagent-driven-development is that one session does every task and pauses at each checkpoint. Subagent-driven-development instead sends one fresh subagent for each independent task. This skill also triggers on "run the plan", "execute the plan at a plans-dir path", and "run task 2 of the plan".
compatibility: Requires work-queue and ai-path and artefact and skill-msg via uvx. Run with uvx --from chewcw-work-queue@latest work-queue && uvx --from chewcw-ai-path@latest ai-path && uvx --from chewcw-artefact@latest artefact && uvx --from chewcw-skill-msg@latest skill-msg
---

# Executing Plans

Message blocks use `uvx --from chewcw-skill-msg@latest skill-msg render <type>` (`render <type> --help` gives values). Run it with `uvx --from chewcw-skill-msg@latest skill-msg render <type>`. If that run fails, stop and report. A human-facing rendered block is chat text to print in reply.

## Defaults

Every question names one default, marked `[default]` on one option.
Silence takes it. So does a run with no human present.
Say which default you took, and why, in one line.
A gate that decides whether work proceeds defaults to no.
A default never publishes, deletes, tags, merges, or rewrites shared history.

## Overview

Load plan index and one task file at a time. Choose workspace. Execute all tasks. Report when complete.

**Announce at start:** "I'm using executing-plans skill to implement this plan."

Read project glossary once at start with `uvx --from chewcw-ai-path@latest ai-path get glossary --name GLOSSARY.md`. Use its terms in reports. If glossary skill is not installed, read `docs/glossary/GLOSSARY.md` directly and continue. Do not write glossary here.

## Entry gate

- Search session and repo first for plan dir (`00-index.md`) or issue number at `agent:build`. Read session aim, claim output, or single plan dir naming issue.
- With a named input or one candidate, use it with no ask. State an inferred input in one line: `Took <input> because <evidence>. Reply <other input> to change it.` With no human, put that line in the report. State it for the plan pick too.
- With zero or several candidates, stop and ask: "Which plan should I run? Give me plan dir or the issue number." Do not move on until you get it. Do not pick one.

## Claim first

Queue is `work-queue` command. `claim` prints artefact you are about to work from, and
`next:` names skill to run after this one. Never apply a label by hand.

Run it with uvx first — no local install needed. Verify it with
`uvx --from chewcw-work-queue@latest work-queue --version`:

    uvx --from chewcw-work-queue@latest work-queue docs

The labels, gates and drift rules are printed by `uvx --from chewcw-work-queue@latest work-queue docs`.

The rung is the promise: `agent:plan` means a spec exists, `agent:build` means the plan is sealed.
`claim` exits 0 when the artefact is missing, so read its `artefact:` line. That line,
not the label, says whether work can start. A finding outside the plan is captured and
parked, never fixed in this branch.

### Plan facts

Plan states facts about live repo. Another branch can spend number or delete file before Task 1. Re-read them. `subagent-driven-development` runs this step.

Four questions, one command each. Compare every answer with what plan states.

```bash
git ls-remote --tags origin
git merge-base --is-ancestor <base> origin/<default> && echo on-branch || echo behind
python3 -c 'import json,urllib.request;print(json.load(urllib.request.urlopen("https://pypi.org/pypi/<dist>/json"))["info"]["version"])'
git ls-tree -r --name-only HEAD && git grep -n '<symbol>'
```

- Tags: list series of tool the plan names. Number on origin is spent.
- Registry: print published version. A spent number can be published anyway.
- Merge state: `base` not ancestor of default branch is stale.
- Files and symbols: every path and symbol task names must resolve at HEAD.

Plan states bump kind, not a number. Two cases need this step. Older plan states a number. A release task resolves its number at run time. Re-read tag list before the cut.

A mismatch splits two ways.

- Mechanical: renamed file or moved path. Amend task brief. Record one ledger line
  that names command and its output.
- Semantic: symbol or interface plan assumes is gone. Stop and report. That
  amendment is a design change, so it belongs to a plan revision.

A spent number is neither. Stop and report it, so the release task can resolve a new one.
Never retag, delete a tag, or republish. Do not reuse a spent number.

If `00-index.md` has non-zero `issue:`, claim it first:

```bash
uvx --from chewcw-work-queue@latest work-queue claim --stage agent:build --issue <n>
```

Exit 1 means another runner holds it. Stop. `claim` prints plan directory. If it disagrees with handed plan, stop and ask. Two plans, one issue: drift. `uvx --from chewcw-work-queue@latest work-queue verify` reports it.

After the claim, make sure the plan matches the code.

- Read `spec:` and `base:` from `00-index.md`.
- Run `spec-revalidate` against spec `spec:` names.
- Post the entry the drift result names. Drift owns the exact chronicle call per class.
- Stop when the report needs an answer from the user.

No fields means older plan. Warn once, carry on.

Without `spec-revalidate`, run drift procedure by hand.

```bash
git merge-base --is-ancestor <base> HEAD && echo on-branch || echo diverged
git log --oneline <base>..HEAD -- <path> [<path> ...]
git grep -n '<symbol>' -- <path>
```

Stop on non-empty log until user answers. After classifying drift, post entry naming class=clean with HEAD base when ancestor passes and touched-path log empty.

The ledger is `$(uvx --from chewcw-ai-path@latest ai-path sdd --name <plan-name>)/progress.md`. Write every ledger entry with `uvx --from chewcw-artefact@latest artefact plan progress --plan <plan-dir>`. Never create `progress.md` in the plan directory. That directory is the sealed artefact.

When every task is done and work is merged or handed off, close the loop:

```bash
uvx --from chewcw-work-queue@latest work-queue close --issue <n> --reason done
```

That comments, closes, strips the queue label.

**A finding outside the plan** never goes into the branch. Record it and park it, so it
is not lost and the task you claimed does not widen. `/skill:capture` does this when
installed. When it is not, do it:

```bash
uvx --from chewcw-work-queue@latest work-queue create --title "<what>" --body-file /tmp/finding.md --kind kind:bug
uvx --from chewcw-work-queue@latest work-queue park --issue <N> --to human:triage --reason "found outside the plan"
```

`kind:bug` when something is wrong, `kind:feature` when the finding names a wanted change.
The title says what you saw. The label says what it is.

The body says what you saw, where, why it is not fixed. Do not write `## Outcome` or `## Boundary`. Those headings make an issue look scoped.

If subagents are available, use subagent-driven-development instead.

## When the plan is gone

A missing plan directory, or a `SEAL.sha256` that fails, is not a build failure. The item belongs one rung lower.

1. Run `uvx --from chewcw-work-queue@latest work-queue move --issue <n> --to agent:plan --spec <the spec from the claim> --reason "plan lost: <what is missing>"`.
2. Hand off to `writing-plans`. It writes a fresh plan and seals it.
3. Do not release the claim. The item stays yours until the move.

Never re-seal a plan that is gone.

## The Process

### Step 1: Choose the Workspace

Decide where this plan's code gets written **before** touching a file. This skill defines one question with three answers. Every agent asks it the same way.

**Never start implementation on `main` / `master` / `develop` without your human partner's explicit consent.**

#### Step 1.0: Skip the Ask

Do **not** ask when any of these hold:

| Condition | Test | Action |
|---|---|---|
| Already in a linked worktree | `GIT_DIR != GIT_COMMON` (Step 1.1), and not a submodule | Proceed. Report which worktree |
| Workspace owned by the harness | herdr worktree, supplied throwaway checkout, or environment-managed workspace | Proceed. Report the workspace |
| Preference already declared | your instructions this session named a mode ("use a worktree", "just make a branch", "skip worktrees") | Honor it verbatim. Do not re-ask |
| Isolation answered at the writing-plans handoff | Scratch `progress.md` holds an `Isolation:` line | Run `references/isolation-resume.md` first. Then proceed in that mode per Step 1.3. Report it. Do not ask except the Step 1.3 protected-branch fallback |
| Non-interactive session | CI, `claude -p`, scheduled run, or no human to answer | Take the default: **option 2, new branch in place**. Report mode and why |
| Clean tree off a protected branch | git status empty and branch not main, master, or develop | Take option 2, a new branch in place. Report the mode and why |

Run that saved-phrase step before the generic linked-worktree row. A mismatch stops the run.

State the took line: `Took <pick> because <evidence>. Reply <other option> to change it.` Dirty tree and protected branch keep the ask. Everything else asks.

A dirty tree asks before any workspace choice. A protected branch with uncommitted work asks the same way. Silence stops on these cases instead of taking a default.

#### Step 1.1: Detect Current State

```bash
GIT_DIR=$(cd "$(git rev-parse --git-dir)" 2>/dev/null && pwd -P)
GIT_COMMON=$(cd "$(git rev-parse --git-common-dir)" 2>/dev/null && pwd -P)
BRANCH=$(git branch --show-current)          # empty means detached HEAD
STATUS=$(git status --porcelain | wc -l)      # count of changed/untracked entries
ROOT=$(git rev-parse --show-toplevel)
```

`GIT_DIR != GIT_COMMON` is true inside a **submodule**. Before treating
that as an existing worktree, verify:

```bash
git rev-parse --show-superproject-working-tree 2>/dev/null   # any output = submodule, not a worktree
```

A submodule is a repo checkout for this skill's purposes — you still ask.

#### Step 1.2: Ask

Render this block in the reply with `uvx --from chewcw-skill-msg@latest skill-msg render executing-plans-isolation`, passing `root`, `branch`, `branch_name`, and `state`. Do not add, drop, merge, or reword an option. If unclear, ask once more about the answer. Do not repeat the whole block.
A saved handoff answer never reaches this step. The Step 1.0 row above sends that run to Step 1.3.

Get every slot from Step 1.1 yourself. Never ask the human for a slot. Say it with the ask: silence on a dirty tree stops, it does not consent.

Default: option 2, a new branch in place.

Slot rules:

- `<branch>`: the current branch name. On a detached HEAD, write
  `detached HEAD` in place of the name.
- `<N>`: `git status --porcelain` count from Step 1.1. Write `clean` when
  0, otherwise `<N> uncommitted files`.
- `<branch-name>`: built by Step 1.2.1 rule. Name it before you ask. Do not ask your partner to invent it.

**Omit option 3 when `<branch>` is `main`, `master`, or `develop`.** In that
case present only options 1 and 2, and add this line after the
`Current state:` line:

Render this line in the reply with `uvx --from chewcw-skill-msg@latest skill-msg render executing-plans-isolation-protected`, passing `branch`.

Asking this way keeps option 3 available by explicit request while never
offering it as the default on a protected branch.

#### Step 1.2.1: Name the Branch

Every branch and worktree this skill creates is named `<type>/<feature-name>`.

| Part | Rule |
|---|---|
| `<feature-name>` | Plan name (`uvx --from chewcw-ai-path@latest ai-path plans`): strip `YYYY-MM-DD-HHMMSS-`. Old: strip `YYYY-MM-DD-`. `…/2026-11-10-120000-answer-reference-links/` and `…/2026-11-10-answer-reference-links/` become `answer-reference-links` |
| `<type>` | `feat` default. `fix` bugs. `chore` docs/tooling/config only. `hotfix` human urgent only |
| Full name | `feat/answer-reference-links` |

No plan directory, because the plan was pasted into chat or saved elsewhere?
Slugify the plan's title: lowercase it, replace every run of non-alphanumeric
characters with one `-`, trim leading and trailing `-`, cap at 50 characters.

`refactor` and `docs` are not valid branch types under Conventional Branch.
Put that work under `chore`.

Worktree placement: `git-worktrees` is the single source of truth. Not found: fallback `.worktrees/<branch-name>`. So
`feat/answer-reference-links` lives at `.worktrees/feat/answer-reference-links`.

Verify the name before you present it:

```bash
BRANCH="feat/answer-reference-links"
git check-ref-format --branch "$BRANCH" || echo "invalid branch name"
git branch --list "$BRANCH"   # any output = the name is taken
```

If the name is taken, append `-2`, then `-3`, until free. Never reuse,
reset, or force-move an existing branch.

Never name a branch `main`, `master`, `develop`, or a bare type with no
feature name.

#### Step 1.3: Act on the Answer

Saved phrase starting `worktree` maps to option 1. Saved phrase starting `new branch` maps to option 2. Saved phrase starting `none` maps to option 3. Saved phrase starting `harness`: proceed in place, report the workspace, create nothing. When saved phrase maps to option 3 on current branch `main`, `master`, or `develop`, do not proceed in place. Fall back to Step 1.2 so protected consent line renders and choice 3 stays omitted.

**Option 1 — worktree.** git-worktrees owns placement. Not found: `.worktrees/<branch-name>`. Found, in order:

1. Prefer **native worktree**: `EnterWorktree`, `WorktreeCreate`, `/worktree` command, `--worktree` flag, herdr workspace/worktree feature. They own placement, branching, cleanup.
2. No native tool: fallback `git worktree add`. Skill covers selection, `git check-ignore`, installs, baseline tests.

**Option 2 — new branch in place.** [default]

```bash
git checkout -b <branch-name>
```

Uncommitted changes follow you onto the new branch. Report them so nothing
surprises your human partner at finish time.

**Option 3 — work in place.** Create nothing. Report the branch you are on and
that no isolation was added.

Run Steps 2 and 3 of git-worktrees — **Project
Setup** and **Prove a Clean Baseline** — regardless of which option was chosen.
Install dependencies and run the project's test suite to verify a clean
baseline. A dirty baseline makes every later failure ambiguous. If tests fail,
report the failures and ask whether to proceed.

#### Step 1.4: Restate the Choice

State the decision in the transcript:

Render the isolation line in the reply with `uvx --from chewcw-skill-msg@latest skill-msg render executing-plans-isolated-line`, passing `isolation` as one of `worktree at <path>`, `new branch <branch-name> in place`, `none, working in place on <branch>`, or `harness workspace at <root>`. For a worktree, use `git-worktrees` or `.worktrees/<branch-name>`.

The main checkout holds every plan and every spec.
Never delete or move it. Clear scratch only under `$(uvx --from chewcw-ai-path@latest ai-path sdd --name <plan-name>)`.

Skip this line only for Step 1.0 cases other than saved phrases. A saved phrase acted on in Step 1.3 always requires it. Then say which
skip condition applied.

### Step 2: Load and Review Plan

1. Read the plan directory (`$(uvx --from chewcw-ai-path@latest ai-path plans)/<plan-name>`): start with `00-index.md`
2. Review critically — identify any questions or concerns about the plan
3. If concerns: Raise them with your human partner before starting
4. If no concerns: Run `uvx --from chewcw-artefact@latest artefact plan verify <plan-dir>`. Fix failed files as printed, create todos, and proceed

### Step 3: Execute Tasks

For each task:
1. Mark as in_progress
2. Read that task's file (`NN-<task>.md`) plus the index's Global Constraints and Conventions. Never load all task files at once
3. Follow each step
4. Run verifications under the dispatch timeout
5. Before marking a task complete, delete each new comment unless an exception covers it or it records a limit code cannot show. Reuse existing code and the standard library before writing new code.
6. Record `uvx --from chewcw-artefact@latest artefact plan progress --plan <plan-dir> --task <N> --status complete --note "<summary>"`, then mark as completed

The plan index Decisions line may name an Accepted ADR. A conflict with that ADR stops the task. A missing ADR file stops the task. Escalate both cases to the human. Edit no ADR file.

### Step 4: Verify and Review

Before the finish step, two gates run on the branch:

1. **Verification:** Use the `verify-completion` skill (if not installed, run the full suite and re-verify every Deliverable with the same evidence block). It runs
   the full suite on the current tree, re-verifies every plan Deliverable and
   Acceptance statement against a passing test, and reports the evidence
   block. A red suite or an unmatched criterion stops — fix or stop, no
   partial done. Run it under the timeout the dispatch names.
   Skip a wrapper when the command has a timeout.
   On timeout, report the blocked command and stop.
   Never report the full suite green after a timeout.
2. **Review:** Run the `code-review` skill on the branch
   (`MERGE_BASE..HEAD`), with the plan index as conventions anchor. If missing, or no reviewer can be dispatched, self-review the diff with the payload. Report the gate and why. Findings settle before Step 5. Parked rulings ride with the branch.

Unplanned or single-task work done in this session exits through both
gates, at whatever scale fits.

### Step 5: Complete Development

After all tasks complete and verified:
- Announce: "I'm using the finish-branch skill to complete this work."
- **REQUIRED SUB-SKILL:** Use finish-branch (if not installed, verify tests, present the merge/PR options, and clean up)
- Follow that skill to verify tests, present options, execute choice

After finish, run one retrospective per plan. The finish skill calls it.

## When to Stop and Ask for Help

**STOP executing when:**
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
- Follow plan steps
- Don't skip verifications
- Reference skills when plan says to
- Stop when blocked, don't guess
- Claim before building, close when done, or the label lies about the state

## Next skill

Run these after all tasks complete:

1. `verify-completion` - pass the current tree and the plan index. Stop on a red suite or an unmatched criterion.
2. `code-review` - pass the whole-branch diff range and the plan index. Its findings settle before the finish step.
3. `finish-branch` - announce it, then follow it. It presents the options and executes the choice.
4. `retrospective` - after the finish step, once per plan. Pass the finished plan.
