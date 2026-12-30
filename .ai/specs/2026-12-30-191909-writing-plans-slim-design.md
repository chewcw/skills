---
topic: writing-plans-slim
status: ready
gate: passed
repo: chewcw/skills
issue: 406
revision: 2
base: 2e407b734063011ee7ad01bc4c40613253d463ec
touches:
  - skills/plan/writing-plans/SKILL.md
  - skills/plan/writing-plans/references/plan-details.md
  - skills/plan/writing-plans/comment-audit.md
  - skills/plan/writing-plans/output-clarity.md
  - skills/plan/writing-plans/plan-document-reviewer-prompt.md
  - skills/plan/writing-plans/references/review-page.md
  - skills/plan/writing-plans/scripts/build_plan_review.py
  - skills/plan/writing-plans/assets/review-template.html
  - skills/plan/writing-plans/evals/evals.json
  - skills/plan/writing-plans/evals/files/test_review_builder.sh
  - skills/build/executing-plans/SKILL.md
  - skills/build/subagent-driven-development/SKILL.md
  - dev-tools/skill-msg
  - scripts/validate_skills.py
  - scripts/test_validate_skills.sh
spec_in: body
---

## Problem Statement

The writing-plans skill was a vendored copy of a Superpowers skill.
It was created before the current skills workflow existed.
It carries overhead from that era, such as detail levels for a weak human engineer, a long prose self-review, a review page, and an execution handoff question.
The current workflow already has owners for most of that work.
Test design sits with test-plan.
The test cycle sits with test-driven-development.
Fresh subagents and task review sit with subagent-driven-development.
Inline execution and workspace choice sit with executing-plans.
Drift checks sit with spec-revalidate.
Paths, sealing, and queue moves sit with ai-path, artefact, and work-queue.
The plan also repeats itself across SKILL.md and references/plan-details.md.
Queue text and seal text each live in both files.
Self-review items are split across both files.
The human rarely reads a plan any more.
The plan is not traceable through its ticket at a glance.
A plan should be reproducible from its spec.

## Solution

Slim writing-plans to a machine contract for the autonomous workflow.
Spec plus base commit in, sealed plan out.
The reproducibility target is semantic only.
The same spec and base give the same tasks, files, interfaces, and tests.
The default detail level is full.
Full means complete test code and complete implementation code in each task.
Tests-full stays as the named exception for routine glue.
The signatures level is deleted.
The TDD five step shape stays in every task file.
Human and AFK runs stay in one skill.
No review page is built in any run.
No human still means no question.

## User Stories

1. As a plan author agent, I want one lean writing-plans skill, so that I stop paying for Superpowers ritual on every run.
2. As a weak executor subagent, I want a self-contained task file with full code, so that I can follow it without hunting other skills.
3. As an autonomous runner, I want defaults recorded with evidence, so that a run with no human still makes named picks.
4. As a human in an attended run, I want the sealed Markdown plan as the only review surface, so that I read and comment on the same files that seal.
5. As a human in an attended run, I want the execution question at execution time, so that isolation facts are fresh.
6. As a reviewer, I want one deliverable and one test cycle per task, so that I can reject one task without rejecting its neighbour.
7. As the queue, I want the plan sealed and traced by issue, spec, and base, so that I can move the item to agent:build safely.
8. As a maintainer of this repo, I want repo-only checks out of the skill, so that plans for other projects do not carry chewcw-skills rules.
9. As a maintainer of this repo, I want checks in code where code can check them, so that prose self-review stops being the gate.

## Implementation Decisions

Skills changed.

- skills/plan/writing-plans/SKILL.md is rewritten as one complete lean file.
  - Target is under 600 words after frontmatter.
  - The defaults section stays, shortened.
  - Silence and no-human runs take the marked default.
  - Gates that decide whether work proceeds default to no.
  - A default never publishes, deletes, tags, merges, or rewrites shared history.
- The entry gate shrinks to five bullets.
  - Spec path comes from ai-path or the queue claim.
  - A missing named spec path stops the run.
  - No spec path is guessed and no candidate is searched for.
  - Spec-revalidate runs before planning.
  - The spec-drift.md fallback in this skill covers a missing spec-revalidate.
  - Architect runs first when shape is contested or spans modules.
  - Test-plan runs before task files, with an inline fallback.
- The index contract is stated once.
  - Global Constraints are copied verbatim from the spec.
  - Conventions are stated once and task files never repeat them.
  - The task table carries dependencies and files, with no status column.
  - Status lives in the scratch progress.md, never in the plan directory.
  - The index header carries spec, base, intent when present, and issue traceability.
  - The index header carries the detail level, full by default.
  - The index Review section carries decision points and risks, filled or none.
  - The recommended executor is one data line with evidence counts.
- The task contract stays self-contained.
  - A task file must work with only the index and that file loaded.
  - Each task runs the five TDD steps in order.
  - Step 1 writes the failing test.
  - Step 2 runs it and checks the named failure.
  - Step 3 writes the minimal implementation.
  - Step 4 runs it and checks the pass.
  - Step 5 commits the task work.
  - Commit stays before review.
  - Both execution skills already assume committed ranges for review.
  - Interfaces name Consumes and Produces with exact signatures.
  - A shared helper change lists every affected call site as path and line.
  - A value shape change lists consuming and display-only sites.
  - Each piece of code has one home.
  - Later tasks show a diff instead of reprinting code.
  - Later tasks that only use code take the signature, never the body.
  - Existing repository code is referenced by path and symbol, never pasted.
  - No placeholders stand in for tests, code, or decisions.
  - No plan or spec identifier enters shipped code, titles, or log lines.
  - Code comments follow the no-comments skill, with one fallback line.
- Task size keeps hard limits on shape, not on lines.
  - At most four files touched per task.
  - One independently testable deliverable per task.
  - One test cycle and one reviewer gate per task.
  - Excuse lines past about 200 lines in full mode warn.
  - Excuse lines past about 150 lines in tests-full mode warn.
  - A warning asks for a split or a stated reason.
  - A warning alone does not block sealing.
- Scope check stays in two lines.
  - Multiple independent subsystems become separate plans.
  - More than about twelve tasks is a scope signal.
- The glossary read stays in one line, with its fallback.
- Checks shrink to a short list the author runs before sealing.
  - A spec coverage map shows every requirement naming a task.
  - Read-only commands cited with current-state output run before sealing.
  - The actual output must match the expected output in the plan.
  - Later-class commands, such as commits, do not run at plan time.
  - Artefact plan check runs on the finished plan.
  - Artefact plan seal runs only after the checks pass.
- Queue and seal text lives only in SKILL.md, once.
  - Claim at agent:plan before writing when the plan has an issue.
  - Chronicle the sealed plan after check and seal pass.
  - Archive old plans for the issue, then record and move.
  - Move targets agent:build and verifies the seal.
- There is no attended review page.
  - references/review-page.md is deleted.
  - scripts/build_plan_review.py is deleted.
  - assets/review-template.html is deleted with it.
  - No run asks for or prints a plannotator command.
  - No human present still asks no execution question.
  - The sealed Markdown plan is the only review surface.
- The execution and isolation question leaves writing-plans.
  - Executing-plans already owns the isolation ask.
  - Subagent-driven-development already borrows those steps.
  - Writing-plans records a recommendation only.
  - The execution skill asks when a human is present at execution time.

Files deleted from the skill folder.

- references/plan-details.md is deleted after its unique rules move into SKILL.md.
- comment-audit.md is deleted.
  - The no-comments skill owns the audit.
- output-clarity.md is deleted.
  - Two lines about the index summary move into SKILL.md.
- plan-document-reviewer-prompt.md is deleted.
  - Nothing references it.
- scripts/__pycache__/ is deleted.
  - Dev junk must not ship in a skill folder.
- references/review-page.md is deleted.
  - The sealed Markdown plan replaces the page.
- scripts/build_plan_review.py is deleted.
  - It existed only to build review.html.
- assets/review-template.html is deleted.
  - It existed only as the page shell.
- evals/files/test_review_builder.sh is deleted.
  - It tested only the deleted builder.

Files kept unchanged in behaviour.

- spec-drift.md stays as the solo-install fallback copy.
- No review page file stays.
  - Revision 2 deletes the builder, the template, and the reference.

Caller changes land in the same change, with no compatibility shim.

- skills/build/executing-plans/SKILL.md loses the saved-answer row.
  - The Step 1.0 row that reads an Isolation line from writing-plans goes.
  - Saved-phrase handling that only served that row goes with it.
  - Its own isolation ask and skip rows stay.
- skills/build/subagent-driven-development/SKILL.md loses the saved Execution line.
  - A saved line no longer counts as the named input.
  - Isolation comes only from its own Step 0.
- Repo gates move with the text.
  - Needles and baselines in scripts/validate_skills.py follow the new text.
  - Cases in scripts/test_validate_skills.sh that assert removed behaviour change.
  - The prompt budget entry updates if the body count drops below baseline.
- Evals under skills/plan/writing-plans/evals/ are rewritten.
  - Cases asserting the signatures level go.
  - Cases asserting the handoff question go.
  - Cases asserting the review page or plannotator are retargeted to its absence.
  - Cases asserting the long self-review go.
  - Cases asserting hard line caps change to warnings.
  - NOTES.md loses entries for deleted behaviour.

Dev tool bump kinds.

- dev-tools/skill-msg — major: delete the writing-plans-execution-handoff render type if the audit shows writing-plans as its sole user.
  - A dropped public name takes the major kind.
  - No alias or shim replaces it.
- No other dev tool changes in this work.
  - Artefact, work-queue, and ai-path gain no new behaviour here.

## Seams

- The skill gate seam is scripts/validate_skills.py run for one skill.
  - It proves the folder still resolves after a solo copy.
  - It proves referenced files exist and scripts parse.
- The budget seam is scripts/prompt_budget.py.
  - It proves the slimmed body respects the recorded baseline rules.
- The behaviour seam is the eval set under skills/plan/writing-plans/evals/.
  - It proves the new contract, not the deleted one.
- The plan seam is artefact format, check, seal, and verify on a sample plan.
  - It proves a plan written to the new contract seals and moves.
- No new seam is created.
  - Existing seams cover the change at their current level.

## Testing Decisions

- External behaviour only gets tested.
  - The skill text resolves alone in a temp directory.
  - Every referenced file exists with its exact name.
  - Deleted files stay unreferenced in the skill and its callers.
  - No review.html generation step or plannotator mention stays in SKILL.md, references, or scripts.
  - Evals 12 and 14 assert absence and chat feedback reseal with no page rebuild.
  - The detail levels left are full default and tests-full exception.
  - The budget gate passes on the new body.
- Prior art is the current gate set in AGENTS.md.
  - scripts/validate_skills.py proves contract checks can fail through scripts/test_validate_skills.sh.
  - The injected-change tests there are the pattern for any needle that moves.
- Commands to run.
  - python3 scripts/validate_skills.py --skill writing-plans
  - python3 scripts/validate_skills.py
  - bash scripts/test_validate_skills.sh
  - python3 scripts/prompt_budget.py
  - python3 skills/meta/author-skill/scripts/validate_evals.py --all --ci
  - python3 skills/meta/author-skill/scripts/run_trigger_evals.py --dry-run

## Out of Scope

- No change to commit timing in either execution skill.
  - Commit before review stays as both skills already assume it.
- No plannotator integration.
  - The cut removes the mention. It adds no command, gate, or feedback path.
- No change to artefact, work-queue, or ai-path behaviour.
  - The one conditional exception is the skill-msg render type above.
- No byte-for-byte reproducibility work.
  - Semantic reproducibility from spec plus base is the target.
- No new detail levels and no restored signatures level.
- No README change is expected.
  - Freshness gets checked at the end of the work.

## Further Notes

- The weak executor fleet is the reason full code stays the default.
  - The strong plan author pays once at plan time.
  - Weak task runs then transcribe tested steps.
- Repo-only self-review items leave this skill.
  - Synonym keeper scans, skill-text lint on scratch copies, and internal path scans for skill prose belong to this repo gate.
  - Plans for other projects must not carry them.
- The spec coverage map replaces prose pairing checks.
  - Every requirement names a task, and the map can be checked by code.
- After this spec is published, the next skill is writing-plans.
  - It reads this file, not the issue thread.
- Amendment approval (source: human): 'Cut it down with spec amendment.'
  - The human gave that direction for #406 after revision 1.
  - Revision 2 reverses the attended review page decision only. The rest of the slim contract stands.
- Once the plan is sealed, the queue move carries the issue to agent:build.

Issue #406: once the plan is sealed, run work-queue move --issue 406 --to agent:build --plan <plan dir>/00-index.md

## Revisions

| Rev | Date | Base | What changed |
| --- | --- | --- | --- |
| 2 | 2026-12-31 | 2e407b734063011ee7ad01bc4c40613253d463ec | Cut the attended review page. Approved by human (source: human): 'Cut it down with spec amendment.' |
| 1 | 2026-12-30 | 16a610cb9e8f854601306b315b44b8d7a9986c89 | first gate |
