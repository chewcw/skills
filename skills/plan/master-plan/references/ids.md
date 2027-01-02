# IDs and traceability

Every statement a builder might act on gets an ID. IDs are the reason a pack can be checked instead of trusted.

## The set

| ID | Lives in | Means | Mandatory fields |
|---|---|---|---|
| `R#` | `02-requirements.md` | a requirement, functional or non-functional | priority, acceptance criterion, source |
| `WP-n.n.n` | `05-phases-wbs.md` | a work package, the leaf of the WBS | traces, owner, depends on, phase, acceptance, spec |
| `A#` | `01-scope-statement.md` | an assumption the plan rests on | statement, if wrong, lands in |
| `O#` | `06-delegated-and-open.md` | an unanswered question | owner, needed by, blocks |
| `D#` | `06-delegated-and-open.md` | a decision handed to the builder | decides, why, by phase, impact |
| `P#` | `05-phases-wbs.md` | a phase | outcome, exit criteria, includes |
| `F#` | `04-design.md` | a flow, in its `§ Flows` heading | name |
| `ST#` | `04-design.md` | a state row in `§ States` | entered when, exits to |
| `SC#` | `04-design.md` | a screen row in `§ Screens` | purpose, status |
| `E#` | `04-design.md` | an edge-case bullet in `§ Edge cases` | expected behaviour |

## Namespace map from the roadmap

| Roadmap id | Pack id | Notes |
|---|---|---|
| `RQ-` and `N-` | `R#` | mapped in the `00` frontmatter `id_map` |
| `D-` | `D#` | deferred decisions keep their meaning |
| `O-` | `O#` | open questions keep their meaning |
| `A-` | `A#` | assumptions keep their meaning |
| `C-` and `REL-` | roadmap-local | no pack form exists |

Source `new` in `id_map` declares a new requirement.
It has no roadmap source row.

## Numbering rules

- The shape is a pattern, not a style: `R1`, `A3`, `WP-1.2.1`. Never `R-1`, never `R01`. `R01`
  and `R1` would be two ids for one requirement, so the next version reads as one requirement
  dropped and another added. The gate reports both forms as `BAD_ID`.
- `R1`, `R2`, … sequential, allocated once, never reused and never renumbered. A requirement dropped in a later version keeps its number, keeps its row, and gets priority `W` with the reason in `Source`.
- `A#`, `O#`, `D#`, `P#`, `F#`, `ST#`, `SC#` and `E#` are allocated the same way, each from
  `1` in its own namespace.
- A number belongs to one row. Two rows with `R4` is `DUPLICATE_ID`: the second row is ignored,
  so the number would point at different text in `02` than in every document that cites it.
- `WP-` numbering follows the WBS position: `WP-2.3.1` is the first child of `WP-2.3`. Splitting a work package creates `WP-2.3.1` and `WP-2.3.2`. It does not renumber its siblings.
- A changelog entry allocates new IDs from the next free number and cites the old one. A reserved block
  (`R20`–`R29` for non-functional targets, say) is allowed, provided no number is ever reused
  and the block is declared in `02`. Ascending allocation is not enforced by the gate.
- Versions are `v<major>.<minor>` folder names. A withdrawn requirement is `W`, never deleted and never renumbered. The id must still resolve when an older changelog cites it.

## Namespaces

Ten prefixes, ten independent namespaces. `A1` and `D1` are different items, each numbered from
`1`, and neither shares a number with `R`. A token is unique across the whole pack, not only
inside its table: the gate merges every registry's allocations, and a token claimed twice
anywhere in the seven documents is `DUPLICATE_ID`. A token of one shape filed in another
registry's table — `S1` in a states table, `R3` on a flow heading — is `BAD_ID` naming the
namespace that owns it.

- **An item is owned by exactly one category.** The other categories point at its id instead of
  restating it: a pinned decision cites `R20`, an assumption names the `WP-` it lands in, an open
  question names the `WP-` or `P#` it blocks.
- **The pin/delegate/assume/unknown test picks the owner.** Something you cannot cite is an `A#`
  even when you would rather it were a pinned decision. Something nobody will answer before the
  phase it blocks is an `O#`, not an `A#`.
- **A `D#` and an `A#` over the same choice is a pair, not a duplicate.** The `D#` says who
  decides. The `A#` records what the pack assumes until they do, and what breaks if it is
  wrong. Write the `A#` as the guess, not as a second copy of the delegation.
- **The gate decides allocation, not meaning.** It reports a repeated id in one namespace
  (`DUPLICATE_ID`) and an id filed under the wrong table, such as `D9` in `§ Open` (`BAD_ID`).
  Whether two rows in different namespaces describe the same thing is a judgement, so it is a
  human check: read `01 § Assumptions` against `06 § Open` and `06 § Delegated` once, at the
  correction pass.

## Trace syntax

- A work package traces with a comma list and no spaces: `R3,R7`.
- Bulk trace over many requirements: `R3-R9`.
- An enabler writes `[ENABLER] for WP-2.1`. It still needs a reason in its acceptance field.
- A work package may trace a design id next to its requirements: `R3,SC1` or `R3,E2`. The id
  must resolve to a flow, a state, a screen, or an edge case in `04` (`DANGLING_REF` when it
  does not). Coverage is still counted over `R#` only.
- A pinned decision cites a source. The source can be a requirement id (`R20`), a document and section (`PRD §2.1`), a person and date (`call 2026-11-03, J. Wu`), or an assumption id (`A5`).
- An open question names what it blocks: `WP-1.2.1` or `P2`.

## What traceability buys

Eight checks the validator runs, which are the whole reason for the ID discipline.
The last five only apply inside a version folder, because they need history.

1. **Coverage** — every `R#` appears in at least one work package's traces, unless its priority is `W`. A `W` requirement is one this delivery will not build, so it is exempt. Anything else uncovered is scope the builder will not plan for.
2. **No orphans** — every `WP-` traces to an `R#`, or declares `[ENABLER]`. An orphan is work nobody asked for.
3. **No invented fact** — every pinned decision cites a source. What cannot be cited is an `A#`, visible in `01 § Assumptions` with what breaks if it is wrong.
4. **No vanished id** — every `R#` in an earlier sealed version still exists (`REQ_DROPPED`). Prose may be rewritten. The number may not be deleted or handed to a different requirement.
5. **A reason for every withdrawal** — an `R#` that becomes `W` must change its `Source` cell (`W_NO_REASON`). Marking it `W` and leaving the old source says "not building this" with no explanation.
6. **No silent lost work** — a `WP-` that disappears while its `R#` is still live and now traced by nothing is `WP_DROPPED`. The same holds for an `F#`, `ST#`, `SC#`, or `E#` that a sealed version allocated and this version dropped (`ID_DROPPED`). Folding work into another item is fine. Tombstone the old id so its citations still resolve. Letting it fall on the floor is not.
7. **The changelog still resolves** — an id cited in `CHANGELOG.md` must exist in the newest version (`CHANGELOG_DANGLING`). This is what makes an old changelog readable years later.

## Writing a requirement

A requirement is one sentence about observable behaviour, plus a check.

- Good: `R4 — An invoice over 100 line items is rejected with a 422 and a field-level error.` Acceptance: `101 items returns 422 listing line_items.`
- Bad: `R4 — Invoice handling should be robust and scalable.` No check exists, so nobody can accept or reject it.
- Bad: `R4 — Use a message queue for invoice events.` That is a solution, not a requirement. It belongs in `03` as a pinned decision, or in `06` as delegated.

## Writing a work package

One owner role, one deliverable, one acceptance check, one `Spec` section. No estimate: the
number belongs to whoever does the work.

- Good: `WP-2.1.2 — Payment provider client. Traces R3. Spec 03 §External contracts. Acceptance: sandbox charge succeeds; timeout retried twice then queued.`
- Bad: `WP-2.1.2 — Payments work.` No trace, no owner, no check, no spec.
- Bad: `WP-2.1.2 — Payments work, 4 dev-days.` The number is not the pack's to give, and it does not make the package clearer.
