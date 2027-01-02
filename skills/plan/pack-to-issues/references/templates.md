# Templates

Fill each angle bracket field. Keep the headings in order.

## Epic template

Copy the pack rows into each section in pack order.

````markdown
# <initiative title> (<slug>)

## Pack ref

- Pack path: <pack path>
- Pack version: <pack version>
- Seal file: <seal file name>
- Source artifacts: <source artifacts from pack file 00>

## Phases

| Phase | Outcome | Exit criteria | Proof task link |
|---|---|---|---|
| <phase id> | <outcome> | <exit criteria> | <proof task link> |

## Published stories

| Work package | Issue link | Rung |
|---|---|---|
| <work package id> | <issue link> | <rung> |

## Pending work packages

| Work package | Phase | Title |
|---|---|---|
| <work package id> | <phase id> | <title> |

## Non-functional targets

| Requirement id | Kind | Target | Verification kind | Owning work packages | Proof task |
|---|---|---|---|---|---|
| <requirement id> | <kind> | <target> | <verification kind> | <owning work packages> | <proof task> |

## No-target reasons

- <quality category>: <reason from pack file 02>

## Open questions and dependencies

- <parked ticket>: <one line>
- <external dependency from pack file 06>: <one line>

## Pick next work

```
uvx --from chewcw-work-queue@latest work-queue list --stage agent:spec
```
````

## Story template

Copy the trace rows in full from the pack work package.

```markdown
# <work package id> <work package title>

## Outcome

<one paragraph from the work package deliverable and acceptance check>

## Boundary

Does: <spec section scope>
Does not do: <pack out-of-scope line that binds this work package>

## Depends on

- <dependency issue link>
- <dependency work package id> pending

## Traces

| Id | Requirement text | Target or acceptance text | Verification kind | Source |
|---|---|---|---|---|
| <id> | <requirement text> | <target or acceptance text> | <verification kind> | <source> |

## Pack ref

- Pack path: <pack path>
- Pack version: <pack version>
- pack: <slug>@<version> <work package id>
- work_package: <work package id>
- Phase: <phase id>
- Owner role: <owner role>
- Spec section: <spec section>
- Consumes: <consumes>
- Produces: <produces>
- Fit verdict: <fit verdict from the handoff fit_report>
```

## Proof template

List one row per check from pack file 06.

```markdown
# <phase proof title>

## Outcome

<one paragraph naming the phase exit criteria and the proof list source in pack file 06>

## Boundary

<checks in scope>
No code change rides in this ticket.

## Depends on

- <story issue link>

## Checks

| Check text | Pack source section | Verification kind | Evidence to record |
|---|---|---|---|
| <check text> | <pack source section> | <verification kind> | <evidence to record> |

## Pack ref

- Pack path: <pack path>
- Pack version: <pack version>
- Phase id: <phase id>
```

## Question template

Copy the question text in full from pack file 06.

```markdown
# <question title>

## Question

<open question text from pack file 06>

## Blocks

- <blocked work package or phase id>: <title>

## Pack ref

- Pack path: <pack path>
- Pack version: <pack version>
- Owner role: <owner role>
- Date needed: <date needed>
```

## Marker comment templates

Post one marker comment on each ticket.
The binding is `slug@version#WP` in prose. The marker line keeps the slug, version, and target as space-separated tokens for `scripts/markers.py`.

Epic marker comment:

```text
pack-epic: <slug>@<version> roadmap:<roadmap slug> release:REL-<n>
This epic tracks the sealed pack for <initiative title>.
Pack: <pack path> version <pack version>.
```

Story marker comment:

```text
pack: <slug>@<version> <WP-id> roadmap:<roadmap slug> release:REL-<n>
This story covers work package <WP-id> <work package title>.
Pack: <pack path> version <pack version>.
```

Proof marker comment:

```text
pack-proof: <slug>@<version> <P-id> roadmap:<roadmap slug> release:REL-<n>
This proof task checks the exit criteria for phase <phase id>.
Pack: <pack path> version <pack version>.
```
