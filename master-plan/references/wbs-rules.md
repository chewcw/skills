# WBS rules

The WBS is the part of the pack the receiving team estimates from. A WBS of activities produces a task list nobody can accept. A WBS of deliverables produces work packages with owners and acceptance checks.

## Deliverable-oriented

Every node is a **thing that exists when the work is done**, named as a noun phrase. Not a verb phrase, not a stage, not a department.

| Wrong | Right | Why |
|---|---|---|
| Write the API | Invoice API | A verb is an activity; the noun is what exists afterwards |
| Testing | Invoice API test suite | "Testing" never ends and has no acceptance |
| Phase 2 work | Payment reconciliation | Phase is an attribute of a work package, not a work package |
| Backend team tasks | Payment provider client | Team names change; deliverables do not |
| Implement error handling | Payment failure runbook and retry policy | The artifact is what gets accepted |

The verb test: if you cannot point at the thing at the end and check it, it is not a node.

## Levels and size

- **Three to five levels.** Level 1 is the initiative. Leaves are work packages.
- **One owner role per work package.** Two owners means it is two work packages.
- **Five dev-days maximum.** Above that, split it. The 8–80 rule is the same idea in hours: below 8 you are managing, above 80 you cannot estimate.
- **Estimate as a number or a range**, in dev-days, for one competent person. Not "M" or "large" unless the calibration answer (Q6) says the team estimates that way, and then say so.
- **Every work package has an acceptance line** a person can run or observe.

## The 100% rule

Children sum to exactly the parent. No missing child, no child that belongs elsewhere, no double-counting between parents.

Check by asking, for each parent: if every child is complete, is the parent complete? If yes, and nothing is left over, the decomposition holds.

Two corollaries that catch most real mistakes:

- **A work package traced to no requirement is an orphan.** Either a requirement is missing from `02`, or the work is unnecessary. Both are findings.
- **A requirement traced to no work package is a coverage hole.** The receiving team will not quote work they cannot see, and will bill it later as a change.

## Enablers

Infrastructure and setup do not map to a user-visible requirement. They are allowed, tagged `[ENABLER] for WP-n`, and must still carry an acceptance line.

- Good: `WP-1.1.2 — CI pipeline for invoice service. [ENABLER] for WP-1.2.1. Acceptance: merge to main runs tests and deploys to staging.`
- Bad: `WP-1.1.2 — Project setup.` No target, no check, and it becomes the work package that absorbs every unbudgeted hour.

An enabler that enables nothing in this pack is scope creep.

## Decomposition order

Pick one order per initiative and stay in it. Mixing orders produces overlapping bundles.

| Order | Use when | Level 2 looks like |
|---|---|---|
| By deliverable | product work, the usual choice | Invoice API, payment client, admin screen |
| By phase | the phases have genuinely different deliverables | Pilot, general availability |
| By subsystem | several teams own separate systems | Web app, batch job, data store |
| By release | the releases differ in audience | Internal, partner, public |

Never decompose by activity ("design, build, test"), by team, or by file. Those are how the work is organised, not what it produces.

## Phases

- A phase is **independently demonstrable**. If it cannot be shown working on its own, it is a fragment of a phase.
- A phase has **exit criteria** a person can check, not a status word.
- A work package belongs to **exactly one phase**.
- Phase dependencies are stated as order, never as dates. The pack carries no calendar.

## Dictionary fields

All nine are mandatory. The validator fails a work package with an empty one.

| Field | Content | Failure it prevents |
|---|---|---|
| `WP` | the id | orphans and double counting |
| `Title` | noun phrase | activity decomposition |
| `Traces` | `R#` list or `[ENABLER] for WP-n` | scope holes, gold plating |
| `Owner` | one role, not a name | two owners, no owner |
| `Estimate` | dev-days, number or range | unfalsifiable sizing |
| `Depends on` | `WP-` ids, or `—` | sequencing surprises in the quote |
| `Phase` | `P#` | work with no delivery point |
| `Acceptance` | a check a person can run | "done" meaning nothing |
| `Spec` | the `04` or `03` section that specifies it, e.g. `04 §F1` | a receiver who cannot find the design invents one |

## Self-check before the gate

1. Does any node start with a verb?
2. Does any work package exceed five dev-days?
3. Does every `R#` appear in some `Traces` cell?
4. Does every `WP-` trace to an `R#` or `[ENABLER]`?
5. Can each phase be demonstrated alone?
6. Does any work package have two owners or none?
7. Is every estimate a number or a range, with the calibration answer behind it?
8. Does every `Spec` cell name a section that actually exists and actually specifies the work?
9. Would a reader who has only `00` and the package's `Spec` section know what to build?
