---
name: writing-plans
description: Use when you have a spec or requirements for a multi-step task, before touching code. Produces a split plan with one short index and one self-contained file per task. The default detail level is full.
compatibility: Requires work-queue and ai-path and artefact via uvx. Run with uvx --from chewcw-work-queue@latest work-queue && uvx --from chewcw-ai-path@latest ai-path && uvx --from chewcw-artefact@latest artefact
---

# Writing Plans

## Defaults

One `[default]` per question. Silence takes it. Say pick and why.
Gates default to no.
A default never publishes, deletes, tags, merges, or rewrites shared history.

## Entry gate

- Spec path from `ai-path specs` or the claim. Missing path stops the run. Guess none, search none. Outside that dir: offer a copy, copy only on agreement.
- Claim `agent:plan` first if an issue exists.
- Run `spec-revalidate` first. Missing: follow `spec-drift.md` here.
- Contested or multi-module shape: `architect` first. Missing: sketch two shapes inline.
- Run `test-plan` before tasks. Missing: answer its three questions in the header once.

`ai-path get glossary --name GLOSSARY.md`, else `docs/glossary/GLOSSARY.md`.

## Plan shape

`artefact plan create --name <feature-name>` via uvx. Dir: `00-index.md`, one per task, `SEAL.sha256` last.
Separate sealed plan per subsystem. Over about twelve tasks signals a split.
Status lives in `$(uvx --from chewcw-ai-path@latest ai-path sdd --name <plan-name>)/progress.md`, never in this plan directory. Never write execution state into the plan directory.
Root: `cd "$(git rev-parse --show-toplevel)"`. Never an absolute checkout path.

## Index

Render: `artefact format --kind plan-index --target file`, same form for `plan-task`.
Constraints copy the spec verbatim. Conventions once here, never repeated in tasks.
Table: dependencies and files, no status column.
Header: spec, base, intent if present, issue, `**Detail level:**`. Default `full`: complete test and implementation code. Exception `tests-full`: complete test code with interface text only, for routine glue.
`## Review`: `- **Decision points:** <value or none>` and `- **Risks:** <value or none>`. One line: recommended executor with counts.
`**Derived criteria:**` sits in the header.
Index opens with its 30-second summary.

## Task contract

Index plus this file only.
A new reader finishes each task in one pass, under 2 minutes.
Steps: failing test, run for named failure, minimal code, run to pass, commit. Commit precedes review.
Interfaces: Consumes and Produces with exact signatures, copied here. No pointer to another task file.
- Acceptance: every task carries an `**Acceptance:**` line naming the IDs it covers. SC coverage stays required.
- Plan check fails on an undefined citation. It also fails on a criterion no task cites.
Shared helper or value shape change: list consuming, display-only, and call sites as path and line, refreshed from disk. Producer keeps shape.
One home per code piece. Later change: diff. Later use: interface text only. Existing code: never pasted, path and symbol only.
No placeholders or plan and spec identifiers in shipped code, titles, or log lines.
Comments follow `no-comments`. Missing skill: delete unless the comment records a limit code cannot display.

## Task size

Max four files, one deliverable, one cycle, one gate.
Warn past about 200 lines (`full`) or 150 (`tests-full`): split or state a reason. Warnings never block sealing.

## Checks

Map each spec requirement to a task.
- Derived criteria. The SC list is a floor, not a ceiling. Before tasks, reconcile the SC list against the touched code. Check callers, seam error paths, and existing tests. Record `**Derived criteria:**` in the index. Write `none` with a reason, or bullets naming the task that tests each one. A derived behaviour that contradicts the spec or widens scope stops for a spec revision.
- Every spec exclusion lands in the plan index constraints or in a task `Non-goals` block. A `later:` line lands in neither as planned work.
Run cited read-only commands. Actual must match expected. Fix and rerun on mismatch. Seal after clean rerun only.
Commits: `Later-class:` with a basis line, never run at plan time.
Scratch issues: print the resolved repo before the first write and each created issue number before later use. End with `gh issue delete --yes`, never `gh issue close`. Say no test can reach the behaviour.
Run `artefact plan check <dir>`, then `artefact plan seal <dir>`.
Say: "Review the files. I check them from disk before executing."

## Queue

Chronicle `--step plan-sealed --detail seal=verified` after seal, before archive, record, move.
Archive old plans, keep the new dir. Record the index. Move to `agent:build` with `--plan <index>`. Move verifies the seal.
Artefact gone: `work-queue recover-spec --issue <n> --write` first. Continue only if `status: ready` and `gate: passed`. Draft moves to `agent:spec` and stops.

## Attended path

No review page in any run. The sealed Markdown plan is the review surface.
No human: no question. The execution skill owns that ask.
Subagent-Driven unless small, safe, and checkpoint-free.
`Took <pick> because <evidence>. Reply <other option> to change it.` Pass the index path onward.

## Next skill

- If the pack or roadmap is wrong, name `pack@version` as `slug@version`, the `REL-` release, and the affected ids. Route a wrong pack to `master-plan` Phase 7. Route a wrong roadmap to `project-roadmap` Phase 7a.
- If the `master-plan` skill is not installed and the `project-roadmap` skill is not installed, record the finding in the current work artefact. Park it for the human through `capture` if installed, else stop and hand it over.
