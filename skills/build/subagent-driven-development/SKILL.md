---
name: subagent-driven-development
description: Use this skill to run a sealed implementation plan in this session. Each task gets one fresh subagent with a clean context. The plan can also have several tasks that do not depend on each other. Use executing-plans instead when one session runs every task, with review checkpoints between them. For rival attempts at one task, use arena when installed. When it is not installed, run each attempt as a separate task here.
compatibility: Requires work-queue and ai-path and artefact via uvx. Run with uvx --from chewcw-work-queue@latest work-queue && uvx --from chewcw-ai-path@latest ai-path && uvx --from chewcw-artefact@latest artefact
---

# Subagent-Driven Development

## Defaults

Each question names one `[default]`. Silence takes it. State choice and why in one line. Gates default to no. Defaults never publish, delete, tag, merge, or rewrite shared history. Close issues only after landing evidence passes.

Run one task at time. Use fresh implementer and different reviewer per task. End with one whole-branch review.

Narrate one line between tool calls. Do not pause for approval. Stop only for unresolved BLOCKED, blocking ambiguity, or completed work. Never ask "Should I continue" or write progress summaries.

Read project glossary once at start with `uvx --from chewcw-ai-path@latest ai-path get glossary --name GLOSSARY.md`. Name its path in implementer brief so tasks use preferred terms. If glossary skill is not installed, read `docs/glossary/GLOSSARY.md` directly and continue. Do not write glossary here.

## Entry gate

- Search session and repo first for the plan dir (`00-index.md`) or issue number at `agent:build`. Read the session aim, claim output, or the single plan dir naming the issue. Use a named input or one candidate with no ask. State: `Took <input> because <evidence>. Reply <other input> to change it.` With no human, put that line in the report. With zero or several candidates, stop and ask: "Which plan should I run? Give me the plan dir or the issue number." Do not move on until answered. Do not pick one.
- A handoff in this session or a saved `Execution:` line in the scratch ledger is the named input. Take it with no which-plan ask. Ask no new question about execution mode. Then proceed to Claim first.

## Claim first

**Claim gate.** Before isolation and before any dispatch, read `issue:` from plan index frontmatter. If non-zero, claim issue at the build rung.

```bash
uvx --from chewcw-work-queue@latest work-queue claim --stage agent:build --issue <n>
```

Check `uvx --from chewcw-work-queue@latest work-queue --version`. Compare artefact path with plan directory. Stop on mismatch. Earlier rung never counts. Claim again at `agent:build`. Exit 1 means another runner holds it. Stop.

A named dispatch replaces only the part the user named. It waives no claim, scratch, ledger, report, or stream rule.

**Claim receipt.** Write in ledger Line 3: `Claim: #<n> at agent:build, artefact: <path>` for a non-zero issue. Copy path from output, not memory.

After the claim gate, run `spec-revalidate` against the spec the plan index names.
Post the chronicle entry the drift check names for the class.
Do this before isolation choice work and before any dispatch.
When the skill is not installed, run the inline drift commands from executing-plans.
Stop on a semantic result.

## When the plan is gone

Missing directory or failed `SEAL.sha256` is not build failure. Item belongs one rung lower.

1. Run `uvx --from chewcw-work-queue@latest work-queue move --issue <n> --to agent:plan --spec <spec from claim> --reason "plan lost: <what is missing>"`.
2. Hand off to `writing-plans` to write and seal fresh plan.
3. Do not release claim until move. Never re-seal. Re-plan from spec.

## When to Use
Moved to references/task-loop.md.

## The Process
Moved to references/task-loop.md.

## Setup

### Step 0: Git isolation

Moved to references/task-loop.md. Requires `executing-plans` Steps 1.0 through 1.4 verbatim.

Gate: do not run `scripts/sdd-workspace`, check ledger, read the plan, scan, or run `task-brief` until `Isolated:` exists. Only `issue:` for Claim first may precede it. Reading scratch ledger `Isolation:` line is also allowed before it. Never start on `main`, `master`, or `develop` without human consent.

### Step 1: Plan scratch dir and ledger

Run `scripts/sdd-workspace PLAN_DIR`. Resolves through `uvx --from chewcw-ai-path@latest ai-path sdd --name <plan-name>`.

Use `<scratch-dir>/progress.md` for ledger. Never create `progress.md` in plan directory. Never read or write another plan's directory. Never add ai-path dirs to `.gitignore`.

Read first line. Keep only if it names this plan. Resume at first task without `Task <N>: complete`. If last line names a fix round, resume at the next round. Leave another plan's ledger and stray `$(uvx --from chewcw-ai-path@latest ai-path sdd)/progress.md` in place.

Start ledger with `uvx --from chewcw-artefact@latest artefact plan progress --plan <plan-dir> --init --isolation "<mode>"`. Add `--claim-issue <n> --artefact <path>` for a non-zero issue. Copy claim path from output. A resumed ledger without Line 3 stops dispatch until the claim runs.

Before Task 1, run `uvx --from chewcw-artefact@latest artefact plan verify <plan-dir>`. On failure, follow re-read, re-review, and re-seal steps it prints.

After compaction, trust ledger and `git log`. `git clean -fdx` destroys scratch.

Before each dispatch, snapshot: `cp -a "$(dirname "$(uvx --from chewcw-ai-path@latest ai-path plans)")" "/tmp/ai-<plan-name>"`. After report, restore missing files.

Read index once. Create one todo per task. Do not read task files. Use `task-brief` to extract each brief.

Scan task files once before Task 1. Present one batched question with each finding beside the plan text. Ask which rule governs before execution. Write `Default:` on the same line as its finding, before any took line for it.

State default beside each finding, with its evidence.
Where plan text allows the pick, state its took line: `Took <pick> because <plan evidence>. Reply <other pick> to change it.`
A plan conflict leaves the loop for a human call.
No default changes a governing rule mid-build.

Before first dispatch, run the plan facts step from `executing-plans`. Without `executing-plans`, run `git ls-remote --tags origin` and the registry read. Record one ledger line for it with `uvx --from chewcw-artefact@latest artefact plan progress`. Amend a mechanical mismatch in the task brief. Stop on a semantic one because it needs plan revision.

## Model Selection

Moved to references/task-loop.md. Always name model.

Smoke-test each model before Task 1 with same dispatch shape and a long first prompt. Use most capable model for final review. Rounds 4 and 5 use a stronger model.

## The Task Loop

Moved to references/task-loop.md.

### 1. Dispatch the implementer

Dispatch one fresh implementer with `scripts/task-brief PLAN_DIR N` output and `implementer-prompt.md`.

Gate: transcript must contain `Isolated:`. A non-zero issue requires ledger Line 3. Stop and name missing fact. Record BASE with `git rev-parse HEAD` and snapshot `.ai`.

Name project context, brief, earlier interfaces, ADR path, ambiguity resolution, `task-N-report.md`, and `task-N-stream.md`. Exact values belong only in brief. Never make implementer read whole plan.

The implementer writes both files in scratch. An external runner uses same dispatch shape. It does not replace the report file or the stream file. Do not move these artifacts to `/tmp`. Implementers never create, accept, or edit an ADR. A missing or conflicting ADR blocks the controller. Never dispatch in parallel.

### 2. Handle the report

Route each status.

- DONE: run `uvx --from chewcw-artefact@latest artefact review freeze --plan PLAN_DIR --range BASE..HEAD`, then dispatch reviewer with the path on its `file:` line.
- DONE_WITH_CONCERNS: resolve correctness or scope concerns. Note observations and continue.
- NEEDS_CONTEXT: provide missing context and re-dispatch.
- BLOCKED: add context, use stronger model, split task, or escalate bad plan.

Never use `HEAD~1` as BASE. Never ignore escalation. Never retry same model unchanged. Answer questions before or during work.

### 3. Check the task

Run task check after every task. Never skip. Never accept a report without a verdict. Require spec compliance and task quality.

Never dispatch a reviewer without the freeze diff file. Give the brief, report, and binding constraints. Do not ask it to repeat implementer tests.

Code blocks with target source must name file first. Do not pre-judge findings. Resolve every "Cannot check from diff" item before completion. Use `task-reviewer-prompt.md`.

### 4. The fix loop

Run one fix dispatch and one scoped re-check per round. Use at most five rounds.

Start on spec failure, a Critical or Important finding, or a real check gap. Record Minor findings as deferred. A plan conflict goes to the human. The plan wins until the human answers.

Rounds 1 through 3 resume original implementer. If the harness cannot, use a fresh implementer with the brief, report, stream, and findings. Rounds 4 and 5 use a fresh implementer and a stronger model.

Each round needs covering tests, command, output, report append, and stream append. Re-check with `uvx --from chewcw-artefact@latest artefact review freeze --plan PLAN_DIR --range FIX_BASE..HEAD` and `re-review-prompt.md`. New Critical or Important breakage joins open findings.

After each round, append `Task <N>: fix round <R>/5 (<X> addressed, <Y> open — <finding one-liners>. commits <a7>..<b7>)`. Never fix findings in the controller session.

At round 5, stop and adjudicate. Park wrong or unused findings with a ruling. A load-bearing finding blocks the task and goes to the human. Record every ruling.

### 5. Complete the task

Close task when clean or all findings have parked rulings.

Record `uvx --from chewcw-artefact@latest artefact plan progress --plan <plan-dir> --task <N> --status complete --note "commits <base7>..<head7>, review clean"`. After a tripped breaker, use `--note "commits <base7>..<head7>, <K> parked"`. Mark the todo complete. Never move on with an open Critical or Important issue.

## Final Check

Moved to references/task-loop.md. Run `uvx --from chewcw-artefact@latest artefact review freeze --plan PLAN_DIR --range MERGE_BASE..HEAD` and use `code-review`. If missing, review package against plan index.

If check finds issues, use one fix wave and one scoped re-check. No second wave. Apply breaker rules to remaining findings.

## Finish

Moved to references/task-loop.md. Run `verify-completion` after final check is clean. If missing, run suite and check Deliverables manually.

Archive with `scripts/sdd-workspace --archive PLAN_DIR`. Never delete scratch. Announce: "I'm using the finish-branch skill to complete this work." Use `finish-branch` or manual fallback.

## Common Rationalizations

Moved to references/task-loop.md.
