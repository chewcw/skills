---
name: writing-plans
description: Use when you have a spec or requirements for a multi-step task, before touching code. Produces a split plan (short index plus one self-contained file per task) that fits small context windows. Also audits the comments in every code block it drafts or revises, so the plan never ships comments that only make sense to the author.
compatibility: Requires work-queue and ai-path on PATH or via uvx. Run with uvx --from chewcw-work-queue@latest work-queue && uvx --from chewcw-ai-path@latest ai-path
---

# Writing Plans

## Defaults

Every question here names one default, marked `[default]` on one option.
Silence takes it. So does a run with no human present.
Say which default you took, and why, in one line.
A gate that decides whether work proceeds defaults to no.
A default never publishes, deletes, tags, merges, or rewrites shared history.

## Overview

Write implementation plans for an engineer with zero context for this codebase.
The engineer has skill but does not know this toolset.
Test design is weak.
Follow DRY. Follow YAGNI. Follow TDD. Commit frequently.

**The plan must fit small context windows.** No agent reads the whole plan. The executor loads the index plus one task file at a time. Split the plan into small files. Then each task carries full code.

**Announce at start:** "I'm using the writing-plans skill to create the implementation plan."

## Entry gate

- If the chat has no spec file path and no pasted requirements, stop and ask: "Which spec should I plan from? Give me the spec path or paste the requirements." Do not move on until you get it.
- Resolve the specs directory by running `ai-path specs`. Never guess it from a relative path.
- A named spec path that does not exist stops the run. Name the missing path and stop. Do not fall back to a paste.
- A named spec outside that directory is not a planning input yet. Say so in one line and offer to copy it in. Copy only after the user agrees, then plan from the copy.
- Do not search the repo for specs. Do not list spec dirs. Do not guess a candidate.
- When `work-queue` is available, run `work-queue verify 2>&1 | grep '^V3'`. If the spec's issue appears, stop and name it. Where `work-queue` is missing, skip that line and say so once.
- Before any planning work, run the `spec-revalidate` skill. If that skill is not installed, follow `spec-drift.md`, which this skill ships. A spec whose `base` is behind HEAD over its `touches` stops the run until the user answers. If the spec carries no `base`, say so once and treat it as unverified.

**Context:** If you work in an isolated worktree, create it with the `git-worktrees` skill at execution time. That skill is the single source of truth for worktree placement. If that skill is not found, fallback to `.worktrees/<branch-name>` at the project root.

**Test scope:** this file decides what each test *says*. It does not decide which behaviours get a test, at what level, or whether the suite would notice a bug. That is `test-plan`, and it runs before the task files are drafted. If it is not installed, answer the same three questions by hand in the index header. The questions are the level per criterion, the criteria no test can reach, and the mutation decision. Say once that you did it inline.

**Save plans to a directory:** `$(ai-path plans)/YYYY-MM-DD-HHMMSS-<feature-name>/`
(Do NOT add `.ai/` to `.gitignore` — the user decides whether to commit it.)
(User preferences for plan location override this default.)

```
00-index.md      goal, constraints, conventions, task table (max ~100 lines)
01-<task>.md     one self-contained file per task, in execution order
02-<task>.md
SEAL.sha256      integrity seal (written last)
```

`progress.md` is not in this directory. Execution status lives in the plan's scratch dir (see Index template, Conventions): `$(ai-path sdd --name <plan-name>)/progress.md`, falling back to `.ai/sdd/<plan-name>/progress.md` where neither `ai-path` nor `uvx` is available. Never write it into the plan directory — that dir is the sealed artefact.

## Plan language

Before writing or revising the plan, find and read `$asd-ste100` if available. If unavailable, continue without it.

Apply Strict mode to requirements and procedures. Apply STE-flavored mode to explanatory prose.

Preserve facts, conditions, scope, certainty, technical names, and exact values. Keep code, commands, file paths, and verbatim quotations unchanged.

## Scope Check

If the spec covers multiple independent subsystems, it should have been broken into sub-project specs during Phase A and B of `grill-to-spec`. If it wasn't, suggest separate plans, one per subsystem. Each plan produces working, testable software on its own. Never commit the spec unless the user asks.

If the plan would need more than ~12 tasks, treat that as a scope signal and propose splitting it into separate plans.

## File Structure

Read the project glossary before you name tasks, files and tests. Run `ai-path get glossary --name GLOSSARY.md` and use its terms. Where neither `ai-path` nor `uvx` is available, use `docs/glossary/GLOSSARY.md` and say once that you fell back to it. If the glossary skill is not installed, read `docs/glossary/GLOSSARY.md` directly and continue. Do not write the glossary here.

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

Choose one level per plan and record it in the index header. Default: `tests-full`. A task may override the plan level in its header (`**Detail:** full`). Do that when the executor has drifted on that kind of work, or when the logic is risky.

| Level | Tests | Implementation | Use when |
|-------|-------|----------------|----------|
| `signatures` | Case list: name, input, asserted result | Signatures and behavior bullets | Strong executor, user wants a lean plan |
| `tests-full` (default) | Complete test code | Signatures and behavior bullets. Code only for non-obvious logic | Most plans. Tests are the executable spec, so drift is bounded |
| `full` | Complete test code | Complete code in every step | Weak executor, or the user asks for it |

In every level:
- Interfaces (exact names, parameter and return types) are always complete.
- Commands and expected output are always exact.
- Non-obvious logic (tricky algorithm, exact regex, SQL, schema, config) always gets code.
- Routine glue, CRUD, and wiring is described, not coded, unless the level is `full`.

## Write each piece of code once

Full code is allowed. Repeated code is not.

- **One home per piece of code.** Code lives in the task that creates it. No other step or task file reprints it.
- **Later tasks that change it display a `diff`**, not the whole file again.
- **Later tasks that use it get the signature**, not the body. Put it in the Interfaces block (Consumes), copied from the producing task so the file stays self-contained.
- **Existing repository code is never pasted.** Reference it by path and symbol, and display only the lines you change as a diff.
- **Within one task file**, do not display the same snippet in the test step, the implementation step, and again in a summary. Display each once.
- **Shared fixtures, helpers, and types** are created in the first task that needs them. Later tasks name them in Interfaces.

## Task Right-Sizing

A task is the smallest unit that carries its own test cycle and is worth a fresh reviewer's gate. Fold setup, configuration, scaffolding, and documentation into the task whose deliverable needs them. Split only where a reviewer could meaningfully reject one task while approving its neighbor, or where a Size Limit is exceeded. Each task ends with an independently testable deliverable.

- **List the blast radius before editing a shared helper.** A task changes a module or function that two or more other modules import. That task lists every affected call site as `path:line` in the task file, refreshed from disk at plan time. A reviewer rejects helper work whose sites are not enumerated.
- **Numbered test groups are picked at execution.** A task that appends a numbered test group checks the existing numbers first. It takes the next free numbers. A number in the task file stays provisional until that check passes.
- **Name consuming and display-only sites for a value-shape change.** A task changes the shape of a value that crosses a module boundary. Shape means type, unit, reference form, or path form. Absolute path versus repo-relative path is the settling example. The task Interfaces block lists every consuming site and every display-only site as `path:line`, refreshed from disk at plan time. A display-only site receives the value only to present it, such as printing, logging, relativizing, or formatting. The producer keeps the canonical shape. Each display-only site owns its presentation transform. A reviewer rejects a value-shape task whose site list is missing. Where the blast-radius rule also applies, one list satisfies both rules.

## Queue

The queue is the `work-queue` command. `claim` prints the artefact you are about to work from, and
`next:` names the skill to run after this one. Never apply a label by hand.

Run it with uvx first — no local install needed. Check it with
`uvx --from chewcw-work-queue@latest work-queue --version`:

    uvx --from chewcw-work-queue@latest work-queue docs

Commands in this skill display the bare name. Run each with the uvx prefix unless
`work-queue` is already on PATH. Install locally (`uv tool install
chewcw-work-queue@latest`) only when uvx is missing or the tool will run many times in
one job. The labels, gates and drift rules are printed by `work-queue docs`.

**Where the file goes.** The directory belongs to the `ai-path` command, not to you. Run it and
use what it prints:

    uvx --from chewcw-ai-path@latest ai-path plans

Run it with uvx first — no local install needed. Check it with
`uvx --from chewcw-ai-path@latest ai-path --version`:

    uvx --from chewcw-ai-path@latest ai-path plans

Use the bare `ai-path` if it is already on PATH. Install locally (`uv tool install
chewcw-ai-path@latest`) only when uvx is missing. Where neither `ai-path` nor `uvx`
is available, use `.ai/plans/` and say once that you fell back to it. The kinds are
`specs`, `plans`, `sdd`, `inbox`, `intent`, `retros`, `out-of-scope`, and `scratch`.
`ai-path docs` prints the whole map.

A plan usually belongs to an issue at `agent:plan`. That label is what makes it findable, and `verify` traces the plan back to the issue by the `issue:` field below.

**Before writing**, if you are working an issue:

```bash
work-queue claim --stage agent:plan --issue <n>
```

`claim` prints the spec path. Read the spec, not the issue thread. If it exits 1 the item belongs to another runner: stop.

**After sealing**, archive an old plan for this issue.
Then name the new plan in the claim, then move the rung.

1. Find plan directories under `$(ai-path plans)`. Skip the `archive/` directory.
2. Read the frontmatter in each `00-index.md`. Match `issue: <n>`.
3. Exclude the new plan directory that you just sealed.
4. Move each matched old directory to `$(ai-path plans)/archive/<old directory name>`.
5. If the archive target already exists, stop and report it. Do not overwrite it.
6. Edit no file in the old plan. Delete no file in the old plan.
7. If no old plan matches, archive nothing. Continue.

The archive sits outside the `*/00-index.md` lookup the queue uses.
The queue then reports the new plan.

```bash
work-queue record --issue <n> --artefact "$(ai-path plans)/<dir>/00-index.md"
work-queue move --issue <n> --to agent:build \
  --plan "$(ai-path plans)/<dir>/00-index.md"
```

The plan file exists by now, so the claim can name it. `record` writes the `- artefact:` line into the claim comment. It stores the repo relative path even when `ai-path` prints an absolute one, so the next `claim` reads the same value.

`move` verifies the seal itself, so a plan edited after sealing cannot reach `agent:build`. That is why the seal step is not optional.

## When the artefact is gone

`claim` prints the spec path it read. When that file is missing, restore it before planning.

1. Run `work-queue recover-spec --issue <n> --write`. It reads the newest marked spec comment, or the issue body.
2. Read the frontmatter of the file it wrote. `status: ready` with `gate: passed` continues this skill.
3. `status: draft` means the item is not plannable yet. Run `work-queue move --issue <n> --to agent:spec --reason "spec recovered as a draft"`, then stop.
4. Run the `spec-revalidate` skill before the first task file. A recovered spec carries the recovery commit as its `base`.

Do not release the claim and claim again. A repeat `work-queue claim --stage agent:plan --issue <n>` is a no-op that prints the same lines.

## Index template (`00-index.md`)

```markdown
---
issue: <n>
spec: <path>@<rev>
intent: <slug>@<rev>
base: <sha>
stage: plan
---

# [Feature Name] Implementation Plan

**Summary (30 seconds):** [what this builds, the approach, the key constraints]

> **For agentic workers:** REQUIRED SUB-SKILL: Use subagent-driven-development (recommended) or executing-plans. Load this index and ONE task file at a time. Never edit plan files during execution; record status in the scratch dir's `progress.md` (`ai-path sdd --name <plan-name>`, where `<plan-name>` is this plan's directory name; fallback `.ai/sdd/<plan-name>/progress.md`), never in this plan directory.

**Goal:** [one sentence]
**Architecture:** [2-3 sentences]
**Tech Stack:** [key technologies]
**Detail level:** tests-full | full | signatures
**Test plan:** [`test-plan`] — [level per criterion, criteria no test can reach, mutation decision]
**Decisions:** [ADR ids that govern this plan, or `none`]
**Spec:** [<spec topic>]

## Global Constraints
[Project-wide requirements from the spec, one line each, exact values verbatim. Every task includes these.]
[Bump kind per dev tool this plan changes: patch, minor, or major. Copy it from the spec. Never write the next version or the next tag in this plan.]

## Conventions
- The plan's scratch directory is `$(ai-path sdd --name <plan-name>)`. Write briefs, reports, streams, the `progress.md` ledger, and review packages there. Use `/tmp` for screenshots and throwaway probes only. Never write execution state into the plan directory.
- Run every command from the worktree root. Never name that root by an absolute checkout path. A command that changes to the root starts with `cd "$(git rev-parse --show-toplevel)"`.
[Naming, patterns, test framework, error handling, commit style. Stated here once. Task files never repeat them.]

## Tasks
| # | File | Deliverable | Depends on |
|---|------|-------------|------------|
| 1 | 01-<name>.md | [one line] | none |
```

Omit the `spec:` field, the `base:` field and the `**Spec:**` line when the plan was written from pasted requirements and no spec file exists. `spec:` is the spec file and the revision it was planned from, and `base:` is the commit its task code blocks were written against. `**Spec:**` is the same spec's topic in words. Omit the `intent:` field when the work has no intent file. Copy `intent:` from the spec's intent field when the plan was written from a spec. Do not derive it.

The task table has no status column. Status lives in `$(ai-path sdd --name <plan-name>)/progress.md` (fallback `.ai/sdd/<plan-name>/progress.md`), so plan files stay unchanged during execution and the seal stays valid.

A plan that changes a dev tool carries the bump kind, not a number. One line per tool in
Global Constraints. A release task resolves the number at run time. It lists the tool tag
series, picks the next number above it, and stops if that tag already exists. It writes the
version file and the version assertions, runs the tool tests, commits, and tags.

## Task file template (`NN-<name>.md`)

A task file must be executable by an agent that has read only `00-index.md` and that file.

````markdown
# Task N: [Component Name]

**Depends on:** [task numbers]
**Detail:** [only if this task overrides the plan level]

**Files:**
- Create: `exact/path/to/file.py`
- Copy: `exact/path/to/file.md` — the brief holds it in full. Expect 122 lines, first line `# The drift check`, last line `- Never writes to the repo beyond the amendment in 6a.`
- Modify: `exact/path/to/existing.py:123-145`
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

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/path/test_file.py::test_specific_behavior -v`
Expected: FAIL with "function not defined"

- [ ] **Step 3: Write minimal implementation**

`tests-full` / `signatures`: signature plus 2-5 behavior bullets, with edge cases. Code only for non-obvious logic.
`full`: complete code.

```python
# src/path/file.py
def function(input):
    return expected
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/path/test_file.py::test_specific_behavior -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add tests/path/test_file.py src/path/file.py
git commit -m "feat: add specific feature"
```

**Non-goals:** [what this task must not do]
````

Steps are one action each (2-5 minutes). Checkboxes display the steps. The executor tracks real status in the scratch dir's `progress.md` (see Index template). In `signatures` mode, Step 1 is a case list instead of test code.

## Code blocks (when the plan has any)

- Never write an absolute checkout path in a command. The rule covers the index Conventions line and every task check step. Use the neutral `cd` form from the Conventions line when a command must start at the root. Or run the command with no `cd` from the worktree root.
- Every code block that represents source from a target-project file starts with the file path in a language-native comment (`# path/to/file.ext`, `-- path/to/file.sql`, `<!-- path -->`). Do not add a fabricated path to generic commands, diagrams, logs, output, JSON payloads, or documentation examples.
- When you change existing source, use a fenced `diff` block whenever a clear before/after view is possible. Put the file label first, then `-`, `+`, and a leading space for context. Use a normal block for new files, or for changes too large to diff.
- Run the comment audit in `comment-audit.md` on every code block as you write or revise it, never in a batch at the end. Short form of the test: could a human understand each comment and each `git commit -m` line? Assume that human has only this repository checked out. They have no chat history and no external docs. If no, fix it now.
- Never put a plan or spec identifier into a code block. Assertion numbers (`A5`), requirement IDs (`R3`), and task numbers mean something only to a reader holding the document that defines them. That document is not in the repository. Test titles, log lines, symbol names, and string literals state the behaviour instead: `it('keeps group detection in step with the declared flag')`, not `it('A5 keeps group detection in step with the declared flag')`. The number stays in the plan, where its table is.
- A task whose brief carries a whole file states the expected line count and both end lines in `Files:`. Its check step prints all three from the shipped file: `wc -l`, `head -1` and `tail -1`. Print them from the file, never from the plan's own copy of the block. A plan that miscounts its own block repeats its own error.

This is the same failure as an unresolvable comment, and it is worse. The executor copies the identifier into shipped code. The identifier outlives the plan.

## No Placeholders

These are plan failures:
- "TBD", "TODO", "implement later", "fill in details".
- "Add appropriate error handling", "add validation", "handle edge cases" (name the cases and display the code).
- "Write tests for the above" without the test code (`tests-full` and `full`) or without a case list (`signatures`).
- "Similar to Task N". The implementer may read task files out of order. Display the code this task needs, or in a later task that only changes earlier code, display a diff.
- Steps with no signature, behavior, or command. In `full` mode, steps with no code.
- References to types, functions, or methods not defined in any task.

Duplicated code is also a plan failure. See "Write each piece of code once".

## Self-Review

After writing the complete plan, check it against the spec yourself. No subagent dispatch.

1. **Spec coverage:** every requirement maps to a task. List gaps and add tasks. Check that the index frontmatter and header name the spec this plan was written from, and the intent revision when the spec carried one.
2. **Placeholder scan:** apply "No Placeholders".
3. **Type consistency:** names and signatures in later tasks match earlier ones (`clearLayers()` in Task 3 and `clearFullLayers()` in Task 7 is a bug). Check each task's Interfaces block.
4. **Code-block labels:** labeled source blocks, `diff` views where possible, generic blocks unlabeled.
5. **Self-contained naming:** no approach letters ("Option A"), no project-reserved terms reused for sequencing, spec's exact terms throughout.
6. **Comment and identifier context:** re-read every comment in every code block against the audit test. Then scan the code blocks for plan or spec identifiers in titles, log lines, symbol names, and string literals.
7. **Size and duplication:** `wc -l` every file against Size Limits. A stated line count and end lines match the block the plan embeds, counted from that block. Search for any snippet that appears twice, in one file or across files, and keep one copy (later uses become a `diff` or an Interfaces signature). No pasted code that already exists in the repo. No task file that needs another task file to make sense.
8. **Decisions coverage:** every large decision in the spec names an Accepted ADR id in the index header. Otherwise the settling citation is recorded in Global Constraints.
9. **Version bump kind:** no task file names a concrete next version or tag. Global Constraints carries the kind. The release task resolves the number from the latest tag. Search the task files for a version pattern and fix any hit.
10. **Synonym keeper:** for each file a task creates or edits, name the keeper word of each lint synonym group in that file. Keeper means the group member that appears first in the file, with fenced and inline code ignored. Added lines reuse only the keeper for that action. Swap a conflicting added word to the keeper. Edit no existing line. Re-scan after swaps. Seal only when the scan is clean. For a new file, the first drafted group member is its keeper.
11. **Absolute path scan:** Search the index and every task file for a home-rooted absolute path that names a checkout. A hit fails the review. Replace the hit with the neutral form, then seal.
12. **Skill-text lint:** For each skill Markdown file a task creates or edits, build a scratch copy outside the repo with the drafted changes applied. Run scripts/ste_lint.py on the scratch copy and on the current file. Count hard findings only. The scratch copy must add no hard finding. A new file must have zero hard findings. Baseline slack does not pass a new hard finding. Fix only drafted lines and re-run the count. Edit no existing target line to make a drafted line pass. If the repo has no such linter, scan added lines by hand for semicolons, sentences over 25 words, and keeper conflicts from item 10. Seal only when the scan is clean for every covered file.
13. **Internal path references:** Scan added skill prose for a backticked token that starts with a references, scripts, assets, examples, or evals prefix. A markdown link with such a path counts the same way. The gate reads such a token as a file the skill must ship. Name that file in the task Files list, or drop the backticks. A bare file name needs no file. Seal only when each such token resolves or carries no backticks.

14. **Command runs:** A current-state command is a run step whose expected output states the current repo state. Run each current-state command before sealing. Match the output to the expected output in the step. On a mismatch, fix the command or the expected output in the plan file. Rerun the fixed command. Seal only after a clean rerun. A later-class command runs only after this plan's edits. Write `Later-class:` in that step. A commit step is later-class. Do not run a later-class command at plan time. Give its step one basis line. The basis line names a run of the same command shape on an existing target. Or the basis line states why no existing target can serve. A command with no basis line fails this review. Keep each expected output to a stable part when full output varies. A stable part is an exit code, a count, or a named substring. Never drop an expected output to pass this item. A code block with target code joins this item only when its step tells the reader to run it.

Fix issues inline and move on. When clean, seal the plan.

## Plan Integrity Seal (stale-context guard)

**Blocks this failure:** the user edits plan files on disk after you save them. Your session still holds the old copy. You or an executor then overwrite or run the old version. The disk is the source of truth.

**Seal (after Self-Review passes, before presenting):**
```bash
cd "$(ai-path plans)/<dir>" && sha256sum [0-9][0-9]-*.md > SEAL.sha256
```
(macOS: `shasum -a 256`.) Item 14 must pass before this seal. A mismatch fix changes a plan file, so the fix and the rerun come before the seal. Tell the user: "Review and edit the files directly. I will check them from disk before executing." Any later edit to a plan file requires re-sealing with the same command.

`issue:` is how the queue traces this plan back to the issue: `0` when the plan has no issue, the number otherwise. A missing or wrong value makes `work-queue verify` report the issue as having no plan.

**Check (before any execution):**
```bash
cd "$(ai-path plans)/<dir>" && sha256sum -c SEAL.sha256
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

Run the seal check first, then move the issue to `agent:build` if it has one (see Queue). Then offer:

**"Plan complete and saved to `$(ai-path plans)/<dir>/`. Two execution options:**

**1. Subagent-Driven (recommended)**: fresh subagent per task, review between tasks. [default]

**2. Inline Execution**: execute in this session with executing-plans, checkpoints between tasks.

**Which approach?"**

**Executor contract (both options):**
- Claim the issue at `agent:build` before Task 1 when the plan index names a non-zero `issue:`. Both execution options claim. Each execution skill states its exact claim form.
- The orchestrator loads only `00-index.md` and the scratch dir's `progress.md` (`$(ai-path sdd --name <plan-name>)/progress.md`). It never loads all task files into one context.
- Each task runs with fresh context: index (Global Constraints and Conventions) plus that one task file.
- On finishing, the task agent commits and returns a report of at most 10 lines. The report states done or blocked, deviations from the plan, and any interface that differs from what the task file declared.
- The orchestrator appends that report to the scratch dir's `progress.md`. It does not edit plan files, and it never creates `progress.md` in the plan directory.
- If a deviation changes an interface a later task consumes, the orchestrator stops and tells the user. It then re-plans only the affected task files and re-seals.
- If the spec's `revision` is higher than the one in the index, treat the affected task files as stale. The same applies when its `base` moved under `touches`. Re-plan those files, then re-seal. A task the spec did not touch keeps its file. Re-planning the whole plan is the fallback, not the default.
- Inline execution follows the same rule. Finish a task and write its progress entry. Then treat the next task as fresh and re-read only the next task file.

**If Subagent-Driven chosen:** REQUIRED SUB-SKILL: subagent-driven-development. Fresh subagent per task and two-stage review. If that skill is not installed, execute inline per the task file steps instead.

**If Inline Execution chosen:** REQUIRED SUB-SKILL: executing-plans. If that skill is not installed, execute tasked steps inline with checkpoints between tasks.

## Next skill

- If the user chooses Subagent-Driven execution: `subagent-driven-development` - pass the plan index path.
- If the user chooses Inline Execution: `executing-plans` - pass the plan index path.
- If the user stops at the plan: no next skill. The Execution Handoff above holds the detail.
