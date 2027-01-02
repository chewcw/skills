# A filled set — MES at a three-plant manufacturer

Drawn from `evals/files/mes-concept.md`. Answers that a real run got from the user are in
square brackets. Everything else is the shape to copy. Four documents and one snapshot folder, no
dates, no stack.

## `docs/roadmap/mes/PROJECT.md`

```markdown
# Manufacturing execution — project definition

status: approved
revision: 2

## Vision
Production status and quality data come from the machines and the line, not from paper
travellers typed up after the shift.

## Users and today's process
| User | Today | Wants |
|---|---|---|
| Line operator | Paper traveller per batch, handwritten stop reasons | Log a stop in one tap |
| Shift supervisor | Spreadsheet per line, reconciled by hand | Trust one status board |
| Plant manager | Weekly meeting built from three spreadsheets | The meeting becomes a report |
| Quality engineer | Defects found a week late | See a defect while the batch is still open |

## In scope
Live machine status, batch position, downtime reasons, OEE for a line, shift and weekly report.

## Out of scope
Scheduling and finite-capacity planning. Maintenance management. Supplier quality. Machine
control (write-back to a PLC). Any plant outside the pilot until its data audit passes.

## Success
- The weekly production meeting runs from the report, with no manual reconciliation.
- A defect raised on a batch is visible before that batch closes.
- OEE for the pilot line is accepted by the plant manager as the number of record.

## Never
- Machine control: this system reads signals and never commands a line.
- A second copy of order or material master data: SAP owns it, this system reads it.
Why: two masters produce two truths, and the reconciliation becomes the product.

## Binding constraints
- Two in-house IT people, shared with plant infrastructure.
- No cloud contract; OT network is segmented.
- Modbus lines from 1998, register maps undocumented.
- Operations director expects a demo in spring. [This cuts REL-1; it does not date REL-2.]

## Assumptions
| Id | Assumption | Owner | Confirm by | Status | Superseded by | Reopened by |
|---|---|---|---|---|---|---|
| A-1 | A pilot line can be chosen without a works council decision | plant manager | before REL-1 build | - | - | - |
| A-2 | SAP read access via an existing interface suffices for orders | IT lead | REL-2 | - | - | - |

## Open questions
| Id | Question | Owner | By | Status | Superseded by | Reopened by |
|---|---|---|---|---|---|---|
| O-1 | Which plant and line is the pilot? | operations director | REL-1 definition | - | - | - |
| O-2 | Build or buy a commercial MES? | steering group | before REL-1 build | - | - | - |
```

## `docs/roadmap/mes/REQUIREMENTS.md`

```markdown
# Requirements

## Functional
| Id | Requirement | Acceptance criterion | Source | Release |
|---|---|---|---|---|
| RQ-01 | See the current state of every machine on a line | A tile changes within 5s of a machine state change | concept note | REL-1 |
| RQ-02 | Record a downtime reason per stop | A stop has one reason from a fixed list, entered at the line | concept note | REL-1 |
| RQ-03 | Locate an open batch on the line | A batch number returns its current station and last event | concept note | REL-1 |
| RQ-04 | Produce the weekly production report | Report matches the shift records for the same week | plant manager | REL-2 |
| RQ-05 | Calculate OEE per line per shift | Figure equals the manual calculation for a test week | plant manager | REL-2 |
| RQ-06 | Raise a quality defect against a batch | A defect reaches the quality queue before batch close | quality engineer | REL-3 |
| RQ-07 | Read orders and materials from SAP | Order number resolves to material, quantity, due date | IT lead | REL-2 |
| RQ-08 | Feed quality results back to the line | A released batch shows its result on the line screen | concept note | REL-3 |

## Non-functional
| Id | Target | Value |
|---|---|---|
| N-01 | Signal freshness on the status board | ≤ 5s at p95 |
| N-02 | History retention for batch events | 3 years, queryable |
| N-03 | Availability during shift hours | 99.5%, planned maintenance excluded |
| N-04 | Recovery point after a host failure | ≤ 15 min of events |
| N-05 | Operator stop entry | ≤ 3 taps on a shop-floor device |

## Capability map
| Id | Capability | Makes possible | Requirements |
|---|---|---|---|
| C-01 | Line status | One screen that reflects the line now | RQ-01, RQ-03 |
| C-02 | Downtime capture | Stops attributed, not reconstructed | RQ-02 |
| C-03 | OEE and shift reporting | The weekly meeting runs from data | RQ-04, RQ-05 |
| C-04 | Quality loop | Defects caught while the batch is open | RQ-06, RQ-08 |
| C-05 | Order context | A batch is understood against its order | RQ-07 |
```

## `docs/roadmap/mes/ROADMAP.md`

```markdown
# Roadmap

slug: mes
revision: 3
status: approved

## Foundations
| Id | Foundation | Unblocks | Home |
|---|---|---|---|
| F-01 | Pilot-line signal acquisition, both protocols | C-01, C-02, C-03 | inside REL-1 |
| F-02 | Identity and role model for shop-floor and office users | every release | inside REL-1 |
| F-03 | SAP order read interface | C-05, C-03 | inside REL-2 |
| F-04 | Event history store | C-03, C-04 | inside REL-2 |

## REL-1 — The line is visible
**Objective** A supervisor opens one screen and sees the pilot line as it is, and a stop has a
reason, entered at the line.

**Delivers** C-01, C-02; F-01, F-02.

**Depends on** O-1 (pilot line named), F-01 signal audit, O-2 build-or-buy decided.

**Exit criteria**
- Every machine on the pilot line appears with a state that changes with the machine.
- A stop appears on the board with the reason an operator chose, within one shift.
- The supervisor uses the board instead of the line spreadsheet for one week.

**Not in this release** OEE, reporting, SAP orders, any second line, quality capture.

## REL-2 — Numbers we trust
**Objective** OEE and the weekly report come from captured events, and a batch is read against
its order.

**Delivers** C-03, C-05; F-03, F-04.

**Depends on** REL-1, F-03 interface, A-2 confirmed.

**Exit criteria**
- OEE for the pilot line equals the manual calculation for a test week.
- The weekly report is produced with no manual reconciliation.
- A batch number resolves to its order, material and due date.

**Not in this release** quality capture, other plants, alarm routing.

## REL-3 — The quality loop
**Objective** A defect is raised against an open batch and its result returns to the line screen.

**Delivers** C-04. **Depends on** REL-2 (batch context, event history).

**Exit criteria**
- A defect reaches the quality queue before the batch closes.
- A released batch shows its result on the line screen without a manual step.

**Not in this release** Alarm routing, a second plant, a second quality workflow.

## Sequence rationale
REL-1 first because the undocumented Modbus registers are the one unknown that can change the
shape of the programme; it is also the demo the director asked for. REL-2 before REL-3 because a
defect needs a batch and a history to attach to.

## Parallel tracks
C-03's report templates can be specified while REL-1 is built, against REL-1 events. Plant 2's
signal audit can run in parallel from the start and does not block REL-1 or REL-2.

## Changelog
### Revision 3 — approved
Moved quality capture from REL-2 to REL-3; OEE needed the history store first. Affects REL-2,
REL-3.
```

## The same roadmap at revision 4, after REL-1 shipped

Three months on, REL-1 went out. Two exit criteria passed and the third did not.
Record it with `--record-shipped`, never by hand. The command writes one `As built` line
and one `Disposition` per item that shipped short. Every other line below is the line that was approved.

```
docs/roadmap/mes/history/
  rev-01.md   rev-02.md   rev-03.md   rev-04.md
```

```markdown
# Roadmap

slug: mes
revision: 4
status: approved

## REL-1 — The line is visible
**Objective** A supervisor opens one screen and sees the pilot line as it is, and a stop has a
reason, entered at the line.

**Delivers** C-01, C-02; F-01, F-02.

**Depends on** O-1 (pilot line named), F-01 signal audit, O-2 build-or-buy decided.

**Exit criteria**
- Every machine on the pilot line appears with a state that changes with the machine.
- A stop appears on the board with the reason an operator chose, within one shift.
- The supervisor uses the board instead of the line spreadsheet for one week.

**Not in this release** OEE, reporting, SAP orders, any second line, quality capture.

**As built** 2026-01-12 — the board, stop capture and both foundations shipped. Exit criteria
1 and 2 pass, 3 fails: the supervisor ran the board and the line spreadsheet side by side.
**Disposition** C-02 — re-homed to REL-2, with the report that gives the board a reason to
replace the spreadsheet.
```

`history/rev-04.md` is a copy of that file, changelog and all.
`history/snapshots.sha256` carries its hash line.
The command writes the two appended lines. It writes no other change inside the approved block.
The next release order follows what actually happened. It does not follow a rewritten block.

```markdown
## Changelog
### Revision 4 — approved
REL-1 shipped without exit criterion 3. C-02 re-homed to REL-2. Affects REL-1, REL-2.
### Revision 3 — approved
```

## `docs/roadmap/mes/DECISIONS.md`

```markdown
# Decisions

## Deferred
| Id | Decision | Owner | Settle by | Constraint carried | Status | Superseded by | Reopened by |
|---|---|---|---|---|---|---|---|
| D-1 | Build or buy a commercial MES | steering group | before REL-1 build | Custom is assumed, not decided | - | - | - |
| D-2 | Signal acquisition: edge gateway per line, or a plant historian | IT lead | REL-1 build | Must read OPC-UA and Modbus | - | - | - |
| D-3 | History store and retention implementation | technical owner | REL-2 build | N-02, N-04 | - | - | - |
| D-4 | Shop-floor device and its operating environment | plant manager | REL-1 build | N-05, three taps | - | - | - |
| D-5 | Hosting inside the OT network or a segmented cloud account | IT lead | REL-1 build | No cloud contract today | - | - | - |

## Settled
| Id | Decision | Date | Source | Status | Superseded by | Reopened by |
|---|---|---|---|---|---|---|
| — | SAP stays the master for orders and materials | — | project definition, Never | - | - | - |
```

## What this example deliberately lacks

No database, no framework, no vendor, no month, no dev-day, no team size, no budget. Every one
of those is either a `D-` or absent. That absence is the point: the roadmap's job is to make the
release order obvious and to leave `master-plan` something worth planning.
