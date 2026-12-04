# Pack format

Seven documents, one generated file (`pack.json`), one seal per approved version. Column **names** are the contract: the validator finds every table by its headers, so renaming one fails the gate. Adding a column passes, unless it is a sizing column — see below. Keep the names below exactly.

**No sizing anywhere in the pack, and capacity is not sizing.** No estimate column, no dev-day
total, no duration, no schedule, no budget, no headcount. The receiving team sizes the work; the
pack gives them the scope, the acceptance checks, and the design sections they size it from. The
validator reports `ESTIMATE_IN_PACK` on a sizing column, a sizing heading, or an effort written
in days, weeks, or points, so this is checked rather than trusted.

Capacity is a design input and stays: `2.1M rows`, `50 rps`, `400 ms p95`, a 90-day window, a
retention period. Those are what the receiving team sizes from, so deleting them to stay clear
of `ESTIMATE_IN_PACK` costs the receiver the one number they need.

**The text is the record; a picture is a view of it.** A graph-shaped section carries a `mermaid`
block for the human who reads shape rather than rows. Every node, participant, and state drawn
in that block is named in the prose beside it, so a reader who cannot see the picture loses
nothing, and the agent that reads only the text has the same facts. `DIAGRAM_MISSING` asks for
the block and `DIAGRAM_DRIFT` reports a block that has drifted from the text in either
direction.

Naming: `NN-<topic>.md`, numbered from `00`. One idea per document. A reader should be able to read only `00-index.md` plus the one document their role needs.

A document may be `[N/A — reason]` when the initiative genuinely has no such content: `00`, `01`, `03`, and `04` can, and the validator only reports a document that is *absent*. `02`, `05`, and `06` never can — they are the handoff, and a pack without them hands over nothing.

A section whose content is a graph carries a picture in the same document, as a fenced `mermaid` block. The picture is not a separate file: it is text inside the authoritative document, so the seal covers it, the changelog diff shows it, and no regeneration step can leave it behind. The table is the record; the picture is how a reader gets the shape without rebuilding it. Where both exist, the validator compares them.

Every section whose parts have arrows between them carries the pair, at a low bar: `03 § Context` at two or more components, `03 § Runtime` when a scenario crosses a component boundary, `03 § Deployment` at two or more environments, `03 § Auth` when more than one party is named, `04 § Flows` at two or more steps, `04 § States` at two or more states, and `05 § Sequence` when two or more packages depend on something. In every one of these the bullets come first and the block second, so the text reader and the picture reader finish with the same facts. The exception is stated, not silent: a section that holds a single part, or nothing to draw, writes one line saying so, and the validator accepts that line in place of the block.

## Layout

```
docs/plan/<YYYY-MM-DD>-<initiative>/
  CURRENT                      the live version, its seal hash, who approved it
  v1.0/                        00…06 + pack.json — sealed and read-only
  v1.0.sha256
  v1.1/                        next approved state, edited copy
  v1.1.sha256
  CHANGELOG.md                 was → now, reason, ids and phases touched
  CHANGELOG.diff               diff -ruN -x pack.json v1.0 v1.1
  handoff-briefing.html        optional one-page briefing, unsealed, rebuilt freely
```

The version folder is the pack. The validator is given the version folder, never the initiative root. `CURRENT`, `CHANGELOG*`, `handoff-briefing.html` and the `.sha256` files sit outside it and are never sealed.

The briefing is a picture of the pack, never a source of it. It carries no fact the numbered documents do not, so a stale briefing is a nuisance and not a correctness fault. Rebuild it when `CURRENT` changes, or delete it. Do not cite it, do not seal it, and do not let a reader treat it as the record.

`CURRENT` is the only file a newcomer needs to read first:

```
current: v1.1
sealed: 2026-12-11
approved by: J. Wu
seal: <sha256 of v1.1.sha256>

previous (audit / diffs):
  v1.0  sealed 2026-12-03  v1.0.sha256  see CHANGELOG.diff
```

Copy a version with `cp v1.0/[0-9][0-9]-*.md v1.1/`, never `cp -r`. Folder names are not sorted; `CURRENT` is authoritative (`v1.9` sorts after `v1.10` as text). Keep the `version:` field in `00-index.md` equal to the folder name, and set it before sealing.

## `00-index.md`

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

## `01-scope-statement.md`

```markdown
# Scope statement

## Problem
<One paragraph. Who is affected, what they do today, what it costs them. No solution words.>

## Outcome
<What is true after delivery that is not true now. Measurable where possible, and a measurable
outcome names how the number is read after delivery: the measure, who reads it, and when. A
number nobody reads is a wish with a digit in it.>

## Current state

<What is true today, before the change. Three bullets, and no more: this is not a history of the
problem, it is the baseline the receiver would otherwise have to reconstruct. A receiver replacing
a flow needs to know which current behaviours must survive, or they rebuild the wrong half.>

- **Who uses it now.** <the people, and how many of them there are>
- **What exists now.** <the systems and the manual steps that make the outcome work today>
- **What must keep working.** <the behaviour a receiver may not break, even where it is unloved>

## In scope
- <Deliverable noun phrase. One per line.>

## Out of scope
<Must contain at least one line. An empty list reads as "everything is possible".>

| Not doing | Reason |
|---|---|
| <thing> | <why: cost, phase 2, not needed for the outcome, decided against on <date>> |

## Deferred
| Deferred | Revisit when |
|---|---|
| <thing> | <the trigger, not a date> |

## Constraints

<Limits on the solution, not on the project: a platform, a standard, a signed contract, a data-residency rule. A delivery date, a budget, or a headcount is not a constraint — do not record one.>

| Kind | Value | Hard or soft |
|---|---|---|
| Compliance | <standard, or none> | hard |
| Platform | <existing system or data model that stays> | hard |
| Vendor / licence | <named contract or dependency> | hard |
| Data residency | <where the data may live> | hard |

## Assumptions

| ID | Assumption | If wrong | Lands in |
|---|---|---|---|
| A1 | <statement> | <what breaks: scope, contract, design, a phase> | WP-2.1, §Constraints |

## Authority

| Role | Person | Power |
|---|---|---|
| Accepts delivery | <name> | signs off phases |
| Approves scope change | <name> | sole authority after seal |
```

## `02-requirements.md`

```markdown
# Requirements

Priority: `M` must, `S` should, `C` could, `W` won't (this delivery).

| ID | Requirement | Priority | Acceptance criterion | Source |
|---|---|---|---|---|
| R1 | <the system does X for Y> | M | <observable check a tester can run> | PRD §2.1 |

## Non-functional targets

| ID | Kind | Target | Source |
|---|---|---|---|
| R20 | latency | p95 < 400 ms at 50 rps | ticket comment, 2026-11-02 |
| R21 | availability | 99.5% monthly | assumption A3 |

Non-functional requirements carry `R#` ids too. They are requirements, not decoration.

## Requirement notes

<Only where a requirement needs a paragraph. Keep it short; the acceptance criterion is the contract.>
```

## `03-architecture.md`

```markdown
# Architecture

Scope: contracts and boundaries. Internal structure is delegated, see 06.

## Context

<One bullet per call, direction and what crosses the boundary. Then a `mermaid` block. Bullets first, because
the text is what an agent reads and the picture is what a human scans: a picture that carries an edge the
bullets do not is a fact only one of the two readers has.>

- <caller> reads <component>, and nothing crosses but the request.
- <component> charges <external system>, and the idempotency key crosses with it.

```mermaid
flowchart LR
  a[<caller>] -->|read| b[<component>]
```

<Two or more components and no block is `DIAGRAM_MISSING`. A box that no bullet names is
`DIAGRAM_DRIFT`, so the block is read against the prose rather than beside it.>

## Components

| Component | Responsibility | Owns data | New or existing |
|---|---|---|---|
| <name> | <one sentence> | <entity names, or none> | new |

## External contracts

| System | Direction | Operation and payload shape | Auth | Failure mode | Limits |
|---|---|---|---|---|---|
| <vendor> | out | `POST /v1/charge {amount, currency, ref}` | api key | <retry, queue, fail closed> | 10 rps |

## Data

| Entity | Owner | Key fields | Retention | Personal data | New or existing |
|---|---|---|---|---|---|
| Invoice | billing service | id, customer_id, amount, status | 7 years | yes | existing |

<`New or existing` is what lets the gate ask the migration question: an entity that already
holds rows and changes shape needs `04 § Migration`, a new one does not.>

## Auth

<Who authenticates, how, what a token carries, what is checked where. When more than one party is
named, issuer, service, or caller, the hops are a graph: write them as bullets and draw the pair.
A single party that checks its own token is three sentences and the stated exception, one line
saying so.>

- <the caller authenticates against <issuer> and receives a token carrying the partner id and a scope>.
- <component> checks the scope against the partner id on every read, so a cross-partner read fails at
  the component rather than at the gateway>.

```mermaid
sequenceDiagram
  participant C as caller
  participant I as issuer
  participant A as component
  C->>I: authenticate
  I-->>C: token
  C->>A: request with token
  A->>A: check scope
```

<Name where the check happens. "Validated at the gateway" and "validated in the service" differ in
what a second caller can reach, which is the fact this section exists to settle.>

## NFR numbers

| Property | Target | Source |
|---|---|---|
| p95 latency | 400 ms | R20 |

## Runtime

<Calls that cross a component boundary, one short paragraph per scenario, then one block.>

**Charge created.** The user submits a payment; the web form posts to the api; the api writes a
pending charge, enqueues the job, and answers 202. The queue worker calls the vendor with an
idempotency key and writes the receipt back to the same row. A vendor timeout is retried twice,
then the job parks for a human with the charge id in the log. The user sees `pending` until the
receipt lands.

```mermaid
sequenceDiagram
  participant U as user
  participant A as api
  participant Q as queue
  participant V as vendor
  U->>A: POST /v1/charges
  A->>Q: enqueue charge
  Q->>V: POST /v1/charge
  V-->>Q: receipt
```

<The paragraph names the trigger, each hop, what must hold, and what happens on failure. The
block shows the shape. Every participant is a component from § Components or a system from
§ External contracts, so a reader can resolve every lane in the picture. A scenario that never
leaves one component is the stated exception, one line saying so. Timeouts and retry counts stay
in the prose: the picture cannot carry a number the reader has to act on.>

## Deployment

<Where it runs, what scales, how a change reaches it, one bullet per environment, then one block
of the topology.>

- **prod.** <runtime, scaling unit and its floor, storage, release mechanism, reversal>
- **staging.** <same image at smaller size, where its data comes from>

```mermaid
flowchart LR
  user[user] --> alb[load balancer]
  alb --> api[api task]
  api --> pg[(database)]
```

<Each bullet names a role or a pipeline, never a count of people. This says what the platform
allows; `04 § Release and rollback` says what this change does with it. One environment and one
process needs no block: say so in the bullet and move on.>

## Alternatives considered

<What else was on the table and why it lost, one bullet per option a competent reader would have
proposed. Each bullet names the trade-off it accepts, not only the reason it lost, and cites an
`R#`, a document section, or an `A#`. Two bullets minimum when § Pinned decisions holds a
technical choice. `[N/A — every technical decision here is a constraint from 01 § Constraints]`
is valid, and names the constraint.>

- **<option>.** Rejected. <why it lost>. Accepted cost: <what the chosen option costs instead>.

## Pinned decisions

<Pinned means expensive to reverse. Every row cites a source or it is an assumption.>

| Decision | Source |
|---|---|
| Single tenant per deployment | PRD §1.4 |
| Vendor X for payments | A5 |

## Cross-cutting concepts

<Concerns that show up in more than one component. One bullet per concern, the concern name
first, then the mechanism or the file that enforces it. "Standard practice" says nothing.
`[N/A — reason]` per concern is fine; a concern that applies in exactly one component belongs
in 04.>

- **Logging.** <one JSON line per request, request id propagated, no personal data>
- **Errors.** <the classes, and what each maps to>
- **Config and secrets.** <where they come from, and what must never enter the image or the repo>
- **Retry and timeout budget.** <attempts, per-attempt limit, total, then what>
- **Migrations.** <forward only or reversible, and when they run relative to the new image>
- **Audit trail.** <who writes what, where>
- **Caching.** <what is cached, or `[N/A — reason]`>
- **Time.** <which clock, which zone, how it is rendered>
- **Metrics and alerts.** <what is measured, where it is published, and what pages a human. A delivery nobody measures is a delivery whose failure is found by a caller>
- **Personal data.** <what personal data the delivery touches, where it may go, and where it must never go; `[N/A — none]` when the store holds none beyond an id>
- **i18n.** <`[N/A — single locale]`, or where the copy lives>

## Known limitations

<What is already broken or unsupported in the area this delivery changes. `§ Risks` looks forward;
this looks back. A defect the receiver inherits silently becomes their defect, and it surfaces in
their first release with their name on it. `[N/A — nothing in this area is degraded]` is a valid
body.>

- **<the defect or unsupported path>.** <what it does, and what a receiver should not assume works>
- **<the debt>.** <where it is, and whether this delivery is expected to touch it>

## Delegated
<One line pointing at `06-delegated-and-open.md`. Do not restate the list here.>
```

## `04-design.md`

```markdown
# Design

<Solution design at the level the receiving team cannot guess: flows, states, permissions, limits,
how stored data moves, and how the release comes back out. Screens are optional; a backend change
states `[N/A — no UI surface]` instead of leaving the section out.>

A flow and a state set are graphs by definition: steps in order, states with ways out. So both carry the pair by default, a `mermaid` block above the table and the table for the detail, at two or more steps or states. A one-step flow is the stated exception, not a silent one: one line saying the flow has a single step. The validator cannot judge shape, so it counts rows; the author who writes the exception line owns the judgement.

## Flows

### F1 — <name>

```mermaid
flowchart LR
  user[user] -->|submits| form[api]
  form -->|validates| user
```

| Step | Actor | Action | System response | On failure |
|---|---|---|---|---|
| 1 | user | submits form | validates, returns 422 with field errors | show inline error |
| 2 | user | corrects the field | accepts, returns the created record | — |

## States

<A state set with two or more states draws its shape; the table below carries the detail. A single state writes the exception line instead.>

```mermaid
stateDiagram-v2
  [*] --> pending
  pending --> paid
  pending --> failed
```

| State | Entered when | Exits to | Visible to |
|---|---|---|---|
| pending | created | paid, failed | requester |

## Permissions

| Action | anonymous | user | admin | service |
|---|---|---|---|---|
| create invoice | no | own only | any | yes |

## Rules and limits

| Rule | Value | Source |
|---|---|---|
| max line items | 100 | R4 |

## Interfaces

<The contract a caller implements against, for each interface this delivery adds or changes:
the method and path, the request fields, the response fields, and the error codes each failure
class maps to. `03 § External contracts` names the system and the payload in one line; this is
where the receiver finds the field list and the errors, so they do not guess a schema from a
sentence. `[N/A — no interface changes]` when nothing is exposed or consumed.>

| Method and path | Request | Response | Errors |
|---|---|---|---|
| `GET /invoices/{month}/lines` | `month`, `cursor`, `limit` | line items with a `next_cursor` | 422 month, 429 rate, 403 scope |

## Data shapes

<The shape a work package implements against, for each entity this delivery creates or changes:
field, type, null, unique or indexed, and the note that saves a wrong guess. `03 § Data` names
the entity and its owner in one row; this is where the columns live. An entity marked `new`
in `03 § Data` must be shaped here — `SHAPE_MISSING` says so when it is not. `[N/A — no stored
shapes to state]` when every entity keeps its shape and the delivery touches none.>

| Entity | Field | Type | Null | Unique / index | Notes |
|---|---|---|---|---|---|
| InvoiceLine | amount | decimal(12,2) | no | index on (invoice_id, month) | reconciles to the cent with the archive row |

## Failure and empty states

- Empty: <what a first-time user sees>
- Partial: <what happens when half the data source is unavailable>
- Slow: <what the UI or caller sees past the latency target>

## Migration

<`[N/A — no stored data changes shape or owner]` is the usual body. Fill it when data moves.
Volume is a design input: it decides batch size and rollback strategy, and it is not an
estimate.>

- **What moves.** <source becomes target, and what changes about it>
- **Volume.** <row count, and how many rows are expected to fail the mapping>
- **Backfill.** <batch size, whether it is idempotent, whether it is safe to run twice>
- **Validation.** <the check that proves the move worked, before the old side is retired>
- **Cutover.** <what must be true before the move completes, who calls go, and what happens
  between the last backfill batch and the switch>
- **Rollback.** <how the move is undone, and whether the old side stays readable>
- **Rollback trigger.** <the signal that calls the rollback, and who calls it; a mechanism with no trigger is a plan that fires only in a document>

## Release and rollback

<How this change reaches production and how it comes back out. The section the receiving team
reads before their first deploy.>

Release path: <flag, dark launch, old and new side by side, or one step>. Reversed by <the
mechanism>. <One line on whether any part of the change is irreversible.>

- **Rollback trigger.** <the signal that calls the reversal, and who calls it: a metric past a
  threshold, a failed smoke check, a named on-call role>
- **First deploy check.** <what the receiver looks at after the first deploy to know it worked:
  the log line, the metric, the smoke call. The proof exercises in 06 run later; this is what
  they watch on the day>
- **<change>.** <additive or breaking>. <what existing callers must do, and by when>.

## Edge cases

<Cases the flows and the state table hide: zero, duplicate, concurrent, boundary, wrong order,
wrong zone, wrong permission. One bullet each. Cheap now, a defect later. Every row in
§ Rules and limits that has a boundary gets a line here, and a concurrent case names what two
requests racing on the same row produce.>

- **<case>.** <expected behaviour>

## Screens

<Links to Figma or images, or `[N/A — no UI surface]`. Never invent a screen.>
```

## `05-phases-wbs.md`

```markdown
# Phases and work breakdown

## Phases

| Phase | Outcome | Exit criteria | Includes |
|---|---|---|---|
| P1 | <one demonstrable capability> | <check a person can run> | WP-1, WP-2, WP-3 |

A phase is independently demonstrable. If it cannot be shown working on its own, it is not a phase.

## WBS

Deliverable nouns. Three to five levels. Children sum to the parent.

```
1 <Initiative>
  1.1 <Deliverable>
    WP-1.1.1 <Work package>
  1.2 <Deliverable>
    WP-1.2.1 <Work package>
    WP-1.2.2 <Work package>
```

## WBS dictionary

`Spec` is the column that turns the dictionary into a delegation sheet: it says where the design for this package lives, so a receiver reads two sections instead of seven documents.

| WP | Title | Traces | Owner | Depends on | Phase | Acceptance | Spec | Consumes | Produces |
|---|---|---|---|---|---|---|---|---|---|
| WP-1.1.1 | Invoice schema and migration | R1,R2 | backend dev | — | P1 | existing rows migrate with zero loss; rollback tested | 03 §Data, 04 §Data shapes | — | the `invoice` schema |
| WP-1.2.1 | Payment provider client | R3 | backend dev | WP-1.1.1 | P1 | sandbox charge succeeds; timeout retried twice then queued | 03 §External contracts | the `invoice` schema, a vendor sandbox | the `charge` call and its retry rule |
| WP-1.2.2 | Webhook receiver | [ENABLER] for WP-2.1 | backend dev | WP-1.2.1 | P1 | signature verified; replay rejected | 04 §States | the `charge` call, the signature scheme | the verified receipt event |

`Consumes` and `Produces` are what `Depends on` cannot say. Order is not the same as a contract:
two packages that must agree on a payload write it here, so the agreement has a place to live
other than one person's memory. A package that produces nothing outside itself writes `—`, and a
new row that says `—` in both columns is a package nobody needs. A consume resolves somewhere: a
produce of another row, a system in `03 § External contracts`, an entity in `03 § Data`, or a
dependency in `06 § External dependencies`. A consume that names no source of any of those is
`DANGLING_ARTIFACT`, because an input nobody supplies is discovered mid-phase.>

No estimate column and no total anywhere. Split a package when it holds two deliverables, two acceptance checks, or two owners — never because it "feels big". `[ENABLER]` names what it enables.

## Sequence

<Order only, never calendar dates. A `mermaid` block of the dependency graph once two or more packages depend on something, then the bullets that explain the non-obvious edges. A package drawn here but absent from the dictionary, or present there and absent here, is a gate finding.>

```mermaid
flowchart LR
  A["WP-1.1.1"] --> C["WP-1.2.1"]
  C --> D["WP-1.2.2"]
```

- P1 must exit before P2 starts.
- WP-3.1 depends on vendor sandbox access (`O2`).
```

## `06-delegated-and-open.md`

```markdown
# Delegated decisions and open questions

## Delegated

<Decisions this pack deliberately does not make. Named owner, and the phase by which it must be decided.>

| ID | Decision | Decides | Why delegated | By phase | Impact if wrong |
|---|---|---|---|---|---|
| D1 | module and file layout | receiving architect | internal, cheap to change | P1 | contained in one phase |

## Open

| ID | Question | Owner | Needed by | Blocks |
|---|---|---|---|---|
| O1 | is vendor rate limit 10 or 50 rps? | requester | 2026-12-01 | WP-1.2.1 throttle and retry policy |

## External dependencies

<Things to obtain that are neither an open question nor a work package: sandbox access, a signed
contract, a test account, DNS, a licence, a data extract. The difference from `O#` is that this is
known rather than unknown: someone has to hand it over, and the handover can be chased. Each names
an owner and the phase it must land by, because a dependency that arrives in the wrong phase is a
phase that cannot exit.>

| Dependency | Kind | Owner | Needed by phase | If late |
|---|---|---|---|---|
| <vendor sandbox account> | access | <name or role> | P1 | <the integration phase cannot start> |
| <signed data processing addendum> | legal | <name or role> | P2 | <production cutover is blocked, staging is not> |

## Risks

<Technical risks this pack carries, each with the phase whose work absorbs it. No probability score
and no severity maths: a number nobody measured is worse than a sentence. A trigger with no
mitigation is a worry and belongs in `O#` instead. A mitigation that is not phase-bound writes
`—` in `Phase`.>

| Risk | Trigger | What it breaks | Mitigation | Owner | Phase |
|---|---|---|---|---|---|
| <vendor sandbox is slower than production> | <the first end-to-end charge takes 6 s> | <the P1 exit check> | <measure once, then set the retry budget from it> | <name> | P1 |

## Change control

After the seal, this folder is read-only. A change is a new version folder: the numbered documents are copied forward, edited there, validated, approved, and sealed. The reason, the affected `R#` and `WP-`, and what each change does to the design go in `CHANGELOG.md` at the initiative root, beside the mechanical diff. No estimate delta: the pack never held a number to revise. Do not edit a sealed folder.

## Handoff acceptance

The receiving team confirms, in writing:

- every `R#` is understood, traceable to at least one `WP-`, and its `Verification` is agreed
- every `O#` blocking a phase they are starting has an answer or accepted risk
- the sizing is theirs, and the pack carries none — a disagreement about scope is recorded here, not silently absorbed

## Proof of handoff

<The exercises that turn "documents received" into "control accepted". The receiving team runs
them, the outgoing side observes but does not drive, each is proportionate to risk, and none of
them is the production step. Without these, nobody knows whether the pack describes the system
that was built. Required on a pack marked `ready` or `handed-off`.>

| ID | Exercise | Passes when | Owner |
|---|---|---|---|
| PROOF-1 | build from a clean checkout | <the documented command produces the image, with nothing uncommitted> | receiving dev |
| PROOF-2 | deploy a harmless change through the flag | <the running revision shows it, and the flag reverses it> | receiving dev |
| PROOF-3 | diagnose one failure from logs and the queue | <the receiver names the id, the class, and the retry count from the log alone> | receiving dev |
| PROOF-4 | run any backfill twice against a copy | <the second run changes no row> | receiving dev |
| PROOF-5 | rotate one secret | <dependent callers keep working> | receiving dev |
| PROOF-6 | answer one user question from the pack alone | <the answer cites a section, and nobody had to ask the requester> | receiving support owner |
```

## Changelog (`CHANGELOG.md` at the initiative root)

One file at the root, rewritten at each version transition so it always describes the newest one. Not sealed, not parsed by the validator, written for a human approver. Its `Files` and delta columns are checked against `CHANGELOG.diff` by the reader, which is why the diff is mandatory.

```markdown
# Changelog — audit log export

**From:** v1.0 (sealed 2026-12-03) · **To:** v1.1
**Reason:** <one paragraph>
**Approved by:** <name, authority from 01 § Authority>

| ID | Change | Rationale | Impact |
|---|---|---|---|
| R99 | added — audit log export, 90-day window | compliance request 2026-12-09 | new contract row in 03, new package WP-3.1 |
| R4 | withdrawn — webhook deferred | partner dropped webhooks from the contract | WP-1.2.2 removed, P2 exits on receipts only |
| WP-2.1.1 | withdrawn — served R4 | no R4, no receiver | P2 narrows to WP-2.1.2 |
| WP-3.1 | split into WP-3.1.1, WP-3.1.2 | two deliverables in one package | 03 §Data gains an export row |

**Phases affected:** P2 gains WP-3.1.1. **Files touched:** 00, 02, 03, 05.
```

A withdrawn requirement keeps its `R#` and keeps its row, with priority set to `W`, so the next reader sees that it was considered and dropped rather than never asked for. A withdrawn work package is deleted from the dictionary and named in the changelog.
