# 03-architecture.md


````markdown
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
Cite the ADR id as the Source when an ADR governs the decision.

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
````

