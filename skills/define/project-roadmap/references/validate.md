# The gate

`scripts/validate_roadmap.py` checks that the four documents agree with each other
and with the shape this skill defines.

**Exit 0 is not approval.** The gate is mechanical: it reads addresses, counts and
fixed labels. Meaning is the human's job, and Phase 6 still ends on a plain yes.
A roadmap can pass this gate and still be a bad roadmap.

## Running it

```bash
python3 scripts/validate_roadmap.py <roadmap-dir>/<slug>   # 0 clean, 1 findings, 2 usage
python3 scripts/validate_roadmap.py <slug> --write-snapshot-hash
python3 scripts/validate_roadmap.py <slug> --handoff REL-1 --out manifest.json
python3 scripts/validate_roadmap.py <slug> --handoff REL-1 --out manifest.json --check
python3 scripts/validate_roadmap.py <slug> --record-shipped REL-1 --as-built "..." --disposition "C-02=re-homed:REL-2"
python3 scripts/validate_roadmap.py --resume <project-root>
python3 scripts/validate_roadmap.py --help
python3 scripts/test_validate_roadmap.py                  # the gate's own tests
```

`--record-shipped` runs the full gate on a temporary copy first. It writes nothing when that copy fails.

Findings print as `path:line: CODE message`. Fix what it reports, then run it again.

`## Functional` and `## Requirements` are the same table, and every table in the section
counts, so one table per capability is read in full. `RQ-07 to RQ-10` is read as four ids.
A `Home` must say `REL-<n>` or `every release`. `release 1` names no release and is
reported, not skipped.

A functional table carries a `Release` column. A value that names a release (`3`,
`REL-3`) places the requirement. It is the only placement path. A value with no number in
it (`not scheduled`) is read as a stated reason and left alone. A number that names no
release places nothing, and the requirement is reported.

## Shape — 11 codes

| Code | Catches |
|---|---|
| `MISSING_DOC` | one of the four documents is absent |
| `UNEXPECTED_FILE` | anything in the folder that is not a document or `history/`. Hidden paths such as `.working/` are allowed |
| `HEADER_MISSING` | `slug:`, `revision:` or `status:` absent from `ROADMAP.md` |
| `SECTION_MISSING` | a section this skill names is absent |
| `SECTION_UNEXPECTED` | a section it does not name. End the heading with `(extension)` to keep it deliberately |
| `MISSING_COLUMN` | a named table without a column it needs |
| `TABLE_ROW_ARITY` | a row with the wrong number of cells, or `\|\|` merging two rows |
| `HEADING_ORDER` | `### C-12` before `### C-11` |
| `BAD_ID` | an id in a known table that is not canonical |
| `DUPLICATE_ID` | one id twice in a document |
| `ID_GAP` | a hole in a numbered family, with the id named nowhere. Naming it in a note clears the finding |

## Registration — 10 codes

| Code | Catches |
|---|---|
| `REQ_DANGLING` | a release delivers an `RQ-` that is in no requirements table |
| `REQ_UNPLACED` | an `RQ-` with no stated release and no out-of-scope row |
| `REQ_DOUBLE_PLACED` | one `RQ-` reachable from two releases |
| `CAP_DANGLING` | a release delivers a `C-` that is in no capability map |
| `CAP_UNPLACED` | a `C-` delivered by no release and disposed of nowhere |
| `FDN_HOME_MISMATCH` | `Home` names a release whose `Delivers` omits the `F-` |
| `FDN_UNHOMED` | an `F-` with no `Home`, a `Home` that names no release, or a `Home` whose release does not exist |
| `DEP_DANGLING` | `Depends on` names an id that resolves in no document |
| `REL_ORDER` | `Depends on` names a release that is not earlier |
| `REL_NO_FIELD` | a release block missing one of its five labels. The labels may share a line |

## Leakage — 2 codes

| Code | Catches |
|---|---|
| `RELEASE_PLAN_IN_PROJECT` | a release column in a `PROJECT.md` table, or "from release 3" in prose. Table rows are exempt from the phrase check. `Binding constraints` is exempt entirely, because a constraint that cuts a release is a fact |
| `ESTIMATE_IN_ROADMAP` | sizing, cost, headcount, a date used as a size, or stack detail in any document. Table separator lines are skipped |

## History — 8 codes

| Code | Catches |
|---|---|
| `SNAPSHOT_MISSING` | an approved revision with no `history/rev-<NN>.md`. A draft needs none |
| `SNAPSHOT_STALE` | the newest snapshot is not the current revision |
| `SNAPSHOT_LABEL` | a file whose own header disagrees with its number |
| `SNAPSHOT_GAP` | a hole in the snapshot run |
| `CHANGELOG_NO_ENTRY` | revision 2 or later with no `### Revision N` entry |
| `CHANGELOG_ORDER` | changelog revision entries are not newest first |
| `SNAPSHOT_HASH_MISSING` | history snapshots exist but `history/snapshots.sha256` is absent |
| `SNAPSHOT_HASH_MISMATCH` | a listed hash differs, a listed file is missing, or a snapshot file has no entry |

## Supersession — 3 codes

Assumptions, open questions, deferred and settled tables carry `Status`, `Superseded by` and `Reopened by`.
`D-`, `O-` and `A-` ids are unique across those tables.
A `## Resolved` or `## History` section in `DECISIONS.md` is allowed. Rows there are not active.

| Code | Catches |
|---|---|
| `DECISION_DUPLICATE` | one `D-`, `O-` or `A-` id defined twice across the supersession tables |
| `RESOLVED_ITEM_IN_ACTIVE_TABLE` | a terminal `Status` in an assumptions, open questions or deferred table |
| `SUPERSESSION_DANGLING` | a `Superseded by` or `Reopened by` name that resolves in no supersession table |

## Handoff and resume — 6 codes

| Code | Catches |
|---|---|
| `HANDOFF_NO_RELEASE` | the named release is not in `ROADMAP.md` |
| `HANDOFF_DANGLING` | a `Delivers` or `Depends on` id in the handoff resolves nowhere |
| `MANIFEST_INVALID` | a `--check` manifest is unreadable or lacks a required field |
| `MANIFEST_STALE` | a `--check` manifest differs from a freshly built manifest |
| `NO_ROADMAP` | `--resume` finds no folder holding `ROADMAP.md` |
| `MULTIPLE_ROADMAPS` | `--resume` finds more than one roadmap folder |

## Drift — 4 codes

| Code | Catches |
|---|---|
| `CLOSED_RELEASE_EDITED` | a closed block whose text, `As built` line or existing `Disposition` changed. A new disposition is allowed |
| `DISPOSITION_DANGLING` | a disposition naming an id that does not exist, or that this release never delivered |
| `DISPOSITION_TARGET` | a target that is missing, earlier than the closed release, or not one of the four kinds |
| `AS_BUILT_ORPHAN` | a disposition with no `As built` line above it |

## What it cannot see

- Whether an exit criterion is observable, or met in reality.
- Whether a capability is a capability rather than a layer or a phase.
- Whether the order is defensible.
- Whether the constraint was the user's or the agent's.
- Whether there was a plain yes.

Those are the failures that matter most and the ones no script reaches. Do not
add a check here that scores prose: it will measure the writing, and the writing
will be written to the measure.

## Changing the gate

A new finding code needs a case in `test_validate_roadmap.py` and an entry here.
No code without a defect it would have caught.
