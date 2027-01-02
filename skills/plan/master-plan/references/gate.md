# Gate, seal, freeze

The gate is mechanical. Meaning is the human's job. Presence and consistency are the script's.

The pack is a technical handoff. It states what must exist, how it is checked, and where the
design lives. It never states how long the work takes, what it costs, or who is available:
sizing belongs to later planning, and a number in the pack reads as if it were agreed.
`ESTIMATE_IN_PACK` is the code that enforces that line.

## Running the gate

```bash
python3 scripts/validate_pack.py <plan-pack-dir>/<dir>/v1.1                    # findings, exit 1 on any
python3 scripts/validate_pack.py <plan-pack-dir>/<dir>/v1.1 --emit             # findings + pack.json
python3 scripts/validate_pack.py <plan-pack-dir>/<dir>/v1.1 --seal --seal-root <plan-pack-dir>/<dir>  # refuse if findings, else seal
python3 scripts/test_validate.py                                          # 141 checks
```

Exit codes: `0` clean, `1` findings, `2` usage or missing files, `3` sealed and refusing to re-seal.

The test suite doubles as a bug ledger. A case marked `xfail` states the behaviour this table
asks for and the validator does not deliver yet. The runner prints the reason in brackets. When
such a case starts passing the suite fails and tells you to drop the mark, so a fixed bug cannot
stay marked as broken. Every code in the table below must be asserted by a passing case, and
every code the validator emits must appear in the table below.

Findings print as `path:line: CODE message`, so a reader can jump straight to the cell.

Tables are found by header name, so a renamed column fails the gate. A new column passes,
unless it is a sizing column: `ESTIMATE_IN_PACK` rejects `Estimate`, `Effort`, `Dev-days`, and
their neighbours, because that column is the one this pack must never have.

An id is **allocated** in exactly one place: `01 § Assumptions`, the two tables in `02`, the
phase table, the WBS dictionary, the two in `06`, and in `04` the flow headings, the state and
screen tables, and the edge-case bullets. Everywhere else an id appears it is a **citation**,
and a citation is never counted against its row. So a bad id and a repeated id are reported
where the item allocates it, and `R20` cited in `03 § NFR numbers` is silent. An id is unique
across the whole pack, not only inside its table: the gate merges every registry's allocations,
and a token claimed twice in the seven documents is `DUPLICATE_ID`.

## Findings

| Code | Meaning | Fix |
|---|---|---|
| `MISSING_DOC` | one of the seven documents is absent | write it, or record why it does not apply (`[N/A — reason]` is a valid document body) |
| `BAD_ID` | an id in an allocating table does not match its pattern, or a row carries content with no id | `R1`, `WP-1.2`, `A3`, `O2`, `D1`, `P1`, `F1`, `ST1`, `SC1`, `E1` — no dash, no leading zero |
| `DUPLICATE_ID` | two rows allocate one id | an id is allocated once. Keep the first row, give the second the next free number |
| `UNCOVERED_REQ` | an `R#` is in no work package's `Traces` | add a work package, or mark the requirement `W` and say why in `Source` |
| `REQ_MISSING_FIELD` | an `R#` lacks a priority, an acceptance criterion, or a source | fill the three cells |
| `NO_VERIFICATION` | an `R#` names no `Verification` | say test, inspection, analysis, or demo. A requirement nobody can check is a wish |
| `BASELINE_MISSING` | `01 § Current state` is absent | three bullets: who uses it now, what exists now, what must keep working |
| `LIMITATION_MISSING` | `03 § Known limitations` is absent | list the existing defects and debt in the changed area, or write `[N/A — reason]` |
| `DEP_MISSING_FIELD` | an `06 § External dependencies` row has no owner or no `Needed by phase` | name both. A dependency nobody chases is a phase that cannot exit |
| `NFR_GAP` | a quality category has neither a target nor a stated reason in `02 § Non-functional targets` | add a row, or write `[no target — reason]`. Silence reads as never considered |
| `REQ_DROPPED` | an `R#` in an earlier sealed version is absent here | restore the row, mark it `W`, write the reason in `Source` |
| `W_NO_REASON` | an `R#` became `W` and its `Source` cell did not change | say why it is not being built |
| `ORPHAN_WP` | a `WP-` traces to nothing and is not `[ENABLER]` | delete it, or find the requirement it serves |
| `ESTIMATE_IN_PACK` | the pack carries an effort: a dev-day, man-day, or story-point figure, a sizing or effort column, or a section promising one | delete it. The pack holds scope, design, and technical facts. Sizing belongs to later planning |
| `WP_MISSING_FIELD` | an empty cell in the dictionary | fill it, or make it an `O#` and accept the finding is not cleared until answered |
| `WP_NO_PHASE` | `Phase` is not a `P#` in the phase table | add the phase or fix the cell |
| `WP_BAD_DEP` | `Depends on` names an unknown `WP-` | fix the id |
| `DANGLING_REF` | a `WP-` traces an `F#`, `ST#`, `SC#`, or `E#` that resolves to nothing in `04` | fix the id, or allocate the flow, state, screen, or case it means |
| `ID_DROPPED` | an `F#`, `ST#`, `SC#`, or `E#` from a sealed earlier version is gone here | tombstone the item: keep the id and write the disposition (`[removed — folded into F2]`), so its citations still resolve |
| `WP_DROPPED` | a `WP-` in an earlier sealed version is gone and its `R#` is now traced by nothing | restore the package, or mark the requirement `W` |
| `PHASE_CYCLE` | phase or work package dependencies form a cycle | break it, or merge the items |
| `PHASE_NO_EXIT` | a phase has no exit criteria | write a checkable line |
| `OPEN_NO_OWNER` | an `O#` has no owner or no `Needed by` | name both |
| `PIN_NO_SOURCE` | a pinned decision row has no source | cite `R#`, document section, person and date, or make it `A#` |
| `EMPTY_OUT_OF_SCOPE` | `01 § Out of scope` has no rows | name what is excluded, or state "nothing excluded" and why |
| `NO_DELEGATED` | zero `D#` rows on a pack marked `ready` | a pack that delegates nothing is doing the builder's job |
| `RISK_MISSING_FIELD` | a `06 § Risks` row has no trigger, no mitigation, or no phase | fill the three. A risk with no mitigation is a worry, and belongs in `O#` |
| `RISK_NO_PHASE` | a risk's mitigation lands in a phase the phase table does not hold | fix it, or write `—` when the mitigation is not phase-bound |
| `NO_PROOF` | `06 § Proof of handoff` holds no exercise on a pack marked `ready` or `handed-off` | name the exercises the builder runs before they accept |
| `PROOF_NO_EVIDENCE` | a proof row names no pass condition | say what the builder shows when it passes |
| `TBD_WITHOUT_OPEN` | `TBD` or `TODO` appears in a document with no `O#` referencing it | convert it to an `O#` |
| `SEAL_STALE` | a sealed document changed | someone edited a sealed folder. Open the next version |
| `SEAL_MISMATCH` | a seal attests documents that are not in this version | a seal was copied from another version. Delete it and seal this one |
| `FROZEN` | an edit was attempted on a sealed pack | copy to the next version folder and seal that |
| `VERSION_NO_DIFF` | this version is byte-identical to its sealed predecessor | you copied instead of changing something. Delete the folder or make the change |
| `CHANGELOG_DANGLING` | a `CHANGELOG*.md` cites an id that resolves in no document of this version | fix the citation, or restore the id |
| `NO_DECISIONS` | `00 § Decisions` has no rows on a pack marked `ready` | name what the builder decides or accepts, with a default and a pointer |
| `INDEX_DANGLING` | `00-index.md` names an `R#`, `A#`, `O#`, `D#`, `P#`, or `WP-` that resolves in no document of this version | point at an id that exists, or create it |
| `WP_NO_SPEC` | the dictionary has no `Spec` column, or a package names no design section | point the package at the `04` or `03` section that specifies it |
| `SHAPE_MISSING` | `03 § Data` marks an entity `new`, and `04 § Data shapes` is absent or never names it | shape the entity: field, type, null, unique or indexed, and the note that saves a wrong guess |
| `MIGRATION_NO_CUTOVER` | `04 § Migration` is filled and names no cutover: no go signal, no caller | add the cutover bullet. It names what must be true first, who calls go, and what happens between the last batch and the switch |
| `RELEASE_NO_TRIGGER` | `04 § Release and rollback` names a reversal but no trigger | say the signal that calls the reversal and who calls it. A mechanism with no trigger fires only in a document |
| `DANGLING_ARTIFACT` | a `Consumes` cell names an artifact no row `Produces`, no contract in `03 § External contracts`, no entity in `03 § Data`, and no dependency in `06 § External dependencies` supplies | point the consume at its real source, or produce it in the row that should supply it |
| `NO_METRICS` | `03 § Cross-cutting concepts` has no metrics and alerts bullet, and no `[N/A — reason]` covering it | say what is measured and what pages a human. Otherwise state why this delivery is unmeasured |
| `ALT_MISSING` | two or more decisions are pinned and `03 § Alternatives considered` holds fewer than two options | name what lost and what it would have cost. Otherwise say that every technical choice here is a constraint from `01` |
| `MIGRATION_UNDECLARED` | `03 § Data` marks two or more entities existing and `04 § Migration` is absent | say what moves, or write `[N/A — nothing stored changes shape or owner]` |
| `DATA_STATE_MISSING` | `03 § Data` has rows and no `New or existing` column | mark each entity new or existing |
| `ROLLBACK_UNDECLARED` | `04 § Release and rollback` names no reversal | say how the change is taken out, even when the answer is that it cannot be |
| `DIAGRAM_MISSING` | a section whose parts have arrows has no picture. The bar is two or more components in `03 § Context`, or a scenario that crosses a boundary in `03 § Runtime`. It also covers two or more environments in `03 § Deployment`, two or more named parties in `03 § Auth`, and two or more steps in `04 § Flows`. It also covers two or more states in `04 § States`, and two or more dependent packages in `05 § Sequence` | add a mermaid block, or state in one line that the shape carries nothing a picture adds |
| `DIAGRAM_DRIFT` | the picture and the prose disagree, in either direction. Examples are a component or package missing from the block, and a `WP-` in the block that no row holds. Another is a box, participant, or state the document's prose never names | redraw from the record, and name every drawn thing in the text |
| `UNREADABLE_DOC` | a document is not valid UTF-8 | rewrite the file as UTF-8 |
| `SEAL_INSIDE_FOLDER` | a seal file sits inside a version folder | move the seal to the initiative root as `<version>.sha256` |
| `SEAL_ROOT_REQUIRED` | `--seal` was given without `--seal-root <initiative-root>` | pass the initiative root beside the version folder |
| `SEALED_WITH_FINDINGS` | sealing was refused because findings stand | fix the findings, then seal again |
| `FORCE_REJECTED` | a force flag asked the gate to seal past findings | fix the findings. There is no override |
| `CURRENT_MISSING` | the highest sealed version has no `CURRENT` at the initiative root | seal the version, which writes `CURRENT` |
| `CURRENT_MISMATCH` | `CURRENT` is unparseable, names a missing folder, or its seal digest differs from the root seal | rewrite `CURRENT` from the root seal for that version |
| `STALE_CURRENT` | `CURRENT` names an older sealed version than the folder being checked | point `CURRENT` at the newest sealed version |
| `VERSION_MISMATCH` | the frontmatter `version` differs from the version folder name | set `version` to match the folder |
| `STATUS_UNKNOWN` | `status` is not `draft`, `ready`, or `handed-off` | set one of the three statuses in `00-index.md` |
| `VERSION_UNSEALED` | a version folder older than the newest sealed version has no root seal | seal it, or delete the stale draft folder |
| `CHANGELOG_MISSING` | more than one sealed version exists and `CHANGELOG.md` is absent at the initiative root | write the changelog for the newest sealed version |
| `CHANGELOG_DIFF_MISSING` | more than one sealed version exists and `CHANGELOG.diff` is absent at the initiative root | write the mechanical diff between the last two sealed versions |
| `CHANGELOG_DIFF_STALE` | `CHANGELOG.diff` does not name both the previous and current sealed version folders | regenerate the diff so both folder names appear |
| `HANDOFF_NOT_SEALED` | handoff was asked of a pack that is not handed-off or has no root seal | set `status: handed-off`, seal at the root, then hand off |
| `PROVENANCE_MISSING` | a provenance frontmatter field is absent | add `roadmap`, `release`, `roadmap_revision`, `source_artifacts`, and in handoff `id_map` |
| `PROVENANCE_MISMATCH` | a source artifact hash differs, or the roadmap slug, revision, release heading, or a mapped source token does not resolve | fix the header or the artifact, then rerun handoff |
| `SOURCE_ARTIFACTS_UNSTRUCTURED` | `source_artifacts` is not a list of entries with `path` and `sha256` | list each artifact with its path and hash |
| `RULE_VERSION_MISSING` | the pack records no `rules_version` | set `rules_version: 1` in the frontmatter |
| `RULE_VERSION_MISMATCH` | the recorded `rules_version` differs from the rules named at handoff | reseal under the current rules in a new version |
| `SEALED_UNDER_OLD_RULES` | the pack was sealed under missing or older rules than handoff requires | open a new version under the current rules and seal it |
| `UNTRACED_REQUIREMENT` | an `R#` in `02` has no `id_map` target | add an `id_map` entry, or declare the requirement new with source `new` |
| `PACK_RECORD_MISSING_REGISTER` | a Delegated, Open, or Assumptions table lacks the Status, Superseded by, or Reopened by column | add the three lifecycle columns to that table |
| `PACK_RESOLVED_ITEM_ACTIVE` | a register row carries a resolved status but stays in an active table | move the resolved row out of the active register |
| `PACK_SUPERSESSION_DANGLING` | a Superseded by or Reopened by token resolves in no register | point the token at a real `D#`, `O#`, or `A#`, or clear the cell |
| `PHASE_MEMBERSHIP` | a phase `Includes` cell names a work package whose `Phase` cell differs | fix the `Phase` cell or delete the package from `Includes` |
| `WP_OVERSIZE` | a work package holds more than one item in Produces, Acceptance, Owner, or Spec at handoff fit | slice the package so each fit cell holds one item |
| `TRACKER_OLD_VERSION_OPEN` | an open tracker issue carries a pack marker for an older version | close or update the old issue before handoff or resume |
| `TRACKER_AMBIGUOUS_OPEN` | several open issues claim one epic or story, or an open pack marker carries no slug and version | keep one open match and give every marker its slug and version |
| `MULTIPLE_INITIATIVES` | resume found more than one pack initiative in the project | choose one initiative and delete the others |
| `NO_INITIATIVE` | resume found no pack initiative in the project | create the pack initiative, or run resume inside the right project |
| `UNSEALED_DRAFT_VERSION` | a version folder has no root seal at resume | seal the draft version, or keep working on it as a draft |

`WP_MISSING_FIELD` on `Acceptance` is the one most often waived and the one that costs most. A work package nobody can accept never finishes.

## Pictures are checked in both directions

A section whose parts have arrows between them carries the pair by default: text for the agent
and the skimming reader, the mermaid block for the reader who reads shape. The bar is low on
purpose. Two components, two steps, two states, or two dependent packages is already an arrow,
and an arrow is what a table reads badly. The stated exception is a single part with no arrow:
one component, one step, one state, one environment, one party. The validator counts what it can
count, rows and named names, and accepts an exception line it cannot check. The author who
writes the line owns the judgement.

The table-inside-the-picture direction catches a block drawn from memory. The other direction is
what keeps the text authoritative: every box label, sequence participant, and state name in a
`mermaid` block must also appear in the prose of the same document, outside the block.

Without that second check, a picture drifts quietly. A human reads the diagram and the agent
reads the paragraph, so the two readers finish with different facts, and the seal covers both. A
legend line is exempt, because a legend is a caption rather than a claim. A sequence message is
not a label: the participants are what a reader has to be able to resolve.

## Capacity is not an estimate

`ESTIMATE_IN_PACK` catches an effort in days, weeks, or points, a sizing column, and a section
whose heading promises one. It does not catch a capacity number, and must not: `2.1M rows`,
`50 rps`, `400 ms p95`, a 90-day window, and a retention period are design inputs. They are what
the builder sizes from. A pack that deletes them to look safe has destroyed the builder's only
basis for a number.

## Two things the builder reconstructs when they are missing

`01 § Current state` and `03 § Known limitations` are the only two sections that describe what
exists rather than what will exist. Both are three bullets to write while the author still knows,
and both cost the builder a reconstruction they cannot do from the code alone: which current
behaviour must survive, and what was already broken before they arrived.

Neither is mechanical beyond presence. `BASELINE_MISSING` and `LIMITATION_MISSING` check that the
section exists, not that it is true, and `[N/A — reason]` is accepted for the second because a
greenfield change has no debt in the area yet.

## Table columns are contracts, and one column changed

`03 § Data` gained `New or existing`. It is the column the migration check reads: an entity that
already holds rows and changes shape needs `04 § Migration`, a new one does not. An older pack
without the column reports `DATA_STATE_MISSING`, so the fixture carries it and the format says
to.

`02` gained `Verification` for the same reason. `Acceptance criterion` says what is true when the
requirement holds. `Verification` says how a person finds out. Without the second, a requirement
and a wish read alike.

## Ids across versions

An id is allocated once. The three version checks (`REQ_DROPPED`, `W_NO_REASON`,
`WP_DROPPED`) compare this folder with **every earlier sealed version**, not only its
predecessor: a changelog written against `v1.0` must still resolve in `v1.4`. An unsealed
sibling is a draft and is ignored, which also keeps the birth of `v1.0` silent.

Prose is never compared. Rewording a requirement under the same number is allowed. Deleting the
number, or handing it to a different requirement, is what the gate catches. Adding a requirement
is always allowed and needs no finding — but see `UNCOVERED_REQ`, which the new id will trip
until a work package traces it.

`CHANGELOG_DANGLING` runs only when the folder being checked is the newest version, so a
frozen `v1.0` stays green after a changelog is written for `v1.1`.

A finding code is a function of the document, never of when the folder was sealed. When the gate
gains a stricter check, re-checking an older sealed folder can therefore report something it
did not report at seal time. The seal still holds: it attests bytes, and no byte changed.

## Readiness

The gate clears when the validator exits `0`, `00-index.md` says `status: ready`, and the read-back in `SKILL.md` Phase 4.5 found nothing it could not answer. Then one question to the human, and only one:

```
Q — Seal v1.1 and hand it over?

Why I am asking: after the seal this folder is read-only; a later change costs a new version folder
and a changelog entry. The validator exits 0, the read-back left <n> gaps, all closed, <n> open
questions remain, none blocking a phase-1 work package. The change since v1.0 touches <ids>.

- A) seal and hand over — Cost: changes become a new version plus a changelog entry.
- B) keep it draft — Cost: the builder works from a moving document that can still change
      under them.

Default: A.
```

A gap the read-back found is closed by an edit, or it becomes an `O#` with an owner and a date. It is never closed by asking the human to read more carefully. The reader hit a defect in the pack, and the pack is what changes.

If any `O#` blocks a phase-1 work package, the readiness question is not asked. The blocking item is named, with its owner, first.

## Seal

```bash
cd <plan-pack-dir>/<dir>
python3 .../validate_pack.py v1.0 --seal --seal-root <plan-pack-dir>/<dir>
```

The seal covers the numbered documents of one version folder, and it is written **at the initiative root**, not inside the folder. Paths inside it are relative to the root, so the whole check is one command from the initiative folder:

```bash
cd <plan-pack-dir>/<dir> && sha256sum -c v1.1.sha256 --quiet && echo verified
```

`pack.json` is generated from the documents, so it is not sealed. Regenerate it instead of trusting it.

**Why the seal sits at the root.** A sealed folder that is copied to start the next version carries its own seal with it. Every hash still matches. So a folder that was never approved reads as validly sealed. With the seal one level up, a copy has no seal by construction.

**Why the seal lives only at the root.** `--seal-root` must name the initiative root beside the version folder. Nothing else is configurable. A root seal names its version (`v1.1/00-index.md`). Copying `v1.0.sha256` to `v1.1.sha256` therefore fails as `SEAL_MISMATCH` instead of silently attesting the wrong files. A seal inside a folder is `SEAL_INSIDE_FOLDER`, because a copied folder would carry it with the text.

Set `version` and `status: handed-off` in `00-index.md` **before** sealing, or the seal covers a stale header.

## Versions and freeze

After the seal, the version folder is read-only:

- No document is edited. Not by the skill, not by the requester, not to fix a typo.
- A change opens the next version folder. Copy only `[0-9][0-9]-*.md` — never `cp -r`.
- Edit, run the validator, ask the seal question with the ids the change touches, seal `<version>.sha256`.
- Write `CHANGELOG.md` (human-readable) and `CHANGELOG.diff` (mechanical proof) at the initiative root, then update `CURRENT`.
- The diff is mandatory. It is the only thing that shows the changelog listed every change: `diff -ruN -x pack.json v1.0 v1.1`.
- `VERSION_NO_DIFF` catches the copy-and-forget mistake, and the case where a version was opened for nothing.

Default: no seal. A missing answer leaves the new version unsealed.

Every version folder stays. Deleting a superseded version destroys the only record of what was delivered. The whole point is that the builder can check that record without your git history.

If the validator reports `SEAL_STALE` on a version, someone edited it. Open the next version. Never re-seal the edit.

## Repo-level consistency families (optional)

An interface-heavy delivery folds its wire contract, error catalogue, payload schema and seed
fixtures into `04` as fenced blocks. When it does, extend the repo's copy of `validate_pack.py`
with a consistency pass over the same pack folder — do not write a second validator script.
The families worth copying, each as one named check that exits 1 on failure:

- **Route parity.** The route set enumerated in `04 § Interfaces` equals the set `04 § Route
  coverage` covers, and every coverage row names screens and sequences that exist.
- **Error-code closure.** Every code the pack prose uses as an error code (`409
  `duplicate_report_code``) appears in `04 § Errors`. Payload keys are field names, not codes.
- **Schema and fixture validation.** The `json` block under `### Template payload schema`
  parses, and the seed fixture under `### Seed template fixture` checks against it with
  `jsonschema`, which is required rather than skipped. Fixture evidence paths match the
  pack's own naming rule.
- **Trace columns.** Every requirement row names work packages in its own `Work packages`
  column, and every non-enabler `WP-` is traced by a requirement.
- **Count reconciliation.** The counts claimed in `00` (`Requirements`, `covered`, `Work
  packages`, `enablers`, `Routes`, error codes) match a recount from the defining tables.
- **Reference resolution and ID mentions.** Every path-like code span and link target in the
  pack resolves, and every `R#`/`WP-`/`D#`/`O#`/`A#`/`S#`/`P#`/`SC#` mention resolves in its
  registry (ranges such as `R1–R5` are skipped whole).
- **Retired terms and git hygiene.** A term a decision retired stays banned. No tracked file
  is one the ignore rules exclude, and no receipt (`.working/`, `*.delivery.json`) or harness
  state (`.pi/` and the ai-path dirs) is tracked.

Keep the passes beside the pack checks in one script and one run, so the gate stays one
command and a half-done update still fails it. A separate `validate_repo.py` is how a second
truth starts.

## What the builder can check alone

They need no access to your git history, your tracker, or you:

1. `sha256sum -c v1.1.sha256` proves this version is the one that was sealed — and `v1.0.sha256` proves what they were first given.
2. `validate_pack.py` proves coverage and completeness of the version they are reading.
3. `CURRENT` names the live version, its seal hash, who approved it, and the changelog diff since the previous version.

That is the whole handoff contract.
