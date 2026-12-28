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

- No spec path or pasted requirements: stop and ask: "Stopped here. Missing spec path: none given. Give me the spec path or paste requirements." Wait.
- `uvx --from chewcw-ai-path@latest ai-path specs` gives the specs dir. Never guess a relative path.
- A missing named spec path stops the run. Name it. No paste fallback.
- A spec outside that dir is not a planning input yet. Say so and offer to copy it in. Copy only on agreement.
- Do not search for specs or guess a candidate.
- Run `uvx --from chewcw-work-queue@latest work-queue verify 2>&1 | grep '^V3'`. If that run fails, stop and report. If the spec's issue appears, stop and name it.
- Run the `agent:plan` claim before `spec-revalidate` so the revalidate entry posts under the held claim.
- Before planning, run `spec-revalidate`. If missing, follow `spec-drift.md`. A spec with `base` behind HEAD over `touches` stops the run until the user answers. No `base` means unverified. Say so once.
- If the shape is contested or spans modules, run `architect` first. If `architect` is not installed, sketch two shapes inline in this plan.

**Context:** The handoff in this skill asks and saves the isolation choice. `git-worktrees` still owns placement at execution time. If missing, fall back to `.worktrees/<branch-name>`.

**Test scope:** this file decides what tests say, not which behaviours get tests, their level, or whether the suite catches bugs. `test-plan` runs before task files. If missing, answer its three questions in the index header: level per criterion, untestable criteria, mutation decision. Say once you did it inline.

**Save plans to:** run `uvx --from chewcw-artefact@latest artefact plan create --name <feature-name>`. Use its printed directory and index path. Do NOT add the ai-path dirs to `.gitignore`.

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

After the seal and `artefact plan check` pass, post the seal entry.
Run `uvx --from chewcw-work-queue@latest work-queue chronicle --issue <n> --step plan-sealed --detail plan="$(uvx --from chewcw-ai-path@latest ai-path plans)/<dir>/00-index.md" --detail seal=verified`.
Post it before archive, record, and move.
Skip the post only when the plan carries no issue.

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
> **For agentic workers:** REQUIRED SUB-SKILL: Use subagent-driven-development or executing-plans, as recommended. Load this index and one task file. Never edit plan files during execution; record status in scratch dir's `progress.md` (`uvx --from chewcw-ai-path@latest ai-path sdd --name <plan-name>`, where `<plan-name>` is this directory name), never in this plan directory.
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

After writing complete plan, check it against the spec yourself. No subagent dispatch.

Moved to references/plan-details.md. Items 1 to 13 are there.

14. **Command runs:** A run step whose expected output states repo state is current-state. Run each before sealing and match its output to the expectation. On mismatch, fix the command or expected output in the plan file. Rerun the fixed command. Seal only after a clean rerun. A later-class command runs only after this plan's edits. Write `Later-class:` in that step. A commit step is later-class. Do not run a later-class command at plan time. Give its step one basis line: a run of the command shape on an existing target, or why none can serve. A command with no basis line fails this review. Keep each expected output to a stable part when output varies: an exit code, a count, or a named substring. Never drop an expected output to pass this item. A code block with target code joins this item only when its step tells reader to run it.

15. **Review fields:** index `## Review` section has `Decision points` and `Risks`. Each field is filled or says `none`.

Fix issues inline. Run `uvx --from chewcw-artefact@latest artefact plan check <dir>`. Then run `uvx --from chewcw-artefact@latest artefact plan seal <dir>`.

## Plan Integrity Seal (stale-context guard)

**Seal (after Self-Review passes, before presenting):**

Run `uvx --from chewcw-artefact@latest artefact plan seal <dir>`. Item 14 must pass first. Tell the user: "Review and edit the files directly. I will check them from disk before executing." Any later edit needs `uvx --from chewcw-artefact@latest artefact plan seal <dir>` again.

**Check (before any execution):**

Run `uvx --from chewcw-artefact@latest artefact plan verify <dir>`. If it names changed, missing, or unlisted files, follow the scoped re-review and reseal steps in `references/plan-details.md`.

## Plan review gate

Run after sealing.

Run `python3 <skill-directory>/scripts/build_plan_review.py <plan-dir>`. It writes `review.html` beside `00-index.md`. Read `references/review-page.md` for page rules and feedback steps. Print the `review.html` path.

Print this command. Do not run it.

`plannotator annotate "<plan-dir>" --gate --json`

Show user these steps: run the command in your terminal, approve or comment, then paste the JSON or feedback into this chat. Apply pasted feedback to the plan files, reseal, and rebuild the review page before any move.

The handoff question stays approval point. Print the path and the command first. Silence after the printed path, or an approved result pasted back, takes the recommended default pick. State the took line for that pick with its evidence. With no human, run no prompt and report the took line. Do not start execution without the handoff answer or that silence.

## Output Clarity
Moved to references/plan-details.md.

## Execution Handoff

Run `uvx --from chewcw-artefact@latest artefact plan verify <dir>` first, then move the issue if it has one. Follow the Plan review gate above. Recommend, per `references/plan-details.md`.

Ask execution and isolation in one combined block. Render it with `skill-msg render writing-plans-execution-handoff`. The reply holds one execution letter and one isolation number. Detection, block shape, reply handling, and ledger saves live in `references/plan-details.md` under Execution Handoff detail. That detail also holds the skip rules and the saved phrase for each skip case. It needs no other skill installed. Save both picks in the scratch ledger before execution starts.

The reply is the go-ahead. Load the chosen execution skill in the same turn. Proceed to Task 1 with no new confirmation ask.

Pass `why` as evidence. Pass ` [default]` in pick suffix, blank otherwise.

**If Subagent-Driven chosen:** REQUIRED SUB-SKILL: subagent-driven-development. Fresh subagent per task and two-stage review. If not installed, execute inline per task file steps.

**If Inline Execution chosen:** REQUIRED SUB-SKILL: executing-plans. If not installed, execute tasked steps inline with checkpoints between tasks.

## Next skill
Moved to references/plan-details.md.
