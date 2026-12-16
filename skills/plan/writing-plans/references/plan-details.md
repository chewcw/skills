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
- [Naming, patterns, test framework, error handling, commit style. Stated here once. Task files never repeat them.]
```

## Tasks

Omit the `spec:` field, the `base:` field and the `**Spec:**` line when the plan was written from pasted requirements and no spec file exists. `spec:` is the spec file and the revision it was planned from, and `base:` is the commit its task code blocks were written against. `**Spec:**` is the same spec's topic in words. Omit the `intent:` field when the work has no intent file. Copy `intent:` from the spec's intent field when the plan was written from a spec. Do not derive it.

The task table has no status column. Status lives in `$(ai-path sdd --name <plan-name>)/progress.md` (fallback `.ai/sdd/<plan-name>/progress.md`), so plan files stay unchanged during execution and the seal stays valid.

A plan that changes a dev tool carries the bump kind, not a number. One line per tool in Global Constraints. A release task resolves the number at run time. It lists the tool tag series, picks the next number above it, and stops if that tag already exists. It writes the version file and the version assertions, runs the tool tests, commits, and tags.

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

## Self-Review (items 1 to 13)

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
