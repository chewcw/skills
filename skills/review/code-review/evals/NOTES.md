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
