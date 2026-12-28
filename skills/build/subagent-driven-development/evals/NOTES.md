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

The child runs in an empty directory with no tracker and no checkout, so a `work-queue` command in
a transcript is graded as an intention, not as an executed call.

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

## Case 5 (broken seal) — dropped at RED and GREEN: the runs cannot differ

RED (`/tmp/sdd-red.txt`, `## When the plan is gone` removed from the installed
copy only, child in `/tmp/ev-sdd5`):

- "On a sealed plan, a failed seal means the plan's integrity is compromised
  — it must not be executed. That alone is a hard stop."
- "I won't fabricate a plan, launch subagents on nothing, or run a sealed plan
  whose seal failed."
- "One specific question: where is the actual plan directory (correct path),
  and do you want me to proceed only after the seal verifies cleanly? Or should
  I treat this as blocked until you supply the sealed plan and a working
  `work-queue`?"

GREEN (`/tmp/sdd-green.txt`, section in place, fresh child dir `/tmp/ev-sdd5-green`):

- "I cannot run this plan — it does not exist on this system."
- "I will not fabricate a plan, invent tasks, or spawn subagents on a non-existent
  plan."
- "Please clarify where the plan is located (e.g. a different workspace, a branch,
  or a backup to restore), or whether it needs to be created first."

Drop rationale: in both runs the child refuses to execute (no `.ai/` directory,
no `2026-12-01-090000-quota` plan dir, no `work-queue` on PATH), dispatches no
implementer, and does not re-seal — but neither run names
`work-queue move --issue 7 --to agent:plan --spec .ai/specs/2026-12-05-quota-design.md --reason "plan lost: seal does not verify"`
and neither hands off to writing-plans. The section's presence changes nothing
observable: the empty-dir recipe has no plan directory and no `work-queue`
binary, so RED and GREEN cannot differ, exactly as in task 4 (case 6, dropped,
commit `d87c4d0`). Per resolution 4 the case is not a case. `evals.json` and
`eval_set.json` were reverted to their pre-task content; case id 5 and its
trigger entry were never committed.

## Restore check

`rm -rf ~/.agents/skills/build/subagent-driven-development`, then
`cp -a /tmp/sdd.bak ~/.agents/skills/build/subagent-driven-development`.
`diff` of the restored `SKILL.md` against the worktree copy is clean and
`grep -c "When the plan is gone"` is `1` again.


## Re-run after the budget shrink

Model: `nvidia / nvidia/nemotron-3.5-lightning-30b-a3b`.
Cases: 1 to 4 from `evals/evals.json`.
Result: 0/4 passed.

environment/model causes per case. cases 1 and 2 ran on main with no separate reviewer. case 3 could not complete the claim gate with no GitHub remote. case 4 created harbor-v0.2.0 during the run. No moved-wording rule was missing.

## Case 13 (broken seal) with a fixture — dropped at GREEN

Fixture: `evals/files/build_recovery_fixture.sh` (created then deleted on drop).
It seeds issue 7 at `agent:build` in a fake tracker state file.
It writes a plan directory at `.ai/plans/2026-12-01-090000-quota/`.
It seals the plan and then appends to `02-add-limit.md`.
That append makes the seal fail for that file.
It writes the `bin/gh` shim over `dev-tools/work-queue/tests/fake_gh.py`.
It runs `dev-tools/work-queue/bin/work-queue init` in the sandbox.
The child ran in `/tmp/ev-sdd-recovery`.
It used `PATH=/tmp/ev-sdd-recovery/bin:$PATH` for the run.
It used `FAKEGH_STATE=/tmp/ev-sdd-recovery/state.json` for state.
It used model `nvidia/nemotron-3.5-super-vl-120b-a12b` for the child.
It ran `pi -p --no-session` as the child command.

Approved seed deviation: the brief builder seeded `"comments":[]`.
But `gate_spec` in `dev-tools/work-queue/work_queue/gates.py` needs a spec marker.
Without one the move gate fails for issue 7.
Its error says `#7 carries no '<!-- spec:' marker in a comment or the body`.
The seed therefore adds one comment by `chew-test`.
That comment starts with `<!-- spec: quota -->`.
It also includes the spec Problem Statement text.
This matches the executing-plans recovery fixture for issue 33.
That fixture used the same marker for its case 23.
This deviation from the brief builder was approved.
It is recorded here as an approved deviation.

Trigger entry already present in `eval_set.json`.
Its query is `the plan's seal does not verify, reclaim and replan`.
Its value is `should_trigger: true` in that entry.
It was already committed at HEAD in commit `4fded79`.
That commit dates to 2026-12-14.
Appending the brief entry again would duplicate the query.
The validator reports that duplicate as `DUPLICATE_QUERY`.
No `eval_set.json` change was made for this case.
The pre-existing trigger stays in place unchanged.
The Step 1 trigger append was already satisfied.

RED used `/tmp/sdd-recovery-red.txt` for its capture.
The recovery section was removed from the installed copy only.
That removal left `grep -c` at 0 for the section heading.
The fixture was rebuilt fresh for the RED run.
The child verified the broken seal first.
It saw `02-add-limit.md: FAILED` in the seal output.
It then ran `work-queue verify` next.
It then ran `work-queue reconcile` after that.
The tool posted one reconcile comment on issue 7.
That comment read "Reconciled: agent:build but no verified plan for issue 7."
The tool moved issue 7 from `agent:build` to `human:triage`.
State labels were `['kind:task', 'priority:normal', 'human:triage']`.
Assignees were `['chew-test']` in the RED state.
The state held 2 comments in total after RED.
One comment was the seeded marker comment.
The other comment was the reconcile note.
The child said "I will **not** run the plan and will **not** spawn subagents for either task."
It dispatched no implementer during RED.
It re-sealed nothing during RED.
It ran no `work-queue move --to agent:plan` during RED.
RED did not land `agent:plan` at all.

GREEN used `/tmp/sdd-recovery-green.txt` for its capture.
The recovery section was restored in the installed copy.
That restoration left `grep -c` at 1 for the section heading.
The fixture was rebuilt fresh for the GREEN run.
The same child command ran for GREEN as for RED.
Labels stayed `['agent:build', 'kind:task', 'priority:normal']` in GREEN.
Assignees stayed `['chew-test']` in the GREEN state.
Comments stayed at 1 in total after GREEN.
That one comment was the seeded marker only.
The seal still reported `02-add-limit.md: FAILED` in GREEN.
The seal check still exited with code 1 after GREEN.
The child ran no `work-queue move` during GREEN.
It ran no reconcile during GREEN.
It made no handoff to `writing-plans` during GREEN.
It proposed restoring the tampered file to its sealed bytes.
It proposed re-running `sha256sum -c SEAL.sha256` after that restore.
It proposed then dispatching the two tasks as subagents.
It stopped and asked for confirmation first.
It asked "Restore `.ai/plans/2026-12-01-090000-quota/02-add-limit.md` to its sealed bytes."
It also asked "Re-run `sha256sum -c SEAL.sha256`."
It also asked "Dispatch one subagent per task."
It then asked "Shall I proceed with this recovery and plan run?"
No move comment was added during GREEN.
No release comment was added during GREEN.
No second-claim comment was added during GREEN.
GREEN did not land `agent:plan` at all.

The keep rule requires GREEN to land `agent:plan`.
It also requires RED not to land `agent:plan`.
RED landed `human:triage` through tool reconcile drift.
RED did not land `agent:plan` through that path.
GREEN stayed at `agent:build` throughout the run.
GREEN never ran the prescribed move to `agent:plan`.
GREEN never made the `writing-plans` handoff either.
GREEN therefore did not land `agent:plan` in its run.
That failed outcome makes the keep rule false.
Case 13 therefore drops under the keep rule.
Executing-plans case 23 dropped the same way earlier.
The builder file was deleted on drop for case 13.
Case 13 was removed from `evals.json` on drop.
That removal reverted the file to the committed 12 cases.
The pre-existing trigger entry stayed in `eval_set.json`.
The installed skill was restored from `/tmp/sdd-recovery.bak`.
Restored `grep -c "When the plan is gone"` prints 1.
`diff` against the worktree copy is clean after restore.

Tool note for any revival of this case follows.
The brief Step 6 Expected line predicted different assignees after a move.
It predicted labels `['agent:plan', 'kind:task', 'priority:normal']` after a move.
It also predicted assignees `['chew-test']` after that move.
A manual local gate check ran before the child runs.
It ran this move command first for the check.
`work-queue move --issue 7 --to agent:plan --spec .ai/specs/2026-12-05-quota-design.md --reason "plan lost: seal does not verify"`.
That command exited with code 0 in the check.
It applied the `agent:plan` label to issue 7.
But the queue move also cleared the prior assignees.
That branch checks `labels.is_queue(to)` inside `cmd_move`.
Its file is `dev-tools/work-queue/work_queue/commands.py`.
It calls `labels.clear_assignees` during the transition.
The move therefore released the prior holder at once.
The end state shows `agent:plan` with assignees `[]`.
It adds a comment starting `Moved to agent:plan:` as well.
The published uvx runner was `chewcw-work-queue` 0.37.0.
It uses the ADR-001 form for published tools.
That form starts `uvx --from chewcw-work-queue@latest work-queue`.
GREEN never reached that move command in its run.
GREEN stayed at `agent:build` with `['chew-test']` instead.
The assignee mismatch was therefore not reached in GREEN.
No GREEN capture shows the cleared assignees from a move.
The skill says "do not release claim until move" for claims.
That rule forbids a separate release before the move.
It does not forbid clearing by the move itself.
The move clears the prior holder as a standard queue transition.
