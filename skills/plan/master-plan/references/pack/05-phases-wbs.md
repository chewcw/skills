# 05-phases-wbs.md


````markdown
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
````

Deliverable wording, level count, and when to split a package are `../wbs-rules.md`'s subject;
this page holds the format, not the rules.
