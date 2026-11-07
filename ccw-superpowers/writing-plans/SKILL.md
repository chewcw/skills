---
name: writing-plans
description: Use when you have a spec or requirements for a multi-step task, before touching code. Produces a split plan (short index plus one self-contained file per task) that fits small context windows. Also audits the comments in every code block it drafts or revises, so the plan never ships comments that only make sense to the author.
---

# Writing Plans

## Overview

Write implementation plans for an engineer who has zero context for our codebase. Skilled developer, unfamiliar toolset, shaky test design. DRY. YAGNI. TDD. Frequent commits.

**The plan must fit small context windows.** No agent may need the whole plan in context. The executor loads the index plus one task file at a time. Every rule below serves that.

**Announce at start:** "I'm using the writing-plans skill to create the implementation plan."

**Context:** If working in an isolated worktree, it should have been created via the `ccw-superpowers:using-git-worktrees` skill at execution time.

**Save plans to a directory:** `docs/ccw-superpowers/plans/YYYY-MM-DD-<feature-name>/`
(User preferences for plan location override this default.)

```
00-index.md      goal, constraints, conventions, task table (max ~100 lines)
01-<task>.md     one self-contained file per task, in execution order
02-<task>.md
SEAL.sha256      integrity seal (written last)
progress.md      written by the executor, never by the planner
```

## Plan language

Before writing or revising the plan, find and read `$asd-ste100` if available. If unavailable, continue without it.

Apply Strict mode to requirements and procedures. Apply STE-flavored mode to explanatory prose.

Preserve facts, conditions, scope, certainty, technical names, and exact values. Keep code, commands, file paths, and verbatim quotations unchanged.

## Scope Check

If the spec covers multiple independent subsystems, it should have been broken into sub-project specs during brainstorming. If it wasn't, suggest separate plans, one per subsystem. Each plan produces working, testable software on its own. Never commit the spec unless the user asks.

If the plan would need more than ~12 tasks, treat that as a scope signal and propose splitting it into separate plans.

## File Structure

Before defining tasks, map which files are created or modified and what each is responsible for. This locks in decomposition.

- Design units with clear boundaries and well-defined interfaces. One responsibility per file.
- Prefer smaller, focused files. Files that change together live together. Split by responsibility, not technical layer.
- In existing codebases, follow established patterns. Do not restructure unilaterally, but a split of an unwieldy file you must modify is reasonable.

## Size Limits (hard caps; they override Task Right-Sizing)

| File | Cap |
|------|-----|
| `00-index.md` | ~100 lines |
| Task file, `signatures` detail | ~80 lines, max 4 files touched |
| Task file, `full` detail | ~150 lines, max 4 files touched |

A task should be finishable in about 15-20 tool calls. When a task breaks a cap, split it. Before saving, run `wc -l` on every plan file and fix any breach.

## Detail level

Choose one level per plan and record it in the index header. Default: `signatures`.

- **`signatures`** (default): say *what* and *where*. The executor sees the real code and writes the implementation.
- **`full`**: complete code in every step. Use only when the user asks for it or the executor is a weak model that drifts without it.

In `signatures` mode a task contains:
- Exact file paths (create or modify) and the symbols touched.
- Signatures and types that other tasks consume or produce.
- Behavior in 2-5 bullets, including edge cases and error conditions.
- Tests as a list of case names, each with the input and the asserted result. No full test bodies.
- References to existing code by path and symbol. Never paste existing code.
- Code only for non-obvious logic: a tricky algorithm, exact regex, schema, or config. Show it as a labeled block.
- No imports, boilerplate, or obvious steps.

## Task Right-Sizing

A task is the smallest unit that carries its own test cycle and is worth a fresh reviewer's gate. Fold setup, configuration, scaffolding, and documentation into the task whose deliverable needs them. Split only where a reviewer could meaningfully reject one task while approving its neighbor, or where a Size Limit is exceeded. Each task ends with an independently testable deliverable.

## Index template (`00-index.md`)

```markdown
# [Feature Name] Implementation Plan

**Summary (30 seconds):** [what this builds, the approach, the key constraints]

> **For agentic workers:** REQUIRED SUB-SKILL: Use ccw-superpowers:subagent-driven-development (recommended) or ccw-superpowers:executing-plans. Load this index and ONE task file at a time. Never edit plan files during execution; record status in `progress.md`.

**Goal:** [one sentence]
**Architecture:** [2-3 sentences]
**Tech Stack:** [key technologies]
**Detail level:** signatures | full

## Global Constraints
[Project-wide requirements from the spec, one line each, exact values verbatim. Every task includes these.]

## Conventions
[Naming, patterns, test framework, error handling, commit style. Stated here once. Task files never repeat them.]

## Tasks
| # | File | Deliverable | Depends on |
|---|------|-------------|------------|
| 1 | 01-<name>.md | [one line] | none |
```

The task table has no status column. Status lives in `progress.md`, so plan files stay unchanged during execution and the seal stays valid.

## Task file template (`NN-<name>.md`)

A task file must be executable by an agent that has read only `00-index.md` and that file.

````markdown
# Task N: [Component Name]

**Depends on:** [task numbers]
**Files:**
- Create: `exact/path/file.py`
- Modify: `exact/path/existing.py` (`symbol_name`)
- Test: `tests/exact/path/test_file.py`

**Interfaces** (copied here; do not point at other task files):
- Consumes: [exact signatures from earlier tasks]
- Produces: [exact names, parameter and return types that later tasks rely on]

**Behavior:**
- [2-5 bullets, including edge cases]

**Steps:**
- [ ] Write tests: [case name: input -> asserted result] (list)
- [ ] Run `<command>`; expect FAIL ([reason])
- [ ] Implement [what, in which symbols]
- [ ] Run `<command>`; expect PASS
- [ ] Commit: `<type>: <what changed and why>`

**Non-goals:** [what this task must not do]
````

Checkboxes show the steps; the executor tracks real status in `progress.md`.

## Code blocks (when the plan has any)

- Every code block that represents source from a target-project file starts with the file path in a language-native comment (`# path/to/file.ext`, `-- path/to/file.sql`, `<!-- path -->`). Do not add a fabricated path to generic commands, diagrams, logs, output, JSON payloads, or documentation examples.
- When changing existing source, use a fenced `diff` block (file label first, then `-`, `+`, and a leading space for context) whenever a clear before/after view is possible. Use a normal block for new files or changes too large to diff.
- Run the comment audit in `comment-audit.md` on every code block as you write or revise it, never in a batch at the end. Short form of the test: could a human with only this repository, no chat history and no external docs, fully understand each comment and each `git commit -m` line? If no, fix it now.

## No Placeholders

These are plan failures:
- "TBD", "TODO", "implement later", "fill in details".
- "Add appropriate error handling", "add validation", "handle edge cases" (name the cases and the expected behavior).
- "Write tests for the above" without a case list (in `full` mode: without test code).
- "Similar to Task N". Restate what this task needs; the executor may read it alone.
- Steps with no signature, behavior, or command (in `full` mode: no code).
- References to types, functions, or methods not defined in any task.

## Self-Review

After writing the complete plan, check it against the spec yourself. No subagent dispatch.

1. **Spec coverage:** every requirement maps to a task. List gaps and add tasks.
2. **Placeholder scan:** apply "No Placeholders".
3. **Type consistency:** names and signatures in later tasks match earlier ones (`clearLayers()` in Task 3 and `clearFullLayers()` in Task 7 is a bug). Check each task's Interfaces block.
4. **Code-block labels:** labeled source blocks, `diff` views where possible, generic blocks unlabeled.
5. **Self-contained naming:** no approach letters ("Option A"), no project-reserved terms reused for sequencing, spec's exact terms throughout.
6. **Comment context:** re-read every comment in every code block against the audit test.
7. **Size:** `wc -l` every file against Size Limits. No pasted code that already exists in the repo. No task file that needs another task file to make sense.

Fix issues inline and move on. When clean, seal the plan.

## Plan Integrity Seal (stale-context guard)

Blocks this failure: the user edits plan files on disk after you save them, your session still holds the old copy, and you or an executor overwrite or run the old version. The disk is the source of truth.

**Seal (after Self-Review passes, before presenting):**
```bash
cd docs/ccw-superpowers/plans/<dir> && sha256sum [0-9][0-9]-*.md > SEAL.sha256
```
(macOS: `shasum -a 256`.) Tell the user: "Review and edit the files directly; I will verify them from disk before executing." Any later edit to a plan file requires re-sealing with the same command.

**Verify (before any execution):**
```bash
cd docs/ccw-superpowers/plans/<dir> && sha256sum -c SEAL.sha256
```
The shell reads the files, so verification does not load task files into context. If all lines say `OK`, proceed. If any say `FAILED`:
1. Discard any in-memory copy of those files. Read only the failed files from disk.
2. Run a scoped re-review of those files: placeholder scan, interface consistency with neighbors, comment audit on touched code blocks, size caps.
3. Present defects as one batched question. Do not change the user's edits without approval.
4. Re-seal, then proceed.

If `SEAL.sha256` is missing (old or hand-made plan), read the plan, run full Self-Review, seal it, then proceed. Never write or overwrite a plan file from memory.

## Output Clarity

Follow `output-clarity.md`. The index is the 30-second summary. Each task file reads in under 2 minutes. Apply the new-engineer test: could a competent developer who has never seen this codebase execute the task without asking questions?

## Execution Handoff

Run Verify from the seal section first. Then offer:

**"Plan complete and saved to `docs/ccw-superpowers/plans/<dir>/`. Two execution options:**

**1. Subagent-Driven (recommended)**: fresh subagent per task, review between tasks.

**2. Inline Execution**: execute in this session with executing-plans, checkpoints between tasks.

**Which approach?"**

**Executor contract (both options):**
- The orchestrator loads only `00-index.md` and `progress.md`. It never loads all task files into one context.
- Each task runs with fresh context: index (Global Constraints and Conventions) plus that one task file.
- On finishing, the task agent commits and returns a report of at most 10 lines: done or blocked, deviations from the plan, and any interface that differs from what the task file declared.
- The orchestrator appends that report to `progress.md`. It does not edit plan files.
- If a deviation changes an interface a later task consumes, the orchestrator stops, tells the user, and re-plans only the affected task files, then re-seals.
- Inline execution follows the same rule: finish a task, write its progress entry, then treat the next task as fresh and re-read only the next task file.

**If Subagent-Driven chosen:** REQUIRED SUB-SKILL: ccw-superpowers:subagent-driven-development. Fresh subagent per task and two-stage review.

**If Inline Execution chosen:** REQUIRED SUB-SKILL: ccw-superpowers:executing-plans.
