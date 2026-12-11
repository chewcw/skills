---
name: spec-revalidate
description: Check whether a spec still describes the code before a plan is written or a sealed plan is claimed. Reads the spec's base commit and touched paths, then compares both against HEAD. Classifies the drift as mechanical or semantic. Use before planning, before claiming a sealed plan, or when a spec looks stale. Not for writing a spec, a plan, or a code fix.
compatibility: Requires work-queue on PATH or via uvx. Run with uvx --from chewcw-work-queue@latest work-queue
---

# Spec revalidate

One procedure, three callers. A planner asks whether a spec still holds before it writes a
task file. An executor asks the same question before it claims a sealed plan. A reviewer
asks it when a diff does not match the spec.

**Announce at start:** "I'm using the spec-revalidate skill to check this spec against the
current tree."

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

A plan with neither field is older than this check. Warn once and carry on. A run that
cannot compare anything must not stop.

## The check

`references/drift-check.md` holds the procedure. Read that file and follow it. Do not
restate it from memory.

It ends in one of three places: the spec still holds, a mechanical amendment needs a yes,
or the class is semantic and the run stops.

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

## What this never does

- Never edits a spec without a yes.
- Never writes a plan and never executes one.
- Never compares against `origin/main`. A skill cannot assume a remote exists.
- Never plans from a spec whose class is semantic.

## If the caller cannot install this skill

Each caller carries its own fallback. `writing-plans` keeps a copy in `spec-drift.md`.
`executing-plans` carries three git commands inline. A missing skill degrades to a manual
check, never to no check.
