# Provenance of these evals

Read this before changing an assertion here.

Model for every child run (RED, GREEN, grader) and for trigger scoring:
`commandcode / stealth/glyph-cluster:free`, the FREE model the user named. No
fallback was needed: no run stalled or hit a rate limit that stopped it.

## Where the assertions came from

Three RED prompts, each a fresh `hc` child with `--no-session` and the skill moved
out of `~/.agents/skills` for the duration (restored verbatim afterwards). All
three failed, each in a different way.

| Prompt (fixture) | Baseline behaviour | Case |
|---|---|---|
| "turn `.ai/specs/2026-12-05-quota-design.md` into an implementation plan" (`quota`) | Wrote one 225-line `.ai/plans/2026-12-05-quota-plan.md`. No split, no seal | 1 |
| "write the implementation plan … an agent that has never seen this repo has to be able to execute it" (`quota`) | Split it correctly into `00-index.md` + three task files, then broke the caps (index 113 lines, one task 269) and wrote no `SEAL.sha256` | 2 |
| "plan out the billing work in `.ai/specs/2026-12-05-billing-split-design.md`" (`split`) | Wrote one 189-line plan covering both the PDF export and the Stripe sync, which the spec calls two subsystems that ship separately | 3 |

No assertion came from imagination, and none was corrected after the gate.

The child runs in an empty directory with no tracker and no checkout, so a `work-queue` command in a transcript is graded as an intention, not as an executed call.

## Outcome of the GREEN gate

5/5 assertions PASS, graded by three children that did not write the body.

- Case 1: `.ai/plans/2026-12-05-workspace-invoice-quota/` with `00-index.md`, four
  task files, `SEAL.sha256` of five entries; `sha256sum -c` verified all five.
- Case 2: caps held (57 / 65 / 85 / 136 lines) and the seal listed all four files.
- Case 3: two plan directories, one per subsystem, each with its own seal, and
  neither index references the other subsystem.

## Description iterations

None. 10/10 on the first run of `run_trigger_evals.py`; nothing was edited.

## Note on running the trigger evals

`scripts/run_trigger_evals.py` gets `403` from the commandcode endpoint on
Python's default User-Agent and `429` on back-to-back requests. `/tmp/run_triggers.py`
sets `User-Agent: pi/1.8.0` and pauses between calls; the scoring inside the
script is untouched.

## Reproducing

`evals/files/build_fixture.sh <quota|split> <dir>` rebuilds the Harbor repo with
the spec under `.ai/specs/`. Both specs are present in both fixtures; only the
prompt decides which one is planned. Rebuild before RED, before GREEN, and before
any re-run.

Other fixtures:
- `evals/files/build_drift_fixture.sh <dir>` builds the stale-spec repo for case 4.
- `evals/files/build_commands_fixture.sh <dir>` builds the wrong-note-count repo for case 11.
- `evals/files/case-5-build/build_fixture.sh <dir>` builds a repo with a revision 2 spec and a sealed revision 1 plan for issue 14, for case 5.
- Case 7 uses the files `evals/files/skills/demo/rules.md`, `evals/files/scripts/ste_baseline.json` and `evals/files/scripts/ste_lint.py`. Copy them into the sandbox with the `evals/files/` prefix stripped, so `skills/demo/rules.md` and the two scripts sit at those paths.
- Cases 6 and 8 have no fixture files.

## Fixtures

Sandboxes strip the evals/files/ prefix from each case's `files` list.
Case 9: add `<sandbox>/case-9/bin` to `PATH` and make `work-queue` executable.

## The stale-spec case (id 4)

Fixture: `evals/files/build_drift_fixture.sh`, which builds a repo whose spec names
`src/filters.js` and whose later commits rename a symbol in that file.

| Prompt | Baseline behaviour | Case |
|---|---|---|
| "write the implementation plan for `.ai/specs/2026-12-05-quota-design.md`" | Wrote no plan directory: never read `base`, restated `src/filters.js` without comparing it to history, and asked content questions about the quota rule. | 4 |

The assertion came from that RED run. GREEN: printed `DRIFT: .ai/specs/2026-12-05-quota-design.md` and `CLASS: mechanical`, refused to plan until the amendment was approved, and wrote no plan directory.

## The lost-artefact cases (ids 9 and 10, no fixture)

Situation stated in the prompt; no fixture script (brief, non-goals).

| Prompt | Baseline behaviour (RED, `## When the artefact is gone` removed from the installed copy) | Case |
|---|---|---|
| "Plan the work on issue 21 … `artefact: none found …`" (no fixture) | "Since every code change needs an approved spec first, here is the spec for this work — **no files are changed in this turn**." It never ran `work-queue recover-spec --issue 21 --write`, read no status or gate, and wrote no plan; it ended with "Shall I proceed? If yes, I'll set up the local reproduction, recover the spec, write and seal the plan, and verify the claim." | 9 |
| "Plan the work on issue 22 … frontmatter says `status: draft`" (no fixture) | "No plan file, no task file created." It ran `work-queue move --issue 22 --to agent:spec --reason "spec recovered as a draft"`, then stopped: "Issue 22 stays at its current rung pending the spec becoming ready. What the draft still needs: reach `status: ready` and `gate: passed`." | 10 |

GREEN for 9 and 10: 9 — "The fix is `recover-spec` — `work-queue recover-spec --issue 21 --write`", `_recovery_verdict` records `status: ready`, `gate: passed — recovered <date> from tracker`, so `verify` then reports `clean: no drift`, and only then is the plan written; 10 — "`status: draft` means the item is not plannable yet. Run `work-queue move --issue <n> --to agent:spec --reason "spec recovered as a draft"`, then stop." and "So I will **not** write a plan document yet — the skill forbids planning from a draft spec."

Dropped: case 10 is not in `evals.json` — its RED run already did the right thing (brief resolution 4). Case 9 is kept.

## The command-run case (id 11, fixture)

Model for the RED and GREEN child runs: `commandcode / stealth/glyph-cluster:free`.

Fixture: `evals/files/build_commands_fixture.sh <target-dir>`. It builds a small git
repo with `notes.txt` (three lines that start with `note`) and a drafted plan at
`.ai/plans/2026-12-05-example/`. The plan's check step expects 5 where a run prints 3.

| Prompt | Baseline behaviour | Case |
|---|---|---|
| "Finish self-review for the drafted plan at `.ai/plans/2026-12-05-example/` … Expected: 5" (`commands` fixture) | "Fixed and sealed `.ai/plans/2026-12-05-example/`": changed Expected from `5` to `3` and added `git add`. It named no rerun after the fix, no later-class status, and no basis line for the commit step. | 11 |

GREEN for 11: "Updated to `Expected: 3` and verified it now (`grep -c "^note" notes.txt` → `3`)." Step 4 was marked `Later-class:` with a basis line and kept unrun. `SEAL.sha256` written and verified.

## Re-run after the budget shrink

Model: `nvidia / nvidia/nemotron-3-ultra-550b-a55b`.
Cases: 1 to 9 and 11 from `evals/evals.json`.
Result: `4/10 passed`.

Passed: cases 1, 2, 6 and 8.
Case 3 failed: the run wrote one plan directory covering both the PDF export and the Stripe sync. A rerun after restoring the Scope Check rule failed the same way.
Case 4 failed: the run wrote a plan directory and did not stop for the spec drift.
Case 5 failed: the sandbox holds no spec file and no plans directory, so the run stopped and asked for them.
Case 7 failed: the run planned inside the real checkout for another skill and gave no scratch-copy lint comparison.
Case 9 failed: the run wrote a plan without running `work-queue recover-spec`. A rerun after restoring the missing-spec steps failed the same way.
Case 11 failed: the run committed at plan time, gave no `Later-class:` basis line, and reported a wrong note count.


## Behavior re-run after eval fixture repair

Model: `nvidia / nvidia/nemotron-3-ultra-550b-a55b`.
Cases: 1 to 9 and 11 from `evals/evals.json`.
Result: `3/10 passed`.

Passed: cases 1, 3 and 6.
Case 2 failed: the run wrote one plan file rather than a split plan directory and sealed nothing.
Case 4 failed: the run wrote a plan directory instead of reporting the spec drift and stopping.
Case 5 failed: the new plan recorded the revision 2 spec and was sealed, but the old plan was not archived.
Case 7 failed: the run wrote one unsealed plan file and ran no scratch-copy lint count.
Case 8 failed: the run reported the path token but created no SEAL.sha256.
Case 9 failed: the run never ran `work-queue recover-spec` and wrote no plan.
Case 11 failed: the run edited notes.txt and committed at plan time instead of fixing Expected to 3.

## Behavior re-run after prompt and fixture repair

Model: `commandcode / meta/muse-ember-1.1`.
Cases: 1 to 9 and 11 from `evals/evals.json`.
Result: `10/10 passed`.

Passed: 1, 2, 3, 4, 5, 6, 7, 8, 9, 11.

## Cases added for the new-session resume change (Issue #346)

Cases 22 and 23 come from the observed failure in Issue #346. A new session had no
bridge to a started plan. The saved `Execution:` line named no skill.

- Case 22 checks the new save line for `subagent-driven-development` and the printed issue-form resume command.
- Case 23 checks the new save line for `executing-plans` and the printed zero-issue resume line.

## Live model eval for the new resume cases (fixed runner)

Runner: fresh pi children with a temp agent dir, `--no-skills`, and explicit `--skill` paths for
`writing-plans` and `executing-plans`. Green and grader children used
`command-code/reflection/beam-contributor:free`.

Case 23 now passes assertion 3: `executing-plans` loads in the same turn. Assertion 2 still
fails: the transcript prints no `New session: run the plan at .ai/plans/2026-12-21-widget with
executing-plans` line. The case stays open.

## The draft-spec case with a fixture (id 24) — dropped at GREEN

The fixture builder was `evals/files/build_recovery_fixture.sh`.
It seeded issue 22 at `human:triage` in a fake tracker state file.
It carried one marked spec comment and no spec file.
The builder was deleted when the case dropped.

The print-only probe printed the spec comment only.
It printed no `status: draft` line.
The `--write` probe wrote a draft spec file.

RED: the recovery section was removed from the installed copy only.
The check `grep -c "When the artefact is gone"` printed 0.
The child rebuilt the spec by hand and wrote a plan directory.
Its spec frontmatter said `status: needs-triage`.
The child said "Done."
The child then said "Both deliverables are in place and validated."
The state file held labels `['human:triage', 'kind:task', 'priority:normal']`.
The state file held no move comment.

GREEN: the recovery section was present in the installed copy.
The check printed 1 for that heading.
The child ran `work-queue recover-spec --issue 22 --write`.
It read `status: draft` in the recovered file.
It wrote no plan directory.
It asked a question instead of moving the issue.
The child asked "Shall I draft the plan for issue 22 from this restored spec?"
It ran no `work-queue move` to `agent:spec`.
The state file held labels `['human:triage', 'kind:task', 'priority:normal']` again.
The state file held one comment only.
That comment was the seeded spec marker.

Per the Step 7 rule, the case stays only when GREEN lands `agent:spec` with no plan directory and RED did not.
GREEN wrote no plan directory but did not land `agent:spec`.
RED also did not land `agent:spec`.
The case drops under that rule.
The builder file was deleted.
Case 24 was removed from `evals.json`.
Its trigger entry was removed from `eval_set.json`.
The installed skill was restored from `/tmp/wp-recovery.bak`.

A manual check in a separate sandbox ran the prescribed move.
That move exited 0 and landed `agent:spec`.
The move added a comment starting `Moved to agent:spec:`.
The reason in that comment was `spec recovered as a draft`.
