---
name: spec-revalidate
description: Check whether a spec still describes the code before a plan is written or a sealed plan is claimed. Reads the spec's base commit and touched paths, then compares both against HEAD. Classifies the drift as mechanical or semantic. Use before planning, before claiming a sealed plan, or when a spec looks stale. Not for writing a spec, a plan, or a code fix.
compatibility: Requires work-queue and artefact via uvx. Run with uvx --from chewcw-work-queue@latest work-queue && uvx --from chewcw-artefact@latest artefact
---

# Spec revalidate

One procedure, three callers. A planner asks whether a spec still holds before it writes a
task file. An executor asks the same question before it claims a sealed plan. A reviewer
asks it when a diff does not match the spec.

**Announce at start:** "I'm using the spec-revalidate skill to check this spec against the
current tree."

## Defaults

Classification asks nothing. Read the base, the touched paths, and HEAD.
Applying a printed amendment needs one explicit yes.

## When to use

- `writing-plans` runs it before any planning work.
- `executing-plans` runs it before it claims the issue.
- Someone asks whether a spec is still true after main moved.

**When NOT to use:** writing a spec is `grill-to-spec`. Writing a plan is `writing-plans`.
A drift you already understand is a fix, not a check.

## What it reads

From a spec file, the frontmatter:

- `base`, the commit the spec was checked against.
- `touches`, the existing code the spec assumes.

From a plan index, when a caller starts from a plan:

- `spec: <path>@<rev>`, the spec and the revision the plan was written from.
- `base: <sha>`, the commit the task code blocks were written against.

When the caller starts from a plan, pass `--plan-index <plan>/00-index.md`.

A plan with neither field is older than this check. Warn once and carry on. A run that
cannot compare anything must not stop.

## The check

Run `uvx --from chewcw-artefact@latest artefact format --kind spec --check <spec-file>`. A finding is a format defect in the spec under review. Name it in the report. Do not rewrite the spec from this skill.

`references/drift-check.md` holds the procedure. It runs `uvx --from chewcw-artefact@latest artefact spec drift <file>`.
Read that file and follow it. Do not restate it from memory.

A landing caller passes `--target <ref>` for the branch the work lands on. The check steps stay the same.

It ends in one of three places: the spec still holds, a mechanical amendment needs a yes,
or the class is semantic and the run stops.

`CLASS: clean` and `CLASS: unverified` mean the spec still holds. The run posts the entry
before it plans. `CLASS: review` goes to the mechanical-or-semantic read.
`CLASS: semantic-stop` stops.

## The report

One screen, before you act:

```
DRIFT: <spec path>
BASE: <short sha>, <n> commits over <paths>
CLASS: mechanical | semantic
MOVED: <up to three paths>
DECISION: <the spec line the code contradicts>
NEXT: <one command>
```

Name the chronicle result for the class in that report.

## What this never does

- Never edits a spec without a yes.
- Never writes a plan and never executes one.
- Never compares against `origin/main`. A skill cannot assume a remote exists.
- Never plans from a spec whose class is semantic.

## If the caller cannot install this skill

Each caller carries its own fallback. `writing-plans` keeps a copy in `spec-drift.md`.
`executing-plans` carries three git commands inline. A missing skill degrades to a manual
check, never to no check.
