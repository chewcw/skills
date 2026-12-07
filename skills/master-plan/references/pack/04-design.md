# 04-design.md


````markdown
# Design

<Solution design at the level the receiving team cannot guess: flows, states, permissions, limits,
how stored data moves, and how the release comes back out. Screens are optional; a backend change
states `[N/A — no UI surface]` instead of leaving the section out. Every list the rest of the
pack can cite carries ids: flows in their headings (`F1 - name`), state rows (`ST#`), screen
rows (`SC#`), and edge-case bullets (`E#`). An id is allocated once across the whole pack, so
`ST1` in the screens table is a defect, not a spelling.>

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

| ID | State | Entered when | Exits to | Visible to |
|---|---|---|---|---|
| ST1 | pending | created | paid, failed | requester |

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

A payload schema or a seed fixture is text, not a picture: when the delivery pins a JSON
Schema or a fixture the receiver loads, carry it as a fenced `json` block in this section
beside the table, with one sentence saying what loads it and what validates against it. The
block lives inside the pack on purpose, so the seal covers it and the changelog diff shows
it. Binary test media are receiver-owned: the pack states the caps, `06 § Proof of handoff`
verifies them, and the repository carries no media files.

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
requests racing on the same row produce. Each bullet carries its `E#` id inline, so a PROOF
exercise can point at the case without quoting it.>

- **E1 — <case>.** <expected behaviour>

## Screens

<One row per screen this delivery adds or changes, for each UI surface the delivery touches.
The row is the definition: where no Figma file or image exists, the receiver builds the
screen's first version from it. Every row traces to a step in § Flows or a requirement in
`02`; a screen no flow reaches and no requirement asks for is invented. `[N/A — no UI
surface]` when nothing visible changes. Never invent a screen.>

| ID | Screen | Purpose | Reached from | Primary action | States | Status | Design link |
|---|---|---|---|---|---|---|---|
| SC1 | Invoice list | find and open an invoice, or start a new one | nav after sign-in | open a month | empty, error, no-permission | new | Figma `inv-v2` p3, or none — build from this row |
````

