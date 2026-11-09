---
name: writing-plans
description: Use when you have a spec or requirements for a multi-step task, before touching code. Produces a split plan (short index plus one self-contained file per task) that fits small context windows. Also audits the comments in every code block it drafts or revises, so the plan never ships comments that only make sense to the author.
---

# Writing Plans

## Overview

Write implementation plans for an engineer with zero context for this codebase.
The engineer has skill but does not know this toolset.
Test design is weak.
Follow DRY. Follow YAGNI. Follow TDD. Commit frequently.

**The plan must fit small context windows.** No agent reads the whole plan. The executor loads the index plus one task file at a time. Split the plan into small files. Then each task carries full code.

**Announce at start:** "I'm using the writing-plans skill to create the implementation plan."

**Context:** If you work in an isolated worktree, create it with the `ccw-superpowers:using-git-worktrees` skill at execution time.

**Save plans to a directory:** `.ai/plans/YYYY-MM-DD-<feature-name>/`
(Do NOT add `.ai/` to `.gitignore` — the user decides whether to commit it.)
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

If the spec covers multiple independent subsystems, brainstorming should have split it into sub-project specs.
If brainstorming did not split it, suggest separate plans. Use one plan per subsystem.
Each plan produces working, testable software on its own.
Never commit the spec unless the user asks.

If the plan needs more than ~12 tasks, treat that as a scope signal. Propose separate plans.

## File Structure

Before you define tasks, map which files each task creates or changes. State what each file does. This sets the breakdown.

- Give each unit clear boundaries and a defined interface. Give each file one responsibility.
- Prefer smaller, focused files. Files that change together live together. Split files by responsibility. Do not split by technical layer.
- In existing codebases, follow established patterns. Do not restructure code on your own. You may split an unwieldy file that you must change.

## Size Limits (hard caps that override Task Right-Sizing)

| File | Cap |
|------|-----|
| `00-index.md` | ~100 lines |
| Task file | ~200 lines, max 4 files touched |

The split keeps each file small. Never meet a cap by removing code. When a task file breaks a cap, split the task into two tasks. A task should take about 15-20 tool calls. Before you save, run `wc -l` on every plan file. Fix any breach.

## Detail level

Choose one level per plan. Record it in the index header. Default: `full`.

- **`full`** (default): Give complete, ready-to-use code in every code step. Include full test bodies. Include full implementation. Give exact commands with expected output. The implementer designs nothing.
- **`signatures`** (opt-in, only when the user asks for a lean plan): Give paths, signatures, behavior bullets, and test case lists. Include code only for non-obvious logic.

## Write each piece of code once

You may include full code. Do not repeat code.

- **One home per piece of code.** Code stays in the task that creates it. No other step or task file reprints it.
- **Later tasks that change it show a `diff`.** Do not show the whole file again.
- **Later tasks that use it get the signature.** They do not get the body. Put the signature in the Interfaces block under Consumes. Copy it from the producing task. This keeps the file self-contained.
- **Never paste existing repository code.** Reference it by path and symbol. Show only the lines you change as a `diff`.
- **Within one task file**, show each snippet once. Do not show the same snippet in the test step, the implementation step, and the summary.
- **Create shared fixtures, helpers, and types in the first task that needs them.** Name them in Interfaces in later tasks.

## Task Right-Sizing

A task is the smallest unit with its own test cycle. It is worth a fresh reviewer check.
Add setup, configuration, scaffolding, and documentation to the task that needs them.
Split tasks only where a reviewer can reject one task and approve its neighbor. Split also where a task breaks a Size Limit.
Each task ends with a deliverable you can test on its own.

## Index template (`00-index.md`)

```markdown
# [Feature Name] Implementation Plan

**Summary (30 seconds):** [what this builds, the approach, the key constraints]

> **For agentic workers:** REQUIRED SUB-SKILL: Use ccw-superpowers:subagent-driven-development (recommended) or ccw-superpowers:executing-plans. Load this index and ONE task file at a time. Never edit plan files during execution; record status in `progress.md`.

**Goal:** [one sentence]
**Architecture:** [2-3 sentences]
**Tech Stack:** [key technologies]
**Detail level:** full | signatures

## Global Constraints
[Project-wide requirements from the spec, one line each, exact values verbatim. Every task includes these.]

## Conventions
[Naming, patterns, test framework, error handling, commit style. Stated here once. Task files never repeat them.]

## Tasks
| # | File | Deliverable | Depends on |
|---|------|-------------|------------|
| 1 | 01-<name>.md | [one line] | none |
```

The task table has no status column. Record status in `progress.md`. Plan files stay unchanged during execution. This keeps the seal valid.

## Task file template (`NN-<name>.md`)

A task file must be executable by an agent that has read only `00-index.md` and that file.

````markdown
# Task N: [Component Name]

**Depends on:** [task numbers]

**Files:**
- Create: `exact/path/to/file.py`
- Change: `exact/path/to/existing.py:123-145`
- Test: `tests/exact/path/to/test.py`

**Interfaces** (signatures copied here; do not point at other task files):
- Consumes: [exact signatures from earlier tasks]
- Produces: [exact names, parameter and return types that later tasks rely on]

- [ ] **Step 1: Write the failing test**

```python
# tests/path/test_file.py
def test_specific_behavior():
    result = function(input)
    assert result == expected
```

- [ ] **Step 2: Run test to check it fails**

Run: `pytest tests/path/test_file.py::test_specific_behavior -v`
Expected: FAIL with "function not defined"

- [ ] **Step 3: Write minimal implementation**

```python
# src/path/file.py
def function(input):
    return expected
```

- [ ] **Step 4: Run test to check it passes**

Run: `pytest tests/path/test_file.py::test_specific_behavior -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add tests/path/test_file.py src/path/file.py
git commit -m "feat: add specific feature"
```

**Non-goals:** [what this task must not do]
````

Steps are one action each (2-5 minutes). Checkboxes list the steps. The executor tracks real status in `progress.md`. In `signatures` mode, replace the code blocks with behavior bullets and a test case list.

## Code blocks (when the plan has any)

- Every source code block from a target-project file starts with the file path. Use a language-native comment for the path (`# path/to/file.ext`, `-- path/to/file.sql`, `<!-- path -->`). Do not add a fabricated path to generic commands, diagrams, logs, output, JSON payloads, or documentation examples.
- When you change existing source, use a fenced `diff` block if a clear before/after view is possible. Put the file label first. Use `-`, `+`, and a leading space for context. Use a normal block for new files. Use a normal block for changes too large to diff.
- Run the comment audit in `comment-audit.md` on every code block. Run it as you write or revise the block. Never run it in a batch at the end. Short form of the test: could a human with only this repository, no chat history and no external docs, understand each comment and each `git commit -m` line? If the answer is no, fix the comment now.

## No Placeholders

These are plan failures:
- "TBD", "TODO", "implement later", "fill in details".
- "Add appropriate error handling", "add validation", "handle edge cases" (name the cases and show the code).
- "Write tests for the above" without the test code.
- "Similar to Task N". The implementer may read task files out of order. Show the code this task needs, or in a later task that only changes earlier code, show a `diff`.
- Steps that describe what to do without showing how (code blocks required for code steps).
- References to types, functions, or methods not defined in any task.

Duplicated code is also a plan failure. See "Write each piece of code once".

## Self-Review

After writing the complete plan, check it against the spec yourself. Do not dispatch subagents.

1. **Spec coverage:** every requirement maps to a task. List gaps and add tasks.
2. **Placeholder scan:** apply "No Placeholders".
3. **Type consistency:** names and signatures in later tasks match earlier ones (`clearLayers()` in Task 3 and `clearFullLayers()` in Task 7 is a bug). Check each task's Interfaces block.
4. **Code-block labels:** labeled source blocks, `diff` views where possible, generic blocks unlabeled.
5. **Self-contained naming:** no approach letters ("Option A"), no project-reserved terms reused for sequencing, spec's exact terms throughout.
6. **Comment context:** re-read every comment in every code block against the audit test.
7. **Size and duplication:** Run `wc -l` on every file. Check results against Size Limits. Search for any snippet that appears twice. Keep one copy. Change later uses to a `diff` or an Interfaces signature. Do not paste code that already exists in the repo. Each task file must make sense on its own.

Fix issues inline. Then move on. When the plan is clean, seal it.

## Plan Integrity Seal (stale-context guard)

This seal blocks one failure. The user edits plan files on disk after you save them. Your session still holds the old copy. You or an executor can overwrite or run the old version. The disk is the source of truth.

**Seal (after Self-Review passes, before presenting):**
```bash
cd .ai/plans/<dir> && sha256sum [0-9][0-9]-*.md > SEAL.sha256
```
(macOS: `shasum -a 256`.) Tell the user: "Review and edit the files directly; I will verify them from disk before executing." Any later edit to a plan file requires re-sealing with the same command.

**Check (before any execution):**
```bash
cd .ai/plans/<dir> && sha256sum -c SEAL.sha256
```
The shell reads the files. So this check does not load task files into context. If all lines say `OK`, proceed. If any say `FAILED`:
1. Discard any in-memory copy of those files. Read only the failed files from disk.
2. Run a scoped re-check of those files. Check placeholders, interface consistency with neighbors, comment audits on touched code blocks, and size caps.
3. Present defects as one batched question. Do not change the user's edits without approval.
4. Re-seal. Then proceed.

If `SEAL.sha256` is missing, the plan is old or hand-made. Read the plan. Run full Self-Review. Seal it. Then proceed. Never write or overwrite a plan file from memory.

## Output Clarity

Follow `output-clarity.md`. The index is the 30-second summary. Each task file reads in under 2 minutes. Apply the new-engineer test: could a competent developer who has never seen this codebase execute the task without asking questions?

## Execution Handoff

Run Check from the seal section first. Then offer:

**"Plan complete and saved to `.ai/plans/<dir>/`. Two execution options:**

**1. Subagent-Driven (recommended)**: fresh subagent per task, review between tasks.

**2. Inline Execution**: execute in this session with executing-plans, checkpoints between tasks.

**Which approach?"**

**Executor contract (both options):**
- The orchestrator loads only `00-index.md` and `progress.md`. It never loads all task files into one context.
- Each task runs with fresh context: index (Global Constraints and Conventions) plus that one task file.
- On finishing, the task agent commits. It returns a report of at most 10 lines. Report done or blocked status. Report deviations from the plan. Report any interface that differs from what the task file states.
- The orchestrator appends that report to `progress.md`. It does not edit plan files.
- If a deviation changes an interface a later task consumes, the orchestrator stops. It tells the user. It re-plans only the affected task files. Then it re-seals.
- Inline execution follows the same rule. Finish a task. Write its progress entry. Then treat the next task as fresh. Re-read only the next task file.

**If you choose Subagent-Driven:** REQUIRED SUB-SKILL: ccw-superpowers:subagent-driven-development. Use a fresh subagent per task with two-stage review.

**If you choose Inline Execution:** REQUIRED SUB-SKILL: ccw-superpowers:executing-plans.
