---
name: writing-plans
description: Use when you have a spec or requirements for a multi-step task, before touching code. Also audits the comments in every code block it drafts or revises, so the plan never ships comments that only make sense to the author.
---

# Writing Plans

## Overview

Write comprehensive implementation plans assuming the engineer has zero context for our codebase and questionable taste. Document everything they need to know: which files to touch for each task, code, testing, docs they might need to check, how to test it. Give them the whole plan as bite-sized tasks. DRY. YAGNI. TDD. Frequent commits.

Assume they are a skilled developer, but know almost nothing about our toolset or problem domain. Assume they don't know good test design very well.

**Announce at start:** "I'm using the writing-plans skill to create the implementation plan."

**Context:** If working in an isolated worktree, it should have been created via the `ccw-superpowers:using-git-worktrees` skill at execution time.

**Save plans to:** `docs/ccw-superpowers/plans/YYYY-MM-DD-<feature-name>.md`
- (User preferences for plan location override this default)

## Plan language

Before writing or revising the plan, find and read `$asd-ste100` if available. If unavailable, continue without it.

Apply Strict mode to requirements and procedures. Apply STE-flavored mode to explanatory prose.

Preserve facts, conditions, scope, certainty, technical names, and exact values. Keep code, commands, file paths, and verbatim quotations unchanged.

## Scope Check

If the spec covers multiple independent subsystems, it should have been broken into sub-project specs during brainstorming. If it wasn't, suggest breaking this into separate plans — one per subsystem. Each plan should produce working, testable software on its own. Spec never get commited unless user specifically asks for.

## File Structure

Before defining tasks, map out which files will be created or modified and what each one is responsible for. This is where decomposition decisions get locked in.

- Design units with clear boundaries and well-defined interfaces. Each file should have one clear responsibility.
- You reason best about code you can hold in context at once, and your edits are more reliable when files are focused. Prefer smaller, focused files over large ones that do too much.
- Files that change together should live together. Split by responsibility, not by technical layer.
- In existing codebases, follow established patterns. If the codebase uses large files, don't unilaterally restructure - but if a file you're modifying has grown unwieldy, including a split in the plan is reasonable.

This structure informs the task decomposition. Each task should produce self-contained changes that make sense independently.

## Task Right-Sizing

A task is the smallest unit that carries its own test cycle and is worth a
fresh reviewer's gate. When drawing task boundaries: fold setup,
configuration, scaffolding, and documentation steps into the task whose
deliverable needs them; split only where a reviewer could meaningfully
reject one task while approving its neighbor. Each task ends with an
independently testable deliverable.

## Bite-Sized Task Granularity

**Each step is one action (2-5 minutes):**
- "Write the failing test" - step
- "Run it to make sure it fails" - step
- "Implement the minimal code to make the test pass" - step
- "Run the tests and make sure they pass" - step
- "Commit" - step

## Plan Document Header

**Every plan MUST start with this header:**

```markdown
# [Feature Name] Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use ccw-superpowers:subagent-driven-development (recommended) or ccw-superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** [One sentence describing what this builds]

**Architecture:** [2-3 sentences about approach]

**Tech Stack:** [Key technologies/libraries]

## Global Constraints

[The spec's project-wide requirements — version floors, dependency limits,
naming and copy rules, platform requirements — one line each, with exact
values copied verbatim from the spec. Every task's requirements implicitly
include this section.]

---
```

## Task Structure

Every code block that represents source code from a target-project file must identify that file on its first line inside the code block. Use the project-relative path when known, or the available filename when no path is known, with valid language-native comment syntax (`# path/to/file.ext`, `-- path/to/file.sql`, `<!-- path/to/file.html -->`, or the equivalent for the language). Do not add a fabricated path to generic commands, diagrams, logs, output, JSON payloads, or documentation examples.

## Code Change Views

When a plan step changes existing source code, use a fenced code block tagged `diff` whenever a clear before/after view is possible. Keep the file label as the first line inside the block, then show removed lines with `-`, added lines with `+`, and unchanged context with a leading space. Use the normal language-specific code block for entirely new files, changes too large or unclear to represent as a useful diff, or steps that only show a complete file rather than a modification.

````markdown
### Task N: [Component Name]

**Files:**
- Create: `exact/path/to/file.py`
- Modify: `exact/path/to/existing.py:123-145`
- Test: `tests/exact/path/to/test.py`

**Interfaces:**
- Consumes: [what this task uses from earlier tasks — exact signatures]
- Produces: [what later tasks rely on — exact function names, parameter
  and return types. A task's implementer sees only their own task; this
  block is how they learn the names and types neighboring tasks use.]

- [ ] **Step 1: Write the failing test**

```python
# tests/path/test_file.py
def test_specific_behavior():
    result = function(input)
    assert result == expected
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/path/test.py::test_name -v`
Expected: FAIL with "function not defined"

- [ ] **Step 3: Write minimal implementation**

```diff
# src/path/file.py
 def function(input):
-    return None
+    return expected
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/path/test.py::test_name -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add tests/path/test.py src/path/file.py
git commit -m "feat: add specific feature"
```
````

## Comment Context Audit (every section, both directions)

Code blocks in a plan get copy-pasted straight into real source files. A comment that made sense while you were drafting — because *you* had the spec, the plan, and the brainstorming conversation in your context — turns into an orphan the moment the implementer commits it. So comments are audited as you write them, not swept at the end.

**When the audit runs — both directions, no exceptions:**
- **New generation.** Every new code block you draft — inline, before you move on to the next step.
- **Updating a section.** Every code block you rewrite, split, merge, or extend while revising the plan — before you move on.

Never batch this until the plan is finished. A comment you just wrote is fresh in your mind; a comment forty steps back is not, and you will miss the ones that only make sense to you.

**The test:** could a human with only this repository checked out — no chat history, no external docs, no memory of this conversation — fully understand this comment? If no, it fails and gets fixed now.

**What to catch:**
- **Orphaned references.** "Per the spec", "per the plan", "per Task 3", "as discussed", "per approach B", "see the design doc", a ticket or session ID, or a bare "this"/"that" with no resolvable antecedent. The spec in particular is usually *not* checked into the repo, so a comment pointing at it points at nothing.
- **Shorthand that assumes your context.** Internal names for things the plan never defines, reasoning you left in your head, or a rationale the reader has to reverse-engineer from the diff.
- **Comments that restate the code.** If the code already says what happens, the comment is noise. Keep the "why" — the constraint, the failure this prevents, the non-obvious tradeoff.

**How to fix:** capture the actual reason inline, in one or two sentences the reader can act on. If the reasoning genuinely lives elsewhere, point at a *tracked, stable* artifact — an issue URL, or a path to a file that is in the repo. Never a conversation, a session, or an uncommitted document. If a comment is already fine, leave it alone.

| Bad | Good |
|-----|------|
| `# per the spec, cache this` | `# Cache the lookup — the same key is read 3-4 times per request in the profile endpoint` |
| `# as discussed, we chose approach B` | `# Chose a dict over a list here: lookups are per-request, so O(1) beats O(n) at ~50k rows` |
| `# see spec.md for details` | `# Cap the batch at 500 rows — larger batches exceed the 30s statement timeout` |
| `# retry logic (Task 4)` | `# Retry up to 3 times with backoff — the upstream occasionally returns 503 on cold cache` |

The same test applies to the `git commit -m` lines in your plan — implementers copy them verbatim. A commit message states what changed and why, on its own; "implements the plan", "final fix", and "as specified" are orphans.

Plan prose gets the same treatment: an Interfaces block or a step description that says "as discussed" or "per the spec" is the same orphan in a different costume.

## No Placeholders

Every step must contain the actual content an engineer needs. These are **plan failures** — never write them:
- "TBD", "TODO", "implement later", "fill in details"
- "Add appropriate error handling" / "add validation" / "handle edge cases"
- "Write tests for the above" (without actual test code)
- "Similar to Task N" (repeat the code — the engineer may be reading tasks out of order)
- Steps that describe what to do without showing how (code blocks required for code steps)
- References to types, functions, or methods not defined in any task

## Self-Review

After writing the complete plan, look at the spec with fresh eyes and check the plan against it. This is a checklist you run yourself — not a subagent dispatch.

**1. Spec coverage:** Skim each section/requirement in the spec. Can you point to a task that implements it? List any gaps.

**2. Placeholder scan:** Search your plan for red flags — any of the patterns from the "No Placeholders" section above. Fix them.

**3. Type consistency:** Do the types, method signatures, and property names you used in later tasks match what you defined in earlier tasks? A function called `clearLayers()` in Task 3 but `clearFullLayers()` in Task 7 is a bug.

**4. Code-block file labels:** Check that every code block representing target-project source starts with a project-relative path or known filename, including `diff` blocks, and that generic commands, diagrams, logs, output, JSON payloads, and documentation examples remain unlabeled. Check that code changes use the `diff` view whenever a clear before/after representation is possible.

**5. Self-contained naming:** Plans are read without the brainstorming session — never carry its shorthand forward. No approach letters ("Option A", "C hook"); no project-reserved terms reused for sequencing ("Phase 2" in a repo where phases already mean something). Name every component by what it is, and use the spec's exact terms so plan and spec agree word-for-word.

**6. Comment context:** Re-read every comment in every code block of the plan — including ones you drafted early and never revisited — and apply the test in "Comment Context Audit": self-contained for a reader with only the repo. Fix orphans in place. This is the backstop, not the first pass; the per-section audit while writing is what actually catches them.

If you find issues, fix them inline. No need to re-review — just fix and move on. If you find a spec requirement with no task, add the task. When the plan is clean, seal it per "Plan Integrity Seal" before presenting it for review — never present an unsealed plan.

## Plan Integrity Seal (stale-context guard)

Root cause this blocks: after you save the plan, the user reviews and edits the file on disk. Your session still holds the pre-edit copy. If you then Write the plan from memory or execute from memory, you silently discard the user's edits.

The disk file is the source of truth. Your memory is stale by definition once the user can edit. The seal makes staleness detectable.

**Every plan MUST end with this footer (verbatim structure, values filled in):**

```markdown
---
## Plan Integrity

- Source of truth: this file on disk. NEVER reconstruct it from memory.
- Baseline SHA-256 (canonical content with this line's value normalized to `PENDING`): `<hex-or-PENDING>`
- Executor procedure: normalize with `sed '/^- Baseline SHA-256/s/[0-9a-fA-F]\{64\}/PENDING/' <plan-file> | sha256sum` (`shasum -a 256` on macOS) and compare the hex field to Baseline. If different, STOP: Read the full file from disk, discard any in-memory copy, run a scoped re-review (Self-Review steps 1-6 on the edited regions only), do NOT silently "fix" user edits away — ask before changing them — then re-record the baseline: set the Baseline value to `PENDING`, run this normalize command, write its hex output into the value field, and proceed.
```

**Seal procedure (after Self-Review passes, before presenting the plan):**
1. Save the plan with the footer appended, Baseline set to `PENDING`.
2. Record the baseline by piping through the same normalize command the executor will use:
   `sed '/^- Baseline SHA-256/s/[0-9a-fA-F]\{64\}/PENDING/' docs/ccw-superpowers/plans/<filename>.md | sha256sum`
   (macOS: `shasum -a 256` instead of `sha256sum`). Use the first (hex) field only. With the value `PENDING` the normalization is a no-op, but always record this pipe's output — a direct `sha256sum` of a file whose value already holds a hex can never match verification, which normalizes the value away before hashing.
3. Edit the footer and replace only the Baseline value's `PENDING` (the last one on that line) with that hex value — leave the prose `PENDING` intact, or verification will fail. Match the literal `` `): `PENDING` `` (unique on the line); never rewrite it via a `$1<hex>`/`\1<hex>` capture-group substitution — a hex starting with a digit merges into the backreference and silently destroys the line. Touch nothing else afterward — any further edit, by you or the user, anywhere in the file, requires re-recording: set the value back to `PENDING`, run step 2 again, and write the new hex in — until the verify command returns the recorded Baseline.

> The normalize pattern is anchored to the Baseline line on purpose. The footer's own Executor-procedure line quotes this command, so an unanchored pattern matches its own text, rewrites that line, and makes every verification fail. Keep the address anchor and the backtick-free pattern if you ever change this command.
4. Tell the user: "Review and edit the file directly; I will re-verify it from disk before executing."

## Output Clarity: The Plan

The plan is read by an implementer who has zero context. It must be self-contained and scannable.

- **30-second summary at the top.** What does this plan build? What's the approach? What are the key constraints?
- **Each task is self-contained.** A reader can jump to any task and understand it without reading the others.
- **Consistent terminology.** Use the spec's exact words. Never invent shorthand.
- **Every step is verifiable.** The implementer knows exactly what "done" looks like.
- **The "new engineer" test:** Hand this plan to a competent developer who has never seen this codebase. Could they execute it without asking questions? If not, what's missing?

See `output-clarity.md` for the full contract.

## Execution Handoff

**Stale-context guard (MANDATORY before any execution — same session or new, no exceptions):**
1. NEVER Write or overwrite the plan file from memory. The disk file is the source of truth.
2. Read the full plan file from disk fresh.
3. Recompute by normalizing the Baseline value back to `PENDING` and hashing the whole file: `sed '/^- Baseline SHA-256/s/[0-9a-fA-F]\{64\}/PENDING/' <plan-file> | sha256sum` (macOS: `shasum -a 256`). Compare its hex field to the footer's Baseline.
4. If it matches: proceed to the execution choice below.
5. If it differs (user edited the plan): discard your in-memory copy and adopt the disk version. Run a scoped re-review of the edited regions only — placeholder scan, type/signature consistency across tasks, comment-context audit on touched code blocks, spec coverage only if edits add requirements. If the re-review finds defects, present them as one batched question and do NOT edit the plan without user approval. Then re-seal: set the Baseline value to `PENDING`, recompute with the footer's normalize command, write the new hex into the value (Seal procedure), and proceed.
6. If the footer is missing or Baseline is `PENDING` (old plan): Read fresh, run the full Self-Review, append the footer and seal it, then proceed.

After the guard passes, offer execution choice:

**"Plan complete and saved to `docs/ccw-superpowers/plans/<filename>.md`. Two execution options:**

**1. Subagent-Driven (recommended)** - I dispatch a fresh subagent per task, review between tasks, fast iteration

**2. Inline Execution** - Execute tasks in this session using executing-plans, batch execution with checkpoints

**Which approach?"**

**If Subagent-Driven chosen:**
- **REQUIRED SUB-SKILL:** Use ccw-superpowers:subagent-driven-development
- Fresh subagent per task + two-stage review

**If Inline Execution chosen:**
- **REQUIRED SUB-SKILL:** Use ccw-superpowers:executing-plans
- Batch execution with checkpoints for review
