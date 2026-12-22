---
name: writing-plans
description: Use when you have a spec or requirements for a multi-step task, before touching code. Produces a split plan (short index plus one self-contained file per task) that fits small context windows. Also audits the comments in every code block it drafts or revises, so the plan never ships comments that only make sense.
compatibility: Requires work-queue and ai-path and artefact and skill-msg via uvx. Run with uvx --from chewcw-work-queue@latest work-queue && uvx --from chewcw-ai-path@latest ai-path && uvx --from chewcw-artefact@latest artefact && uvx --from chewcw-skill-msg@latest skill-msg
---

# Writing Plans

Message blocks use `skill-msg render <type>` (`render <type> --help` gives values). Run it with `uvx --from chewcw-skill-msg@latest skill-msg render <type>`. If that run fails, stop and report.

## Defaults

Every question names one default, marked `[default]` on one option.
Silence takes it. So does a run with no human.
Say which default you took, and why, in one line.
A gate that decides whether work proceeds defaults to no.
A default never publishes, deletes, tags, merges, or rewrites shared history.

## Overview
Moved to references/plan-details.md.

## Entry gate

- No spec path or pasted requirements: ask "Which spec should I plan from? Give me the spec path or paste the requirements." Wait.
- `uvx --from chewcw-ai-path@latest ai-path specs` gives the specs dir. Never guess a relative path.
- A missing named spec path stops the run. Name it. No paste fallback.
- A spec outside that dir is not a planning input yet. Say so and offer to copy it in. Copy only on agreement.
- Do not search for specs or guess a candidate.
- Run `uvx --from chewcw-work-queue@latest work-queue verify 2>&1 | grep '^V3'`. If that run fails, stop and report. If the spec's issue appears, stop and name it.
- Before planning, run `spec-revalidate`. If missing, follow `spec-drift.md`. A spec with `base` behind HEAD over `touches` stops the run until the user answers. No `base` means unverified. Say so once.
- With `work-queue`, run `uvx --from chewcw-work-queue@latest work-queue verify 2>&1 | grep '^V3'`. If the spec's issue appears, stop and name it. Without it, skip and say once.
- If the shape is contested or spans modules, run `architect` first. If `architect` is not installed, sketch two shapes inline in this plan.

**Context:** `git-worktrees` owns placement at execution time. If missing, fall back to `.worktrees/<branch-name>`.

**Test scope:** this file decides what tests say, not which behaviours get tests, their level, or whether the suite catches bugs. `test-plan` runs before task files. If missing, answer its three questions in the index header: level per criterion, untestable criteria, mutation decision. Say once you did it inline.

**Save plans to:** run `uvx --from chewcw-artefact@latest artefact plan create --name <feature-name>`. Use its printed directory and index path. Do NOT add `.ai/` to `.gitignore`.

```
00-index.md      goal, constraints, conventions, task table (max ~100 lines)
01-<task>.md     one self-contained file per task, in execution order
02-<task>.md
SEAL.sha256      integrity seal (written last)
```

Status lives in the scratch dir: `$(uvx --from chewcw-ai-path@latest ai-path sdd --name <plan-name>)/progress.md`. Never write it into the plan directory.

## Plan language
Moved to references/plan-details.md.

## Scope Check
Moved to references/plan-details.md. Multiple independent subsystems become separate plans. More than ~12 tasks is a scope signal.

## File Structure
Moved to references/plan-details.md.

## Size Limits (hard caps, overriding Task Right-Sizing)
Moved to references/plan-details.md.

## Detail level
Moved to references/plan-details.md.

## Write each piece of code once
Moved to references/plan-details.md.

## Task Right-Sizing
Moved to references/plan-details.md.

## Queue

**Before writing**, if you work an issue:

```bash
uvx --from chewcw-work-queue@latest work-queue claim --stage agent:plan --issue <n>
```

`claim` prints the spec path. Read it. Exit 1 means another runner holds it: stop.

**After the plan review gate**, archive old plans: run `uvx --from chewcw-artefact@latest artefact plan archive --issue <n> --keep <new plan dir>`. Then name the new plan in the claim, then move the rung.

```bash
uvx --from chewcw-work-queue@latest work-queue record --issue <n> --artefact "$(uvx --from chewcw-ai-path@latest ai-path plans)/<dir>/00-index.md"
uvx --from chewcw-work-queue@latest work-queue move --issue <n> --to agent:build \
  --plan "$(uvx --from chewcw-ai-path@latest ai-path plans)/<dir>/00-index.md"
```

`move` verifies the seal, so an edited plan cannot reach `agent:build`.

Moved to references/plan-details.md.

## When the artefact is gone
Moved to references/plan-details.md. Run `uvx --from chewcw-work-queue@latest work-queue recover-spec --issue <n> --write` first. Read the frontmatter. Continue only on `status: ready` with `gate: passed`. On `status: draft`, move to `agent:spec` and stop. A recovered spec needs `spec-revalidate`.

## Index template (`00-index.md`)
Moved to references/plan-details.md.
Render the index with `uvx --from chewcw-artefact@latest artefact format --kind plan-index --target file`. Render tasks with `uvx --from chewcw-artefact@latest artefact format --kind plan-task --target file`.
```markdown
> **For agentic workers:** REQUIRED SUB-SKILL: Use subagent-driven-development (recommended) or executing-plans. Load this index and ONE task file at a time. Never edit plan files during execution; record status in scratch dir's `progress.md` (`uvx --from chewcw-ai-path@latest ai-path sdd --name <plan-name>`, where `<plan-name>` is this directory name), never in this plan directory.
```

## Conventions
- The plan's scratch directory is `$(uvx --from chewcw-ai-path@latest ai-path sdd --name <plan-name>)`. Write briefs, reports, streams, the `progress.md` ledger, and review packages. Use `/tmp` for screenshots and throwaway probes only. Never write execution state into the plan directory.
- Run commands from the worktree root. Never name that root by an absolute checkout path. Start a root change with `cd "$(git rev-parse --show-toplevel)"`.
[Naming, patterns, test framework, error handling, commit style. Stated once. Task files never repeat them.]

## No Placeholders
Moved to references/plan-details.md.

## Task file template (`NN-<name>.md`)
Moved to references/plan-details.md.

## Code blocks (when the plan has any)
Moved to references/plan-details.md.

## Self-Review

After writing the complete plan, check it against the spec yourself. No subagent dispatch.

Moved to references/plan-details.md. Items 1 to 13 are there.

14. **Command runs:** A run step whose expected output states repo state is current-state. Run each before sealing and match its output to the expectation. On mismatch, fix the command or expected output in the plan file. Rerun the fixed command. Seal only after a clean rerun. A later-class command runs only after this plan's edits. Write `Later-class:` in that step. A commit step is later-class. Do not run a later-class command at plan time. Give its step one basis line: a run of the command shape on an existing target, or why none can serve. A command with no basis line fails this review. Keep each expected output to a stable part when output varies: an exit code, a count, or a named substring. Never drop an expected output to pass this item. A code block with target code joins this item only when its step tells reader to run it.

15. **Review fields:** The index `## Review` section has `Decision points` and `Risks`. Each field is filled or says `none`.

Fix issues inline. Run `uvx --from chewcw-artefact@latest artefact plan check <dir>`. Then run `uvx --from chewcw-artefact@latest artefact plan seal <dir>`.

## Plan Integrity Seal (stale-context guard)

**Seal (after Self-Review passes, before presenting):**

Run `uvx --from chewcw-artefact@latest artefact plan seal <dir>`. Item 14 must pass first. Tell the user: "Review and edit the files directly. I will check them from disk before executing." Any later edit needs `uvx --from chewcw-artefact@latest artefact plan seal <dir>` again.

**Check (before any execution):**

Run `uvx --from chewcw-artefact@latest artefact plan verify <dir>`. If it names changed, missing, or unlisted files, follow the scoped re-review and reseal steps in `references/plan-details.md`.

## Plan review gate

Run after sealing, before Queue steps.

Run `python3 <skill-directory>/scripts/build_plan_review.py <plan-dir>`. It writes `review.html` beside `00-index.md`. Read `references/review-page.md` for page rules, the Plannotator usability check, and the revision loop.

When Plannotator is usable, run `plannotator annotate "<plan-dir>" --gate --json` and wait.
- `approved`: continue to archive, record, and move. Take the marked handoff default, option 1 Subagent-Driven, with no handoff ask. State: `Took <pick> because <evidence>. Reply <other option> to change it.` Show optional feedback without editing the sealed plan.
- `annotated`: follow the revision loop in `references/review-page.md`.
- `dismissed`: stop before archive, record, move, and handoff.

Without Plannotator, or on missing binary, missing flags, no human, failure, or invalid JSON, print the `review.html` path. That is never approval. The handoff question stays the approval point. With no human present, put any took line in the report and run no prompt. Do not start execution without the handoff answer.

## Output Clarity
Moved to references/plan-details.md.

## Execution Handoff

Run `uvx --from chewcw-artefact@latest artefact plan verify <dir>` first, then move the issue to `agent:build` if it has one (see Queue). Then offer:

Print the handoff with `uvx --from chewcw-skill-msg@latest skill-msg render writing-plans-execution-handoff`, passing `plan_path` as `$(uvx --from chewcw-ai-path@latest ai-path plans)/<dir>/`.

**Executor contract (both options):**
- Claim at `agent:build` before Task 1 when `issue:` is non-zero. Each execution skill states its exact claim form.
- The orchestrator loads only `00-index.md` and the scratch dir's `progress.md` (`$(uvx --from chewcw-ai-path@latest ai-path sdd --name <plan-name>)/progress.md`). It never loads all task files at once.
- Each task gets fresh context: index (Global Constraints, Conventions) plus that task file.
- A task agent commits and reports at most 10 lines: done or blocked, deviations, interface differences.
- The orchestrator appends that report to the scratch dir's `progress.md`. It never edits plan files.
- If a deviation changes an interface a later task consumes, stop and tell the user. Re-plan only the affected task files and re-seal.
- If the spec's `revision` is higher than the index's, or its `base` moved under `touches`, re-plan and re-seal those task files. Untouched tasks keep their files. Re-planning all is the fallback.
- Inline execution follows this rule. Finish a task. Write its progress entry. Read only the next task file.

**If Subagent-Driven chosen:** REQUIRED SUB-SKILL: subagent-driven-development. Fresh subagent per task and two-stage review. If not installed, execute inline per the task file steps.

**If Inline Execution chosen:** REQUIRED SUB-SKILL: executing-plans. If not installed, execute tasked steps inline with checkpoints between tasks.

## Next skill
Moved to references/plan-details.md.
