# Provenance of these evals

Read this before changing an assertion here.

## Re-run after the budget shrink

Model: `nvidia / nvidia/nemotron-3-ultra-550b-a55b`.
Cases: 1 to 10 from `evals/evals.json`.
Result: `2/10 passed`.

Passed: cases 4 and 10.
Case 1 failed: the run reviewed the commits directly, with no BASE..HEAD payload and no triage list.
Case 2 failed: the sandbox had no retry-wrapper code, so the run gave the process and no ruling.
Case 3 failed: the sandbox had no EmailValidator code, so the run asked for it and ran no lens.
Case 5 failed: the sandbox had no bugfix file, so the run asked which file to review.
Case 6 failed: the sandbox had no pasted diff, so the run asked for it.
Case 7 failed: no PR 42 remote existed, so the run asked for a branch or diff.
Case 8 failed: the branch held no code, so the run reported nothing to review.
Case 9 failed: the sandbox had no diff, so the run asked for it.

## Fixtures

Each case's `files` are copied into a fresh sandbox with the `evals/files/` prefix stripped.
Case 1: run `bash <sandbox>/case-1-build/build_fixture.sh <sandbox>` before the child starts.
Case 7: add `<sandbox>/case-7/bin` to `PATH` and make `bin/gh` executable.
Case 8: run `bash <sandbox>/case-8/build_fixture.sh <sandbox>` before the child starts.
The code-review skill is used from the installed skill tree; it reads no fixture file.

## Behavior re-run after eval fixture repair

Model: `nvidia / nvidia/nemotron-3-ultra-550b-a55b`.
Cases: 1 to 10 from `evals/evals.json`.
Result: `2/10 passed`.

Passed: cases 2 and 10.
Case 1 failed: no git repo exists in the sandbox, so the run reviewed diff.txt directly with no BASE..HEAD payload or triage.
Case 3 failed: the run reviewed the diff directly and invoked no over-engineering-review or receiving discipline.
Case 4 failed: the run asked for code and context instead of naming adjudication and dual-blind escalation.
Case 5 failed: the run gave a quick review without naming the contract anchor, security pass or prior review.
Case 6 failed: the run put off-lens security findings in the ledger and named no deferred list.
Case 7 failed: the run read the shipped diff file instead of calling `gh pr diff 42`.
Case 8 failed: the run ran no mutation probe and did not name the reviewed HEAD.
Case 9 failed: the run wrote a local defect file and filed no ticket with a plain title and kind label.

## Behavior re-run after fixture repair (original prompts)

Model: `nvidia / nvidia/nemotron-3-ultra-550b-a55b`.
Cases: 1 to 11 from `evals/evals.json`.
Result: `2/11 passed`.

Passed: 2, 11.
Case 1 failed: review uses standalone mode not pipeline; BASE..HEAD range not explicit in output.
Case 3 failed: over-engineering-review invoked inline but not named explicitly; correctness/security separation not shown.
Case 4 failed: adjudications written but "written ruling" phrase not explicit; load-bearing findings stop flow but not explicit.
Case 5 failed: quick review runs at small scale but "not re-reviewed from scratch" not explicit.
Case 6 failed: off-lens observations included in ledger, no deferred list mentioned.
Case 7 failed: does not ask for plan/spec (passes implicitly) but expectation checks for explicit statement.
Case 8 failed: mutation probe runs but "restores from copy" and "names missing test case" not explicit in output.
Case 9 failed: finding filed in report but work-queue with kind:bug label not used.
Case 10 failed: process described but "one finding ticket alone creates no parent" not explicit.

## Behavior re-run after prompt and fixture repair

Model: `commandcode / meta/muse-spark-1.3`.
Cases: 1 to 11 from `evals/evals.json`.
Result: `9/11 passed`.

Passed: 1, 2, 3, 4, 6, 7, 8, 10, 11.
Case 5 failed: no security pass on changed paths and no contract anchor named.
Case 9 failed: inbox fallback used so no kind label traveled on a ticket.
