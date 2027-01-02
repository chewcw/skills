# Mapping rules

Read this file at the dry run and publish steps. Apply one row per case.

## Kind rules

| Case | Kind label |
|---|---|
| User visible requirement trace | `kind:feature` |
| Enabler mark | `kind:task` |
| Non-functional trace only | `kind:task` |
| Stated defect fix | `kind:bug` |

The approver can change any row in this table.

## Priority rules

| Case | Priority label |
|---|---|
| First phase stories | `priority:high` |
| Later phase stories | `priority:normal` |
| Proof tasks | No priority label |
| Parked tickets | No priority label |

## Phase order rule

Phases publish in pack order by default.
A later phase publish adds the prior proof task as a blocker on each story when the pack states a must-exit sequence.

## Dependency rule

A story moves to `agent:spec` only when each dependency work package has a ticket.
Else the story parks at `human:triage`.
Reason text: `waiting for <WP-id> ticket`.

## Fit park rule

The handoff `fit_report:` owns the fit count.
This file owns no counting rule.
A fit fail parks the story at `human:triage`.
Reason text: `too big for one spec: <WP-id> needs slicing`.
That text is the exact `WP_OVERSIZE` reason the handoff report prints.
Fit park beats the dependency park.
A fit fail parks even when each dependency has a ticket.
The epic body lists the story under open questions.

## Tracker stop rules

`TRACKER_OLD_VERSION_OPEN` stops the run.
Report the old-version open issue.
`TRACKER_AMBIGUOUS_OPEN` stops the run.
Report the competing open issues.

## Adoption rule

Adoption takes three conditions together.
The parent is an epic with no queue label.
The parent carries a `pack-epic:` marker.
The source carries a `pack:` marker.
`scripts/markers.py` evaluates all three conditions.
The handoff report owns create, adopt, and report-closed actions.

## NFR placement rules

| Verification kind | Placement |
|---|---|
| Test | Story body |
| Inspection | Story body |
| Analysis | Phase proof task |
| Demo | Phase proof task |

## No-target rule

A no-target reason line goes to the epic body only.
A `W` priority requirement goes to the epic body only.

## Proof close rule

Close a done proof task with `work-queue close --issue <n> --reason done --note <evidence>`.
Never pass a pull request flag.
The task carries no plan.

## Question park rule

A blocking open question parks at `human:question`.
An external dependency parks at `human:triage`.
Reason text names the pack path, the item id, and the blocked phase.
