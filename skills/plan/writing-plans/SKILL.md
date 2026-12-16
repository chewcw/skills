---
name: writing-plans
description: Use when you have a spec or requirements for a multi-step task, before touching code. Produces a split plan (short index plus one self-contained file per task) that fits small context windows. Also audits the comments in every code block it drafts or revises, so the plan never ships comments that only make sense to the author.
compatibility: Requires work-queue and ai-path on PATH or via uvx. Run with uvx --from chewcw-work-queue@latest work-queue && uvx --from chewcw-ai-path@latest ai-path
---

# Writing Plans

## Overview

Write implementation plans for an engineer with zero context for this codebase.
The engineer has skill but does not know this toolset.
Test design is weak.
Follow DRY. Follow YAGNI. Follow TDD. Commit frequently.

**The plan must fit small context windows.** No agent reads the whole plan. The executor loads the index plus one task file at a time. Split the plan into small files. Then each task carries full code.

**Announce at start:** "I'm using the writing-plans skill to create the implementation plan."

## Entry gate

- If no spec file path or pasted requirements, stop and ask for a spec path.
- Run `ai-path specs` never guess from a relative path.
- A non-existent named spec path stops the run. Name the missing path.
- A named spec outside that directory is not a planning input. Offer to copy it after user agreement.
- If `work-queue` is available, run `work-queue verify 2>&1 | grep '^V3'`. If the spec's issue appears, stop and name it. Where `work-queue` is missing, skip once.
- Before any planning work, run the `spec-revalidate` skill. If unavailable, follow `spec-drift.md`. A spec whose base is behind HEAD over its touches stops the run until the user answers. If the spec carries no base, say once and treat it as unverified.

**Context:** Create worktree with `git-worktrees` skill, fallback to `.worktrees/<branch-name>`.

**Test scope:** this file decides what each test says. It does not decide which behaviours get a test, at what level, or whether the suite would notice a bug. That is `test-plan`. If not installed, answer the three questions by hand in the index header. The questions are the level per criterion, the criteria no test can reach, and the mutation decision.## Plan language

Before writing or revising the plan, find and read `$asd-ste100` if available. If unavailable, continue without it.

Apply Strict mode to requirements and procedures. Apply STE-flavored mode to explanatory prose.

Preserve facts, conditions, scope, certainty, technical names, and exact values. Keep code, commands, file paths, and verbatim quotations unchanged.

## Scope Check

If the spec covers multiple independent subsystems, it should have been broken into sub-project specs during Phase A and B of `grill-to-spec`. If it wasn't, suggest separate plans, one per subsystem. Each plan produces working, testable software on its own. Never commit the spec unless the user asks.

If the plan would need more than ~12 tasks, treat that as a scope signal and propose splitting it into separate plans.

## File Structure

Before defining tasks, map which files are created or modified and what each is responsible for. This locks in decomposition.

- Design units with clear boundaries and well-defined interfaces. One responsibility per file.
- Prefer smaller, focused files. Files that change together live together. Split by responsibility, not technical layer.
- In existing codebases, follow established patterns. Do not restructure unilaterally, but a split of an unwieldy file you must change is reasonable.

## Size Limits (hard caps, overriding Task Right-Sizing)

| File | Cap |
|------|-----|
| `00-index.md` | ~100 lines |
| Task file, `signatures` | ~80 lines, max 4 files touched |
| Task file, `tests-full` | ~150 lines, max 4 files touched |
| Task file, `full` | ~200 lines, max 4 files touched |

The split is what keeps each file small, so never meet a cap by removing detail the level requires. When a task file breaks a cap, split the task into two tasks. A task should be finishable in about 15-20 tool calls. Before saving, run `wc -l` on every plan file and fix any breach.

## Detail level

Moved to references/plan-details.md.
## Write each piece of code once

Moved to references/plan-details.md.

## Task Right-Sizing

Moved to references/plan-details.md.

## Queue

The queue is the `work-queue` command for claiming and moving plans. Essential commands:

- `work-queue claim --stage agent:plan --issue <n>` — claim the plan to work from
- `work-queue record --issue <n> --artefact "$(ai-path plans)/<dir>/00-index.md"` — record the artefact
- `work-queue move --issue <n> --to agent:build --plan "$(ai-path plans)/<dir>/00-index.md"` — move to build stage

Moved to references/plan-details.md.

## When the artefact is gone

`claim` prints the spec path it read. When that file is missing, restore it before planning.

1. Run `work-queue recover-spec --issue <n> --write`. It reads the newest marked spec comment, or the issue body.
2. Read the frontmatter of the file it wrote. `status: ready` with `gate: passed` continues this skill.
3. `status: draft` means the item is not plannable yet. Run `work-queue move --issue <n> --to agent:spec --reason "spec recovered as a draft"`, then stop.
4. Run the `spec-revalidate` skill before the first task file. A recovered spec carries the recovery commit as its `base`.

Do not release the claim and claim again. A repeat `work-queue claim --stage agent:plan --issue <n>` is a no-op that prints the same lines.

## Index template (`00-index.md`)

> **For agentic workers:** REQUIRED SUB-SKILL: Use subagent-driven-development (recommended) or executing-plans. Load this index and ONE task file at a time. Never edit plan files during execution. Record status in the scratch dir's `progress.md` (`ai-path sdd --name <plan-name>`, where `<plan-name>` is this plan's directory name. If unavailable `.ai/sdd/<plan-name>/progress.md`), never in this plan directory.

Moved to references/plan-details.md.

## Global Constraints
[Project-wide requirements from the spec, one line each, exact values verbatim. Every task includes these.]
[Bump kind per dev tool this plan changes: patch, minor, or major. Copy it from the spec. Never write the next version or the next tag in this plan.]

## Conventions
- The plan's scratch directory is `$(ai-path sdd --name <plan-name>)`. Write briefs, reports, streams, the `progress.md` ledger, and review packages there. Use `/tmp` for screenshots and throwaway probes only. Never write execution state into the plan directory.
- Run every command from the worktree root. Never name that root by an absolute checkout path. A command that changes to the root starts with `cd "$(git rev-parse --show-toplevel)"`.
[Naming, patterns, test framework, error handling, commit style. Stated here once. Task files never repeat them.]


`$(ai-path sdd --name <plan-name>)/progress.md.`
## Tasks

Moved to references/plan-details.md.

## Task file template (`NN-<name>.md`)

Moved to references/plan-details.md.

## Code blocks (when the plan has any)

Moved to references/plan-details.md.

## No Placeholders

Failures:
- "TBD", "TODO", "implement later", "fill in details"
- "Add appropriate error handling", "add validation", "handle edge cases" (name cases, display code)
- "Write tests for the above" without test code or case list
- "Similar to Task N": display code or diff
- Steps with no signature, behavior, or command
- Undefined types, functions, or methods

## Self-Review

Moved to references/plan-details.md.

14. **Command runs:** A current-state command's output must state the repo state. Run each before sealing. On mismatch fix and rerun once. Later-class commands run only after plan edits. A commit step is later-class. Do not run later-class at plan time. Give the step one basis line: a run of the same command shape on an existing target, or state why none exists. A command with no basis line fails this review. Keep each expected output to a stable part—exit code, count, or named substring. Never drop an expected output to pass this item. A code block with target code joins this item only when its step invokes it. When clean, seal the plan.

## Plan Integrity Seal (stale-context guard)

**Seal (after Self-Review passes, before presenting):**
```bash
cd "$(ai-path plans)/<dir>" && sha256sum [0-9][0-9]-*.md > SEAL.sha256
```
(macOS: `shasum -a 256`.)

**Check (before any execution):**
```bash
cd "$(ai-path plans)/<dir>" && sha256sum -c SEAL.sha256
```
The shell reads the files, so verification does not load task files into context. If all lines say `OK`, proceed.

Moved to references/plan-details.md.

## Output Clarity

Follow `output-clarity.md`. The index is the 30-second summary. Each task file reads in under 2 minutes. Apply the new-engineer test: could a competent developer who has never seen this codebase execute the task without asking questions?

## Execution Handoff

Run seal check first, then move the issue to agent:build. Two execution options:

**1. Subagent-Driven (recommended)**: fresh subagent per task, review between tasks.

**2. Inline Execution**: execute in this session with checkpoints between tasks.

**Which approach?**
`$(ai-path sdd --name <plan-name>)/progress.md.`
## Next skill

- If the user chooses Subagent-Driven execution: `subagent-driven-development` - pass the path.
- If the user chooses Inline Execution: `executing-plans` - pass the path.
- If the user stops at the plan: no next skill. Execution Handoff above
