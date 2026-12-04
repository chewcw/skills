# 00-index.md


```markdown
---
pack: <slug, lowercase-hyphen>
title: <initiative title, plain words>
status: draft | ready | handed-off
version: 1.0
date: YYYY-MM-DD
requester: <name or role>
tech_lead: <name, role, or DELEGATED>
source_artifacts:
  - <PRD v3 §2, ticket #41, call notes 2026-11-03>
questions_asked: <n>
---

# <Initiative title>

**Summary (30 seconds):** <what is being delivered, for whom, why now, in three sentences.>

**This pack is:** the agreed boundary, the requirement set, the solution shape, and the work breakdown.
**This pack is not:** an execution plan, a schedule, or a cost baseline.

## Read this if you are

A reading map is not a work map. The last two columns say what a reader is on the hook for and what they must leave alone; without them a delegating human reads all seven documents to find out, or reads none and asks. Every `R#`, `A#`, `D#`, `O#`, `P#`, and `WP-` named here must resolve in some document — the validator reports `INDEX_DANGLING` on the index as a whole.

| Role | Read | You decide | You build or accept | You must not decide |
|---|---|---|---|---|
| Requester | 01, 02, 06 | the boundary, and any change after the seal | the outcome | module layout (`D1`), provider choice |
| Architect | 01, 02, 03, 06 | internal structure and file layout (`D1`) | the component boundary | scope, provider choice |
| Implementer | 02, 03, 04, 05 | implementation inside the `Spec`, and how long each package takes | each work package | anything in `01 § Out of scope` |
| QA | 02, 04, 05 | test approach | acceptance evidence | scope, phase boundaries |

The implementer row is where sizing lives. It is theirs because they do the work; the pack
never states it, and the reader who needs it is told to produce it rather than to look for it.

## Decisions

What a reader owns before they hand anything on. Anything not listed here is decided, and a default means the pack moves without them. Mixed sources are fine: `A#`, `D#`, `O#`, a pinned row, or a plain acceptance.

| # | Decision or acceptance | Who owns it | Default if unanswered | Where |
|---|---|---|---|---|
| 1 | <the boundary, or a technical choice the pack leaves open | <role> | <what the pack does without them> | <A1, D1, O1, or a doc number> |

## Load-bearing assumptions

<Two or three `A#` whose failure changes the most work. Not every assumption: the ones a reader
of this page alone would want to know the plan rests on. Each names what breaks, so the reader can
decide whether to answer it before the work starts.>

- `A1` — <the assumption, in the words of 01>. If wrong: <what breaks>.

## Vocabulary

<Ten terms at most, one line each, and only words whose meaning is narrower inside this
initiative than outside it. A word that means what it says needs no row. This page is the only
document every role reads, so it is the only place a shared definition can be found without
opening another file.>

| Term | Here it means |
|---|---|
| invoice | <the monthly statement, not the line item: one invoice holds many lines> |
| line item | <one charge on an invoice, the unit the API returns> |

## Where things live

<The landmarks a receiver's first session needs, one line each: the repository or repositories,
the tracker board, the dashboard or log search, and the staging URL. The seven documents
describe the system; this is the only place that says where to find it. Write `[N/A — none yet]`
when the delivery has no home yet, and name the home when it exists.>

- Repository: <path or URL, and which part of the delivery lives where>
- Tracker: <board or project name>
- Dashboards and logs: <where the receiver looks when something is wrong>
- Staging: <URL, and who has access>

## Changed since the last seal

<One line naming the ids this version moved, so a returning reader starts there instead of
reading all seven documents again; the full list is in `CHANGELOG.md` at the initiative root.
The first version writes `[none - first seal]`. This section is a pointer, not a copy: it never
restates a change the changelog explains.>

## Hand this to an agent

<A paste-able block, ten lines at most: what to read, what to build, what proves it, what not to touch, and when to stop and ask. This is the block a delegating human actually needs; without it they write their own and lose the boundary.>

```
Read <path>/00-index.md, then 02, then <WP-id> in 05.
Build only <WP-id>. Its spec is <04 §…> and <03 §…>.
Done means: <the acceptance cell> passes and you show the command output.
Do not touch <01 §Out of scope / the forbidden list>. Stop and ask if a fact you need is in neither 03 nor 04.
```

## Phases

| Phase | Outcome | Work packages |
|---|---|---|
| P1 | <one line> | WP-1, WP-2 |

## Trace summary

- Requirements: `n` · covered: `n` · uncovered: `0`
- Work packages: `n` · enablers: `n` · phases: `n`
- Assumptions: `n` · Open questions: `n` · Delegated decisions: `n`

## Start here

<One sentence telling the receiving team what to do first.>

## What you owe back

<One line on what the pack expects from the receiving side before and during the build: their own
sizing, their spec, the proof-of-handoff exercises in 06, and a written confirmation of anything
in 06 § Handoff acceptance they disagree with. A receiver who owes nothing answers nothing.>
```

