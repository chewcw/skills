## Overview

Write implementation plans for an engineer with zero context for this codebase.
The engineer has skill but does not know this toolset.
Test design is weak.
Follow DRY. Follow YAGNI. Follow TDD. Commit frequently.

**The plan must fit small context windows.** No agent reads the whole plan. The executor loads the index plus one task file at a time. Split the plan into small files. Then each task carries full code.

**Announce at start:** "I'm using the writing-plans skill to create the implementation plan."

## Plan language

Before writing or revising the plan, find and read `$asd-ste100` if available. If unavailable, continue without it.

Apply Strict mode to requirements and procedures. Apply STE-flavored mode to explanatory prose.

Preserve facts, conditions, scope, certainty, technical names, and exact values. Keep code, commands, file paths, and verbatim quotations unchanged.

## Scope Check

If the spec covers multiple independent subsystems, it should have been broken into sub-project specs during Phase A and B of `grill-to-spec`. If it wasn't, suggest separate plans, one per subsystem. Each plan produces working, testable software on its own. Never commit the spec unless the user asks.

If the plan would need more than ~12 tasks, treat that as a scope signal and propose splitting it into separate plans.

## File Structure

Read the project glossary before you name tasks, files and tests. Run `uvx --from chewcw-ai-path@latest ai-path get glossary --name GLOSSARY.md` and use its terms. If the glossary skill is not installed, read `docs/glossary/GLOSSARY.md` directly and continue. Do not write the glossary here.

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

The labels, gates and drift rules are printed by `uvx --from chewcw-work-queue@latest work-queue docs`.

**Where the file goes.** The directory belongs to the `ai-path` command, not to you. Run it and
use what it prints:

    uvx --from chewcw-ai-path@latest ai-path plans

Run it with uvx first — no local install needed. Check it with
`uvx --from chewcw-ai-path@latest ai-path --version`:

    uvx --from chewcw-ai-path@latest ai-path plans

The kinds are `specs`, `plans`, `sdd`, `inbox`, `intent`, `retros`, `out-of-scope`, and `scratch`.
`uvx --from chewcw-ai-path@latest ai-path docs` prints the whole map.

A plan usually belongs to an issue at `agent:plan`. That label is what makes it findable, and `verify` traces the plan back to the issue by the `issue:` field below.

**Before writing**, if you are working an issue:

```bash
uvx --from chewcw-work-queue@latest work-queue claim --stage agent:plan --issue <n>
```

`claim` prints the spec path. Read the spec, not the issue thread. If it exits 1 the item belongs to another runner: stop.

**After sealing**, archive old plans for this issue: run `uvx --from chewcw-artefact@latest artefact plan archive --issue <n> --keep <new plan dir>`. Then name the new plan in the claim, then move the rung.

The archive sits outside the `*/00-index.md` lookup the queue uses.
The queue then reports the new plan.

```bash
uvx --from chewcw-work-queue@latest work-queue record --issue <n> --artefact "$(uvx --from chewcw-ai-path@latest ai-path plans)/<dir>/00-index.md"
uvx --from chewcw-work-queue@latest work-queue move --issue <n> --to agent:build \
  --plan "$(uvx --from chewcw-ai-path@latest ai-path plans)/<dir>/00-index.md"
```

The plan file exists by now, so the claim can name it. `record` writes the `- artefact:` line into the claim comment. It stores the repo relative path even when `ai-path` prints an absolute one, so the next `claim` reads the same value.

`move` verifies the seal itself, so a plan edited after sealing cannot reach `agent:build`. That is why the seal step is not optional.

## When the artefact is gone

`claim` prints the spec path it read. When that file is missing, restore it before planning.

1. Run `uvx --from chewcw-work-queue@latest work-queue recover-spec --issue <n> --write`. It reads the newest marked spec comment, or the issue body.
2. Read the frontmatter of the file it wrote. `status: ready` with `gate: passed` continues this skill.
3. `status: draft` means the item is not plannable yet. Run `uvx --from chewcw-work-queue@latest work-queue move --issue <n> --to agent:spec --reason "spec recovered as a draft"`, then stop.
4. Run the `spec-revalidate` skill before the first task file. A recovered spec carries the recovery commit as its `base`.

Do not release the claim and claim again. A repeat `uvx --from chewcw-work-queue@latest work-queue claim --stage agent:plan --issue <n>` is a no-op that prints the same lines.

## Index template (`00-index.md`)

The index and task skeletons come from `uvx --from chewcw-artefact@latest artefact format`. Fallback index sections in order: Global Constraints, Conventions, Tasks. Fallback task blocks in order: Depends on, Files, Interfaces, step list, Non-goals. Global Constraints hold project-wide requirements from the spec, one line each, exact values verbatim. Every task carries these lines.

After the index skeleton is rendered, add a `## Review` section before `## Tasks`.
It has two bullet fields with bold labels:

- **Decision points:** <what the human must decide, or `none`>
- **Risks:** <main failure modes, or `none`>

Self-Review fails when either field is empty. The value `none` is valid.
Do not change the `uvx --from chewcw-artefact@latest artefact format` kinds or their fallback lists.

Index header metadata, each with its prompt:
- **Summary (30 seconds):** [what this builds, the approach, the key constraints]
- **Goal:** [one sentence]
- **Architecture:** [2-3 sentences]
- **Tech Stack:** [key technologies]
- **Detail level:** tests-full | full | signatures
- **Test plan:** [`test-plan`] — [level per criterion, criteria no test can reach, mutation decision]
- **Decisions:** [ADR ids that govern this plan, or `none`]
- **Spec:** [<spec topic>]

Omit the `spec:` field, the `base:` field and the `**Spec:**` line when the plan was written from pasted requirements and no spec file exists. `spec:` is the spec file and the revision it was planned from, and `base:` is the commit its task code blocks were written against. `**Spec:**` is the same spec's topic in words. Omit the `intent:` field when the work has no intent file. Copy `intent:` from the spec's intent field when the plan was written from a spec. Do not derive it.

The task table has no status column. Status lives in `$(uvx --from chewcw-ai-path@latest ai-path sdd --name <plan-name>)/progress.md`, so plan files stay unchanged during execution and the seal stays valid.

A plan that changes a dev tool carries the bump kind, not a number. One line per tool in
Global Constraints. A release task resolves the number at run time. It lists the tool tag
series, picks the next number above it, and stops if that tag already exists. It writes the
version file and the version assertions, runs the tool tests, commits, and tags.

## Task file template (`NN-<name>.md`)

A task file must be executable by an agent that has read only `00-index.md` and that file.

The index and task skeletons come from `uvx --from chewcw-artefact@latest artefact format`. Fallback lists are in the index replacement above. Each task runs five steps in order. Write the failing test. Run it and see failure. Write the minimal implementation. Run it and see pass. Commit.

The `Files:` list labels each path `Create`, `Copy`, `Modify`, or `Test`.
A `Copy:` line states that the brief holds the file in full.
It also states the expected line count, the first line, and the last line.

Interfaces name Consumes and Produces.
Copy signatures here.
Do not point at other task files.

Each step is a checkbox: `- [ ] **Step N: ...**`.
Step 1: Write the failing test. In `signatures` mode, write a case list instead.
Step 2: Run the test and check it fails. Display `Run:` and `Expected: FAIL with "<reason>"`.
Step 3: Write the minimal implementation.
In `tests-full` or `signatures`, give signatures and 2-5 behavior bullets, with edge cases.
In `full`, give complete code.
Step 4: Run the test and check it passes. Display `Run:` and `Expected: PASS`.
Step 5: Commit.

Steps are one action each (2-5 minutes).
Checkboxes display the steps.
The executor tracks real status in the scratch dir's `progress.md` (see Index template).

## Code blocks (when the plan has any)

- Never write an absolute checkout path in a command. The rule covers the index Conventions line and every task check step. Use the neutral `cd` form from the Conventions line when a command must start at the root. Or run the command with no `cd` from the worktree root.
- Every code block that represents source from a target-project file starts with the file path in a language-native comment (`# path/to/file.ext`, `-- path/to/file.sql`, `<!-- path -->`). Do not add a fabricated path to generic commands, diagrams, logs, output, JSON payloads, or documentation examples.
- When you change existing source, use a fenced `diff` block whenever a clear before/after view is possible. Put the file label first, then `-`, `+`, and a leading space for context. Use a normal block for new files, or for changes too large to diff.
- Run the comment audit in `comment-audit.md` on every code block as you write or revise it, never in a batch at the end. Short form of the test: does each comment match a no-comments exception, or can code say it alone? Assume that human has only this repository checked out. They have no chat history and no external docs. If no exception applies, fix it now. If the no-comments skill is not installed, delete the comment unless it records a limit that code cannot display.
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
12. **Skill-text lint:** For each skill Markdown file a task creates or edits, build a scratch copy outside the repo with the drafted changes applied. Run `uvx --from chewcw-ste-lint@latest ste-lint` on the scratch copy and on the current file. Count hard findings only. The scratch copy must add no hard finding. A new file must have zero hard findings. Baseline slack does not pass a new hard finding. Fix only drafted lines and re-run the count. Edit no existing target line to make a drafted line pass. If the repo has no such linter, scan added lines by hand for semicolons, sentences over 25 words, and keeper conflicts from item 10. Seal only when the scan is clean for every covered file.
13. **Internal path references:** Scan added skill prose for a backticked token that starts with a references, scripts, assets, examples, or evals prefix. A markdown link with such a path counts the same way. The gate reads such a token as a file the skill must ship. Name that file in the task Files list, or drop the backticks. A bare file name needs no file. Seal only when each such token resolves or carries no backticks.

## Plan Integrity Seal (stale-context guard)

**Blocks this failure:** the user edits plan files on disk after you save them. Your session still holds the old copy. You or an executor then overwrite or run the old version. The disk is the source of truth.

**Seal (after Self-Review passes, before presenting):**

Run `uvx --from chewcw-artefact@latest artefact plan seal <dir>`. Item 14 must pass before this seal. A mismatch fix changes a plan file, so the fix and the rerun come before the seal. Tell the user: "Review and edit the files directly. I will check them from disk before executing." Any later edit to a plan file requires running `uvx --from chewcw-artefact@latest artefact plan seal <dir>` again.

`issue:` is how the queue traces this plan back to the issue: `0` when the plan has no issue, the number otherwise. A missing or wrong value makes `uvx --from chewcw-work-queue@latest work-queue verify` report the issue as having no plan.

**Check (before any execution):**

Run `uvx --from chewcw-artefact@latest artefact plan verify <dir>`. The command reads the files, so no task files load. If all files pass, proceed. If it names changed, missing, or unlisted files:
1. Discard any in-memory copy of those files. Read only the failed files from disk.
2. Run a scoped re-review of those files: placeholder scan, interface consistency with neighbors, comment audit on touched code blocks, size caps.
3. Present defects as one batched question. Do not change the user's edits without approval.
4. Run `uvx --from chewcw-artefact@latest artefact plan seal <dir>`, then proceed.

If `SEAL.sha256` is missing or malformed, run `uvx --from chewcw-artefact@latest artefact plan seal <dir>`.

## Output Clarity

Follow `output-clarity.md`. The index is the 30-second summary. Each task file reads in under 2 minutes. Apply the new-engineer test: could a competent developer who has never seen this codebase execute the task without asking questions?

## Execution recommendation

The handoff picks one execution skill for each sealed plan.
Measure the sealed plan before you pick.
Count tasks in the index Tasks table.
Sum task file lines with `wc -l`.
Count distinct paths in the Files lists.
Read the Consumes blocks for cross-task interfaces.
A shared helper changes when a task edits a helper that other modules import.
Read the Detail level line in the index header.
Note session facts. Session facts are human presence, subagent access, and an execution pick the human already named this session.

Subagent-Driven is the standing pick.
Mixed signals go to Subagent-Driven.

### Recommend Inline Execution

Recommend Inline Execution only when all tests in this list hold.

- One task, or two tasks at most.
- Task files hold about 300 lines or less in total.
- Files lists name two distinct paths or fewer.
- No later task consumes a new interface from an earlier task.
- No shared helper changes. No task changes a value shape.
- No ADR, security, or data risk stands in the plan, and no part is risky or contested.

Recommend Inline Execution at any size when one trigger holds.

- Subagents are not available in this harness.
- A live human asked for a checkpoint after each task.
- The human named Inline Execution already in this session.

### Recommend Subagent-Driven

Recommend Subagent-Driven when any trigger holds.

- Three tasks or more stand in the index table.
- Files lists name three distinct paths or more.
- One task changes a shared helper.
- A later task consumes a new interface from an earlier task.
- Detail level is `signatures`.
- A risky or contested part needs a separate reviewer per task. Risk means an ADR id, a security change, a data change, or a contested design.
- The plan is large enough that fresh context per task protects against drift. Judge size by summed task lines and task count.
- No human is present to answer inline checkpoints.

State the pick with evidence in one line.
Use this form. `Took <pick> because <evidence>. Reply <other option> to change it.`
Evidence names counts or triggers.
Example: `Took Subagent-Driven because it has five tasks and touches six files. Reply Inline Execution to change it.`

## Next skill

- If the user chooses Subagent-Driven execution: `subagent-driven-development` - pass the plan index path.
- If the user chooses Inline Execution: `executing-plans` - pass the plan index path.
- If the user stops at the plan: no next skill. The Execution Handoff above holds the detail.
