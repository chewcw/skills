# Gate, seal, freeze

The gate is mechanical. Meaning is the human's job; presence and consistency are the script's.

The pack is a technical handoff. It states what must exist, how it is checked, and where the
design lives. It never states how long the work takes, what it costs, or who is available:
those are the receiving team's to decide, and a number in the pack reads as if it were agreed.
`ESTIMATE_IN_PACK` is the code that enforces that line.

## Running the gate

```bash
python3 scripts/validate_pack.py docs/plan/<dir>/v1.1                    # findings, exit 1 on any
python3 scripts/validate_pack.py docs/plan/<dir>/v1.1 --emit             # findings + pack.json
python3 scripts/validate_pack.py docs/plan/<dir>/v1.1 --seal --seal-root  # refuse if findings, else seal
python3 scripts/test_validate.py                                          # 94 checks
```

Exit codes: `0` clean, `1` findings, `2` usage or missing files, `3` sealed and refusing to re-seal.

The test suite doubles as a bug ledger. A case marked `xfail` states the behaviour this table
asks for and the validator does not deliver yet; the runner prints the reason in brackets. When
such a case starts passing the suite fails and tells you to drop the mark, so a fixed bug cannot
stay marked as broken. Every code in the table below must be asserted by a passing case, and
every code the validator emits must appear in the table below.

Findings print as `path:line: CODE message`, so a reader can jump straight to the cell.

Tables are found by header name, so a renamed column fails the gate. A new column passes,
unless it is a sizing column: `ESTIMATE_IN_PACK` rejects `Estimate`, `Effort`, `Dev-days`, and
their neighbours, because that column is the one this pack must never have.

An id is **allocated** in exactly one table: `01 § Assumptions`, the two tables in `02`, the
phase table, the WBS dictionary, and the two in `06`. Everywhere else an id appears it is a
**citation**, and a citation is never counted against its row. So a bad id and a repeated id are
reported where the table allocates it, and `R20` cited in `03 § NFR numbers` is silent.

## Findings

| Code | Meaning | Fix |
|---|---|---|
| `MISSING_DOC` | one of the seven documents is absent | write it, or record why it does not apply (`[N/A — reason]` is a valid document body) |
| `BAD_ID` | an id in an allocating table does not match its pattern, or a row carries content with no id | `R1`, `WP-1.2`, `A3`, `O2`, `D1`, `P1` — no dash, no leading zero |
| `DUPLICATE_ID` | two rows allocate one id | an id is allocated once: keep the first row, give the second the next free number |
| `UNCOVERED_REQ` | an `R#` is in no work package's `Traces` | add a work package, or mark the requirement `W` and say why in `Source` |
| `REQ_MISSING_FIELD` | an `R#` lacks a priority, an acceptance criterion, or a source | fill the three cells |
| `REQ_DROPPED` | an `R#` in an earlier sealed version is absent here | restore the row, mark it `W`, write the reason in `Source` |
| `W_NO_REASON` | an `R#` became `W` and its `Source` cell did not change | say why it is not being built |
| `ORPHAN_WP` | a `WP-` traces to nothing and is not `[ENABLER]` | delete it, or find the requirement it serves |
| `ESTIMATE_IN_PACK` | the pack carries an effort: a dev-day, man-day, or story-point figure, a sizing or effort column, or a section promising one | delete it; the receiving team sizes the work, and the pack gives them scope, acceptance checks, and spec sections instead |
| `WP_MISSING_FIELD` | an empty cell in the dictionary | fill it, or make it an `O#` and accept the finding is not cleared until answered |
| `WP_NO_PHASE` | `Phase` is not a `P#` in the phase table | add the phase or fix the cell |
| `WP_BAD_DEP` | `Depends on` names an unknown `WP-` | fix the id |
| `WP_DROPPED` | a `WP-` in an earlier sealed version is gone and its `R#` is now traced by nothing | restore the package, or mark the requirement `W` |
| `PHASE_CYCLE` | phase or work package dependencies form a cycle | break it, or merge the items |
| `PHASE_NO_EXIT` | a phase has no exit criteria | write a checkable line |
| `OPEN_NO_OWNER` | an `O#` has no owner or no `Needed by` | name both |
| `PIN_NO_SOURCE` | a pinned decision row has no source | cite `R#`, document section, person and date, or make it `A#` |
| `EMPTY_OUT_OF_SCOPE` | `01 § Out of scope` has no rows | name what is excluded, or state "nothing excluded" and why |
| `NO_DELEGATED` | zero `D#` rows on a pack marked `ready` | a pack that delegates nothing is doing the receiving team's job |
| `TBD_WITHOUT_OPEN` | `TBD` or `TODO` appears in a document with no `O#` referencing it | convert it to an `O#` |
| `SEAL_STALE` | a sealed document changed | someone edited a sealed folder; open the next version |
| `SEAL_MISMATCH` | a seal attests documents that are not in this version | a seal was copied from another version; delete it and seal this one |
| `FROZEN` | an edit was attempted on a sealed pack | copy to the next version folder and seal that |
| `VERSION_NO_DIFF` | this version is byte-identical to its sealed predecessor | you copied instead of changing something; delete the folder or make the change |
| `AMENDMENT_DANGLING` | an `07-amendment-*.md` cites an id that resolves in no document of this version | fix the citation, or restore the id |
| `NO_DECISIONS` | `00 § Decisions` has no rows on a pack marked `ready` | name what the receiver decides or accepts, with a default and a pointer |
| `INDEX_DANGLING` | `00-index.md` names an `R#`, `A#`, `O#`, `D#`, `P#`, or `WP-` that resolves in no document of this version | point at an id that exists, or create it |
| `WP_NO_SPEC` | the dictionary has no `Spec` column, or a package names no design section | point the package at the `04` or `03` section that specifies it |
| `DIAGRAM_MISSING` | a graph-shaped section has no picture — three or more components in `03 § Context`, three or more dependent packages in `05 § Sequence` | add a mermaid block |
| `DIAGRAM_DRIFT` | the picture and the table disagree: a component or package is missing from the block, or the block draws a `WP-` that no row holds | redraw from the table; the table is the record |

`WP_MISSING_FIELD` on `Acceptance` is the one most often waived and the one that costs most: a work package nobody can accept is a work package that never finishes.

## Ids across versions

An id is allocated once. The three version checks (`REQ_DROPPED`, `W_NO_REASON`,
`WP_DROPPED`) compare this folder with **every earlier sealed version**, not only its
predecessor: an amendment written against `v1.0` must still resolve in `v1.4`. An unsealed
sibling is a draft and is ignored, which also keeps the birth of `v1.0` silent.

Prose is never compared. Rewording a requirement under the same number is allowed; deleting the
number, or handing it to a different requirement, is what the gate catches. Adding a requirement
is always allowed and needs no finding — but see `UNCOVERED_REQ`, which the new id will trip
until a work package traces it.

`AMENDMENT_DANGLING` runs only when the folder being validated is the newest version, so a
frozen `v1.0` stays green after an amendment is written for `v1.1`.

A finding code is a function of the document, never of when the folder was sealed. When the gate
gains a stricter check, re-validating an older sealed folder can therefore report something it
did not report at seal time. The seal still holds: it attests bytes, and no byte changed.

## Readiness

The gate clears when the validator exits `0`, `00-index.md` says `status: ready`, and the read-back in `SKILL.md` Phase 4.5 found nothing it could not answer. Then one question to the human, and only one:

```
Q — Seal v1.1 and hand it over?

Why I am asking: after the seal this folder is read-only; a later change costs a new version folder
and an amendment document. The validator exits 0, the read-back left <n> gaps, all closed, <n> open
questions remain, none blocking a phase-1 work package. The change since v1.0 touches <ids>.

- A) seal and hand over — Cost: changes become a new version plus an amendment.
- B) keep it draft — Cost: the receiving team works from a moving document that can still change
      under them.

Default: A.
```

A gap the read-back found is closed by an edit, or it becomes an `O#` with an owner and a date. It is never closed by asking the human to read more carefully: the reader hit a defect in the pack, and the pack is what changes.

If any `O#` blocks a phase-1 work package, the readiness question is not asked. The blocking item is named, with its owner, first.

## Seal

```bash
cd docs/plan/<dir>
python3 .../validate_pack.py v1.0 --seal --seal-root
```

The seal covers the numbered documents of one version folder, and it is written **at the initiative root**, not inside the folder. Paths inside it are relative to the root, so the whole check is one command from the initiative folder:

```bash
cd docs/plan/<dir> && sha256sum -c v1.1.sha256 --quiet && echo verified
```

`pack.json` is generated from the documents, so it is not sealed; regenerate it instead of trusting it.

**Why the seal sits at the root.** A sealed folder that is copied to start the next version carries its own seal with it, and every hash still matches — so a folder that was never approved validates as validly sealed. With the seal one level up, a copy has no seal by construction.

**Why there is no path argument.** The only two places a seal can live and still be verified are beside the folder or inside it, so `--seal-root` picks between them and nothing else is configurable. A seal at the root names its version (`v1.1/00-index.md`); a seal inside the folder uses bare names. Copying `v1.0.sha256` to `v1.1.sha256` therefore fails as `SEAL_MISMATCH` instead of silently attesting the wrong files.

Set `version` and `status: handed-off` in `00-index.md` **before** sealing, or the seal covers a stale header.

## Versions and freeze

After the seal, the version folder is read-only:

- No document is edited. Not by the skill, not by the requester, not to fix a typo.
- A change opens the next version folder. Copy only `[0-9][0-9]-*.md` — never `cp -r`.
- Edit, run the validator, ask the seal question with the ids the change touches, seal `<version>.sha256`.
- Write `07-amendment-NN.md` (human changelog) and `07-amendment-NN.diff` (mechanical proof) at the initiative root, then update `CURRENT`.
- The diff is mandatory. It is the only thing that shows the changelog listed every change: `diff -ruN -x pack.json v1.0 v1.1`.
- `VERSION_NO_DIFF` catches the copy-and-forget mistake, and the case where a version was opened for nothing.

Every version folder stays. Deleting a superseded version destroys the only record of what was delivered, and the whole point is that the receiving team can check that record without your git history.

If the validator reports `SEAL_STALE` on a version, someone edited it. Open the next version; never re-seal the edit.

## What the receiving team can verify alone

They need no access to your git history, your tracker, or you:

1. `sha256sum -c v1.1.sha256` proves this version is the one that was sealed — and `v1.0.sha256` proves what they were first given.
2. `validate_pack.py` proves coverage and completeness of the version they are reading.
3. `CURRENT` names the live version, its seal hash, who approved it, and the amendment diff since the previous version.

That is the whole handoff contract.
