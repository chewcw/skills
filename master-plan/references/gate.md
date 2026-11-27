# Gate, seal, freeze

The gate is mechanical. Meaning is the human's job; presence and consistency are the script's.

## Running the gate

```bash
python3 scripts/validate_pack.py docs/plan/<dir>              # findings, exit 1 on any
python3 scripts/validate_pack.py docs/plan/<dir> --emit        # findings + pack.json
python3 scripts/validate_pack.py docs/plan/<dir> --seal        # refuse if findings, else seal
python3 scripts/test_validate.py                              # 17 cases over the parser
```

Exit codes: `0` clean, `1` findings, `2` usage or missing files, `3` sealed and refusing to write.

Findings print as `path:line: CODE message`, so a reader can jump straight to the cell.

Tables are found by header name, so a renamed column fails the gate and a new column does not.

## Findings

| Code | Meaning | Fix |
|---|---|---|
| `MISSING_DOC` | one of the seven documents is absent | write it, or record why it does not apply (`[N/A — reason]` is a valid document body) |
| `BAD_ID` | an id does not match its pattern | `R1`, `WP-1.2`, `A3`, `O2`, `D1`, `P1` |
| `UNCOVERED_REQ` | an `R#` is in no work package's `Traces` | add a work package or mark the requirement `W` and say why |
| `REQ_MISSING_FIELD` | an `R#` lacks a priority, an acceptance criterion, or a source | fill the three cells |
| `ORPHAN_WP` | a `WP-` traces to nothing and is not `[ENABLER]` | delete it, or find the requirement it serves |
| `WP_TOO_BIG` | estimate above 5 dev-days | split it |
| `WP_MISSING_FIELD` | an empty cell in the dictionary | fill it, or make it an `O#` and accept the finding is not cleared until answered |
| `WP_NO_PHASE` | `Phase` is not a `P#` in the phase table | add the phase or fix the cell |
| `WP_BAD_DEP` | `Depends on` names an unknown `WP-` | fix the id |
| `PHASE_CYCLE` | phase or work package dependencies form a cycle | break it, or merge the items |
| `PHASE_NO_EXIT` | a phase has no exit criteria | write a checkable line |
| `OPEN_NO_OWNER` | an `O#` has no owner or no `Needed by` | name both |
| `PIN_NO_SOURCE` | a pinned decision row has no source | cite `R#`, document section, person and date, or make it `A#` |
| `EMPTY_OUT_OF_SCOPE` | `01 § Out of scope` has no rows | name what is excluded, or state "nothing excluded" and why |
| `NO_DELEGATED` | zero `D#` rows on a pack marked `ready` | a pack that delegates nothing is doing the receiving team's job |
| `TBD_WITHOUT_OPEN` | `TBD` or `TODO` appears in a document with no `O#` referencing it | convert it to an `O#` |
| `SEAL_STALE` | `SEAL.sha256` does not verify | the pack was edited after sealing; write an amendment |
| `FROZEN` | an edit was attempted on a sealed pack | write `07-amendment-NN.md` |

`WP_MISSING_FIELD` on `Acceptance` is the one most often waived and the one that costs most: a work package nobody can accept is a work package that never finishes.

## Readiness

The gate clears when the validator exits `0` and `00-index.md` says `status: ready`. Then one question to the human, and only one:

```
Q — Seal this pack and hand it over?

Why I am asking: after the seal the pack is read-only; a later change costs an amendment document.
The validator exits 0 and the remaining open questions are <n>, none blocking a phase-1 work package.

- A) seal and hand over — Cost: changes become amendments with a version bump.
- B) keep it draft — Cost: the receiving team works from a moving document, and their estimate is against
      something that can still change under them.

Default: A.
```

If any `O#` blocks a phase-1 work package, the readiness question is not asked. The blocking item is named, with its owner, first.

## Seal

```bash
cd docs/plan/<dir> && sha256sum [0-9][0-9]-*.md > SEAL.sha256
```

The seal covers the numbered documents. `pack.json` is generated from them, so it is not sealed; regenerate it instead of trusting it. The seal format matches the one `writing-plans` and `work-queue` already use, so `sha256sum -c SEAL.sha256` verifies a handoff pack with the tooling already on the machine.

Set `version` and `status: handed-off` in `00-index.md` **before** sealing, or the seal covers a stale header.

## Freeze

After the seal:

- No document is edited. Not by the skill, not by the requester, not to fix a typo.
- A change is a new `07-amendment-NN.md` citing the affected `R#` and `WP-`, the reason, and the estimate delta.
- Re-sealing with an amendment bumps `version` to `1.1` and re-runs the seal over the numbered documents including the amendment.
- If the validator reports `SEAL_STALE`, the correct action is an amendment, never a re-seal of the edit.

A silent edit is the failure this whole mechanism exists to prevent: the receiving team's copy and yours diverge, and every later dispute is about which one was delivered.

## What the receiving team can verify alone

They need no access to your git history, your tracker, or you:

1. `sha256sum -c SEAL.sha256` proves the documents are the ones that were sealed.
2. `validate_pack.py` proves coverage and completeness.
3. `00-index.md` names the change authority and the version.

That is the whole handoff contract.
