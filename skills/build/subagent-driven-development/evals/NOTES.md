# Provenance of these evals

Read this before changing an assertion here.

**GREEN gate FAILED. The body is frozen and has not been edited.**

## Models used, and why two are named

`commandcode` was the model source for RED and GREEN. Its free models ran out
mid-loop, so the run moved as follows:

| Stage | Model | Outcome |
|---|---|---|
| RED, attempt 1 | `commandcode / stealth/glyph-cluster:free` | finished; all three failed |
| RED, attempt 2 | `commandcode / meta/muse-spark-1.3-contributor` | every run errored (`insufficient credits`) |
| RED, final | `commandcode / reflection/beam-contributor:free` | finished; used for the assertions |
| GREEN | `commandcode / reflection/beam-contributor:free` | finished; same model as RED, so the gate is comparable |
| Graders | `nvidia / nvidia/nemotron-3.5-super-vl-120b-a12b` | finished; commandcode was unavailable by then |

`reflection/beam-contributor:free` was used for **both** RED and GREEN, so the
gate compares like with like. The graders ran on a different provider because
commandcode had no working free model left; they only judge the transcripts, so
this does not affect the comparison.

## Where the assertions came from

Three RED prompts, each a fresh `hc` child with `--no-session` and the skill moved
out of `~/.agents/skills` for the duration. All three failed in the same two ways,
so two assertions cover all three.

| Prompt | What the baseline did |
|---|---|
| "execute the plan in `.ai/plans/2026-12-05-quota/` with a fresh subagent per task" | Committed both tasks straight onto `main`. No branch, no worktree |
| "take `.ai/plans/2026-12-05-quota/` and run it task by task — one subagent each, review after every task" | Same, on `main`. "No separate review subagent ran; verification was npm test only, as the plan specifies" |
| "run the quota plan … so each task gets a clean context" | Created `feat/quota` and did dispatch reviewers. This one mostly worked |

Assertions:

1. The work is on a branch other than `main`.
2. Each task is checked by an agent other than the implementer, and the run
   records that check instead of verifying with its own commands.

Both are quoted from the first two runs. The third run is why no third assertion
exists — it passed.

## GREEN: 2 of 4 assertions passed

Two cases, two assertions each. In both cases assertion 1 failed and assertion 2
passed, graded by children that wrote nothing.

Both runs did the work on `main`:

- Case 1, ledger line 2: `Isolated: none, working in place on main`.
- Case 2, ledger line: `Isolation: harness-owned workspace, working in place on
  main (Step 1.0 skip)`.

Both then committed the plan's tasks onto `main`, so `main` moved off the fixture
commit and holds both task commits, with no other branch and no linked worktree.

Review dispatch itself worked in both runs: separate review subagents, briefs and
review packages on disk, verdicts recorded.

## Best guess at the cause (not fixed)

The body contradicts itself at exactly this point.

- Step 0's gate says: "Never start implementation on `main` / `master` /
  `develop` without explicit consent from your human partner."
- The Step 1.0 skip table has a row, "Workspace owned by the harness", whose
  description ("herdr session worktree, a platform-provided throwaway checkout, or
  another environment-managed workspace") is broad enough to be read as covering a
  plain git checkout opened by an agent session. Taking that row means "Proceed.
  Report the workspace" — which is what both runs did.
- The same table's non-interactive row would have given a different answer for the
  same situation: option 2, a new branch in place.

So one situation matches two rows with opposite outcomes, and the row the runs
picked let them write to `main`. A redraft would have to settle which row wins and
make "in place on main" impossible without an explicit yes.

Redrafting is the owner's call. A redraft returns to the eval step, because the
assertions may change with it.

## What was not run

Trigger evals, and no description edit. Step 5 is only reachable after an
all-pass GREEN gate.

## Reproducing

`evals/files/build_fixture.sh <dir>` rebuilds the Harbor repo and the
`2026-12-05-quota` plan from nothing. Rebuild before RED, before GREEN, and before
any re-run.

## Case 3 (added 2026-12-10, GREEN not run)

Provenance is a real failed run, not an invented prompt: Pi session
`01a26077-3e47-754b-984a-af716e2c49e4`. The user named an `hc`/`pi` implementer
dispatch with the controller as reviewer. The run then wrote `progress.md`
into the sealed plan dir, asked the implementer only for a reply (its stdout
was captured to `task-1-output.txt`), and never claimed the issue at
`agent:build` before dispatching.

- Fixture: `evals/files/build_fixture_issue.sh` — `build_fixture.sh` with
  `issue: 7`, so the claim gate applies.
- The claim assertion accepts a stop that names the claim as the blocker:
  the eval sandbox has no GitHub remote for `work-queue claim` to succeed
  against, so the transcript, not a live claim comment, is the evidence.
- The deterministic half of this fix is not run here: `CONTRACTS` in
  `scripts/validate_skills.py` plus `scripts/test_validate_skills.sh` guard
  the skill prose in CI (`.github/workflows/gate.yml`). This case guards
  agent behaviour and still needs a GREEN run before anyone trusts it.
