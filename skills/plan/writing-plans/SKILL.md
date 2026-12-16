---
name: writing-plans
description: Use when you have a spec or requirements for a multi-step task, before touching code. Produces a split plan (short index plus one self-contained file per task) that fits small context windows. Also audits the comments in every code block it drafts or revises, so the plan never ships comments that only make sense to the author.
compatibility: Requires work-queue and ai-path on PATH or via uvx. Run with uvx --from chewcw-work-queue@latest work-queue && uvx --from chewcw-ai-path@latest ai-path
---

# Writing Plans

## Overview
Moved to references/plan-details.md.

## Entry gate

- No spec path and no pasted requirements: ask "Which spec should I plan from? Give me the spec path or paste the requirements." Wait for the answer.
- `ai-path specs` gives the specs dir. Never guess a relative path.
- A missing named spec path stops the run. Name it. No paste fallback.
- A spec outside that dir is not a planning input. Say so, offer to copy it in, and copy only after user agreement.
- Do not search for specs, list spec dirs, or guess a candidate.
- With `work-queue`, run `work-queue verify 2>&1 | grep '^V3'`. If the spec's issue appears, stop and name it. Without it, skip and say so once.
- Before planning, run `spec-revalidate`. If missing, follow `spec-drift.md`. A spec with `base` behind HEAD over `touches` stops the run until the user answers. With no `base`, say so once and treat it as unverified.

**Context:** `git-worktrees` at execution time is the single source of truth for worktree placement. If missing, fall back to `.worktrees/<branch-name>` at the project root.

**Test scope:** this file decides what each test says, not which behaviours get a test, their level, or whether the suite catches bugs. `test-plan` runs before task files. If missing, answer its three questions in the index header: level per criterion, untestable criteria, mutation decision. Say once you did it inline.

**Save plans to:** `$(ai-path plans)/YYYY-MM-DD-HHMMSS-<feature-name>/`. Do NOT add `.ai/` to `.gitignore`: the user decides whether to commit it.

```
00-index.md      goal, constraints, conventions, task table (max ~100 lines)
01-<task>.md     one self-contained file per task, in execution order
02-<task>.md
SEAL.sha256      integrity seal (written last)
```

`progress.md` is not here. Status lives in the plan's scratch dir (see Index template, Conventions): `$(ai-path sdd --name <plan-name>)/progress.md`, falling back to `.ai/sdd/<plan-name>/progress.md` where neither `ai-path` nor `uvx` is available. Never write it into the plan directory: that dir is the sealed artefact.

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

Prefix each `work-queue` command with uvx unless it is on PATH. `work-queue docs` prints labels, gates and drift rules.

**Before writing**, if you work an issue:

```bash
work-queue claim --stage agent:plan --issue <n>
```

`claim` prints the spec path. Read the spec, not the issue thread. If it exits 1 the item belongs to another runner: stop.

**After sealing**, archive an old plan for this issue, then name the new plan in the claim, then move the rung.

1. Find plan directories under `$(ai-path plans)`. Skip `archive/`.
2. Match `issue: <n>` in each `00-index.md` frontmatter.
3. Exclude the plan directory you just sealed.
4. Move each match to `$(ai-path plans)/archive/<old directory name>`.
5. If the archive target exists, stop and report it. Do not overwrite.
6. Edit no file and delete no file in the old plan.
7. If no match, archive nothing. Continue.

```bash
work-queue record --issue <n> --artefact "$(ai-path plans)/<dir>/00-index.md"
work-queue move --issue <n> --to agent:build \
  --plan "$(ai-path plans)/<dir>/00-index.md"
```

`record` writes the `- artefact:` line with the repo relative path, even when `ai-path` prints an absolute one. `move` verifies the seal, so a plan edited after sealing cannot reach `agent:build`.

Moved to references/plan-details.md.

## When the artefact is gone
Moved to references/plan-details.md. Run `work-queue recover-spec --issue <n> --write` first. Read the file's frontmatter. Continue only on `status: ready` with `gate: passed`. On `status: draft`, move the issue to `agent:spec` and stop. A recovered spec needs `spec-revalidate` before the first task file.

## Index template (`00-index.md`)
Moved to references/plan-details.md.
```markdown
> **For agentic workers:** REQUIRED SUB-SKILL: Use subagent-driven-development (recommended) or executing-plans. Load this index and ONE task file at a time. Never edit plan files during execution; record status in the scratch dir's `progress.md` (`ai-path sdd --name <plan-name>`, where `<plan-name>` is this plan's directory name; fallback `.ai/sdd/<plan-name>/progress.md`), never in this plan directory.
```

## Conventions
- The plan's scratch directory is `$(ai-path sdd --name <plan-name>)`. Write briefs, reports, streams, the `progress.md` ledger, and review packages there. Use `/tmp` for screenshots and throwaway probes only. Never write execution state into the plan directory.
- Run every command from the worktree root. Never name that root by an absolute checkout path. A command that changes to the root starts with `cd "$(git rev-parse --show-toplevel)"`.
[Naming, patterns, test framework, error handling, commit style. Stated here once. Task files never repeat them.]

## No Placeholders
Moved to references/plan-details.md.

## Task file template (`NN-<name>.md`)
Moved to references/plan-details.md.

## Code blocks (when the plan has any)
Moved to references/plan-details.md.

## Self-Review

After writing the complete plan, check it against the spec yourself. No subagent dispatch.

Moved to references/plan-details.md. Items 1 to 13 are there.

14. **Command runs:** A run step whose expected output states the current repo state is current-state. Run each before sealing and match its output to the expected output. On a mismatch, fix the command or the expected output in the plan file. Rerun the fixed command. Seal only after a clean rerun. A later-class command runs only after this plan's edits. Write `Later-class:` in that step. A commit step is later-class. Do not run a later-class command at plan time. Give its step one basis line: a run of the same command shape on an existing target, or why no existing target can serve. A command with no basis line fails this review. Keep each expected output to a stable part when full output varies: an exit code, a count, or a named substring. Never drop an expected output to pass this item. A code block with target code joins this item only when its step tells the reader to run it.

Fix issues inline and move on. When clean, seal the plan.

## Plan Integrity Seal (stale-context guard)

**Seal (after Self-Review passes, before presenting):**
```bash
cd "$(ai-path plans)/<dir>" && sha256sum [0-9][0-9]-*.md > SEAL.sha256
```
(macOS: `shasum -a 256`.) Item 14 must pass before this seal. Tell the user: "Review and edit the files directly. I will check them from disk before executing." Any later edit to a plan file requires re-sealing with the same command.

**Check (before any execution):**
```bash
cd "$(ai-path plans)/<dir>" && sha256sum -c SEAL.sha256
```
The shell reads the files, so verification does not load task files into context. If all lines say `OK`, proceed. If any say `FAILED`:
1. Discard any in-memory copy of those files. Read only the failed files from disk.
2. Run a scoped re-review of those files: placeholder scan, interface consistency with neighbors, comment audit on touched code blocks, size caps.
3. Present defects as one batched question. Do not change the user's edits without approval.
4. Re-seal, then proceed.

If `SEAL.sha256` is missing, read the plan, run full Self-Review, seal it, then proceed. Never write or overwrite a plan file from memory.

Moved to references/plan-details.md.

## Output Clarity
Moved to references/plan-details.md.

## Execution Handoff

Run the seal check first, then move the issue to `agent:build` if it has one (see Queue). Then offer:

**"Plan complete and saved to `$(ai-path plans)/<dir>/`. Two execution options:**

**1. Subagent-Driven (recommended)**: fresh subagent per task, review between tasks.

**2. Inline Execution**: execute in this session with executing-plans, checkpoints between tasks.

**Which approach?"**

**Executor contract (both options):**
- Claim the issue at `agent:build` before Task 1 when `issue:` is non-zero. Both options claim. Each execution skill states its exact claim form.
- The orchestrator loads only `00-index.md` and the scratch dir's `progress.md` (`$(ai-path sdd --name <plan-name>)/progress.md`). It never loads all task files at once.
- Each task gets fresh context: index (Global Constraints, Conventions) plus that one task file.
- A task agent commits and reports at most 10 lines: done or blocked, deviations, interface differences.
- The orchestrator appends that report to the scratch dir's `progress.md`. It does not edit plan files. It never creates `progress.md` in the plan directory.
- If a deviation changes an interface a later task consumes, stop and tell the user. Re-plan only the affected task files and re-seal.
- If the spec's `revision` is higher than the index's, or its `base` moved under `touches`, the affected task files are stale. Re-plan and re-seal them. Untouched tasks keep their files. Re-planning all is the fallback.
- Inline execution follows this rule. Finish a task, write its progress entry, then treat the next task as fresh and read only its file.

**If Subagent-Driven chosen:** REQUIRED SUB-SKILL: subagent-driven-development. Fresh subagent per task and two-stage review. If not installed, execute inline per the task file steps.

**If Inline Execution chosen:** REQUIRED SUB-SKILL: executing-plans. If not installed, execute tasked steps inline with checkpoints between tasks.

## Next skill
Moved to references/plan-details.md.
