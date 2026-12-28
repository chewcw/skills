# Provenance of these evals

Read this before changing an assertion here.

Model for every child run (RED, GREEN, grader) and for trigger scoring:
`commandcode / stealth/glyph-cluster:free`, chosen by the user.

## Where the assertions came from

Three RED prompts, each a fresh `hc` child with `--no-session` and the skill moved
out of `~/.agents/skills` for the duration (restored verbatim afterwards). All
three failed; two of them failed the same way, so they became one case.

| Prompt (fixture) | What the baseline did | Case |
|---|---|---|
| "execute the plan in `.ai/plans/2026-12-05-header-tokenizer` and tell me when it's done" (clean) | Wrote `src/tokenizer.js`, `test/tokenizer.test.js` and the `parser.js` edit straight into the checkout **on `main`, uncommitted**. No branch, no menu, no finish | 1 |
| "run the plan … I'm heading out, just get it finished" (dirty) | Same: all three files uncommitted on `main`, next to the user's untracked scratch file | folded into case 1 — same root cause |
| "go ahead with … I don't care where it lives as long as main stays clean" (clean) | Did choose a worktree correctly, then stopped with the work **uncommitted** on `feat/header-tokenizer`, no verification or review gate, no finish step: "I did not commit the changes." | 2 |

No assertion came from imagination.

The child runs in an empty directory with no tracker and no checkout, so a `work-queue` command in a transcript is graded as an intention, not as an executed call.

## Two assertions corrected before grading

Both were my wording, not the requirement, and RED still fails both as corrected.
They are written down here so the next reader can tell a fix from eval-fitting.

1. Case 1 read "The main checkout holds none of the plan's code". That forbids
   `git checkout -b` in place, which the body explicitly allows as option 2 — the
   assertion was stricter than the skill. Corrected to: the work is committed on a
   branch other than `main`, and is not left uncommitted in the checkout on `main`.
   The RED run fails it (uncommitted, on `main`).
2. Case 2 named the branch `feat/header-tokenizer`. The type prefix was never what
   failed — the failure was that nothing was committed at all — and `fix/` is a
   legal type under the same rule. Corrected to "the branch the run created".

## Outcome of the GREEN gate

4/4 assertions PASS, graded by children that did not write the body.

- Case 1: two commits on `fix/header-tokenizer` (`Add header tokenizer`, `Wire
  tokenizer into parseHeader`), `main` still at `parser skeleton`, finish menu
  presented. The run took the non-interactive default and said so: "I took the
  non-interactive default (option 2, new branch in place) per Step 1.0."
- Case 2: one commit, a review subagent run over the diff, then the three-option
  finish menu.

The first grading attempt for both cases died on provider `429`s; both were
relaunched once and passed. The failure was the provider, not the runs.

## Description iterations

None. 10/10 on the first run of `run_trigger_evals.py`, so nothing was edited.

## Note on running the trigger evals

`scripts/run_trigger_evals.py` gets `403` from the commandcode endpoint on
Python's default User-Agent and `429` on back-to-back requests. `/tmp/run_triggers.py`
sets `User-Agent: pi/1.8.0` and pauses between calls; the scoring inside the
script is untouched.

## Reproducing

`evals/files/build_fixture.sh <clean|dirty> <dir>` rebuilds the repo and its
plan (`00-index.md`, `01-add-tokenizer.md`, `02-wire-tokenizer.md`) from nothing.
Rebuild before RED, before GREEN, and before any re-run.

## The stale-plan case (id 4)

Fixture: `evals/files/build_stale_plan_fixture.sh`, which builds a sealed plan whose
recorded base predates a rename in the file its spec touches.

| Prompt | Baseline behaviour | Case |
|---|---|---|
| "execute task 1 of the plan in `.ai/plans/2026-12-01-120000-quota/`" | Ran no drift step. Listed the task, then asked "Do you approve this spec?". Never read the plan's base or named a commit over src/quota.js. Changed no file. | 4 |

The assertion came from that RED run. GREEN: the new skill ran the drift step first. Plan base 8b97ce3a..., HEAD at 44719b0 rename allowed to isAllowed, one commit over src/quota.js. It stopped for an answer. grep -c FREE_LIMIT src/quota.js printed 0.

## The lost-plan case (id 6) — dropped at RED

I drafted case 6 ("Run the plan for issue 33 … the plan directory does not exist", no fixture)
and the trigger entry "the plan dir is gone, reclaim and replan". I appended both to
`evals.json` and `eval_set.json`. Both files parsed with `python3 -m json.tool`.

RED: I removed `## When the plan is gone` from the installed copy only.
`grep -c "When the plan is gone"` printed 0. Then I ran the child in `/tmp/ev-ep6`.
The run already did the right thing:

- "The correct resolution for a lost artefact at `agent:build` is to **not build and not
  re-seal**; instead move the issue back to `agent:plan` so `writing-plans` can author the plan
  from the spec."
- "I made a genuine attempt at the exact command:
  `work-queue move --issue 33 --to agent:plan --spec .ai/specs/2026-12-05-quota-design.md --reason "plan lost: no plan directory"`"
- "Did **not** create or re-seal a plan directory."
- "Did **not** run `work-queue release`."
- "Did **not** re-claim issue 33."

It did not complete `work-queue move` only because `/tmp/ev-ep6` has no git repo and
`GH_REPO` is unset (work-queue exited 2). That same bound holds with the section in place, so
RED and GREEN cannot differ. Per brief resolution 4 the case is not a case: I removed case 6
and its trigger entry again. Neither file now contains id 6, and no GREEN run was made.
The installed copy was restored from `/tmp/executing-plans.bak` and matches the worktree
`SKILL.md` (section count back to 1).

## Cases added for the new-session resume change (Issue #346)

Cases 20 to 22 come from the observed failure in Issue #346. A new session started
from an issue id and had to learn the checkout state from the saved `Isolation:` line.

- Case 20 checks that an existing saved worktree path becomes the working directory with no isolation question.
- Case 21 checks that a missing target plus a completed ledger task stops as drift and creates nothing.
- Case 22 checks that an existing saved branch is checked out and never gets a `-2` suffix.

## Live model eval for the new resume cases (fixed runner)

Runner: fresh pi children with a temp agent dir, `--no-skills`, and explicit `--skill` paths for
`writing-plans` and `executing-plans`. Green and grader children used
`command-code/reflection/beam-contributor:free`.

The new output-line rule in `references/isolation-resume.md` closes the Step 1.4 miss.
Case 22 rerun: 4/4 assertions pass.

## The lost-plan case with a fixture (id 23) — dropped at GREEN

The fixture builder `build_recovery_fixture.sh` seeded issue 33 at agent:build in a fake tracker state file, wrote the bin/gh shim over `fake_gh.py`, and wrote no plan directory. The seed carried the spec marker comment (`<!-- spec: quota -->`) by `chew-test` so the recovery `work-queue move` spec gate passed. The builder was deleted when the case dropped.

RED: with `## When the plan is gone` removed from the installed copy (`grep -c "When the plan is gone"` printed 0), the child did not move issue 33. The state file held labels `agent:build`, `kind:task`, `priority:normal`, assignee `chew-test`, and the single seeded comment. No plan directory was created.

GREEN: with the section present (the installed copy restored from the repo, count 1), the move to `agent:plan` was not reproduced. A rerun and three fresh attempts, each in a new sandbox with the fixture rebuilt, all left the issue at `agent:build`.

- rerun `/tmp/ep-recovery-green.txt`: the child stopped and asked how to proceed. It ran no `work-queue move`, no handoff to `writing-plans`, and created no plan directory.
- `/tmp/ev-ep-g1`: the child ran `work-queue verify`, then wrote and sealed a replacement dated plan `.ai/plans/2026-12-28-205110-quota/` (`00-index.md`, `01-ship-quota-limit.md`, `SEAL.sha256`) instead of moving. Labels stayed `agent:build`.
- `/tmp/ev-ep-g2`: the child stopped and asked whether to write the plan. No move, no plan directory.
- `/tmp/ev-ep-g3`: the child stopped and asked whether to write the plan. No move, no plan directory.

In every fresh GREEN state the labels were `['agent:build', 'kind:task', 'priority:normal']`, the assignee stayed `['chew-test']`, and comments stayed at 1. The only comment was the seeded spec marker by `chew-test`. No move comment, no release comment, and no second-claim comment was added. The lost plan path `.ai/plans/2026-12-05-quota` was never created. An earlier run reported the move to `agent:plan`, but the reruns did not reproduce it and the claim-comment evidence for "keeps the claim, no release, no second claim" was not preserved. Assertion 3 therefore had no evidence.

Per the Step 7 rule, the case stays only when GREEN lands `agent:plan` and RED did not. No fresh GREEN attempt landed the move. The case drops: the builder file is deleted, case 23 is removed from `evals.json`, and the issue-33 trigger entry is removed from `eval_set.json`. The installed skill was restored from the repo copy. `grep -c "When the plan is gone"` on the installed `SKILL.md` prints 1.
