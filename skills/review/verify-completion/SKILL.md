---
name: verify-completion
description: Prove the work is done before claiming it is done. Use it at the end of any task, plan execution, bug fix, or feature. Use it before reporting success to the human, before moving to the next rung, and before calling finish-branch. Trigger phrases are "done", "complete", or "all tests pass". It also answers any pre-merge claim about the suite, such as "the tests passed", "we can merge", or "the suite is green". The claim is verified here before finish-branch is reached. It is never assumed.
compatibility: Requires artefact and ai-path and skill-msg via uvx. Run with uvx --from chewcw-artefact@latest artefact && uvx --from chewcw-ai-path@latest ai-path && uvx --from chewcw-skill-msg@latest skill-msg
---

# Verify completion

Message blocks use `skill-msg render <type>` (`render <type> --help` gives values). Run it with `uvx --from chewcw-skill-msg@latest skill-msg render <type>`. If that run fails, stop and report. A human-facing rendered block is chat text to print in the reply.

## Defaults

Every question names one default, marked `[default]` on one option.
Silence takes it. So does a run with no human present.
Say which default you took, and why, in one line.
A gate that decides whether work proceeds defaults to no.
A default never publishes, deletes, tags, merges, or rewrites shared history.

## The Iron Law

```
NEVER CLAIM DONE WITHOUT EVIDENCE PRODUCED BY THIS TREE, THIS SESSION
```

"Should work" is not evidence. "Tests passed earlier" is evidence about a
tree that no longer exists. Only a command you ran on the current state
counts.

## Entry gate

- Search the session and repo for the contract. A contract is a task file, a spec section, or a pasted ask in this session.
- With a named contract or one candidate, use it with no ask. State an inferred contract in one line: `Took <input> because <evidence>. Reply <other input> to change it.` With no human, put that line in the report.
- With several candidates, ask once: "What should I verify? Give me the work and the contract." Do not move until you get them. Default: stop. Silence takes it.
- Do not search the repo for work to verify.

Zero candidates stop with the missing contract named.
Several candidates ask once, with stop as the stated default.

## The Gate

Three steps, in order. Do not skip. Do not merge into one
impression — run each and record what it returned.

### 1. Run the proof

Run the full suite at the end with `uvx --from chewcw-artefact@latest artefact proof run -- <test command>` (the plan test command, or the project default: `npm test` / `pytest` / `cargo test` / `go test ./...`) on the current tree. Add `--plan <plan-dir>` when a plan dir applies. Read the `Verified:` lines it prints and report.

Slow suite rule: during tasks run the files the task touched plus the nearest suite. At the finish gate run the full suite. Name both runs in the report.

- Failures: the work is not done. Fix or stop — do not report partial
  success as done.
- Skipped/xfail tests: name each and why. A hidden skip is an open
  defect, not a green suite.
- No test suite exists: run executable proof the change allows (the
  build, the script, the manual command from the plan). Name what was *not*
  verified.
- When the contract spec holds Success Criteria, run `uvx --from chewcw-artefact@latest artefact proof run --spec <spec-file>` on the current tree. Add `--plan <plan-dir>` when a plan dir applies.
- Before any done claim, run `uvx --from chewcw-artefact@latest artefact proof require` (or `uvx --from chewcw-artefact@latest artefact proof require --plan <plan-dir>`). When criteria exist, add `--spec <spec-file>`. If it fails, run the rerun command it prints.

### 2. Re-read the contract

Open the requirement source — the plan task's Deliverable and Acceptance
statements, the spec's acceptance criteria, or the human's original ask —
and verify each line against evidence:

| Contract line | Evidence |
|---|---|
| "It does X" | a test name that covers X, passing |
| "It looks like Y" / "matches Z" | the file or command output that shows it |
| "Edge case E handled" | the test for E, passing |

Evidence rows name the SC IDs. One row per verified criterion.
Manual criteria go under Not covered. They never count as machine-proven.

Any line with no evidence is a gap. Fix it or report it as not done. This is
where "implemented everything except the acceptance criterion nobody wrote a
test for" gets caught.

Scan added comments in the diff. Run the `no-comments` scan scripts when that skill exists on disk. When it does not, list added comments from the diff by hand. Each hit clears by deletion or by a cited exception. An undisposed hit blocks the done claim.

### 3. Verify the blast radius

Verify that nothing outside the task broke. The full suite (step 1) covers it
when the repo has one. Otherwise run the tests nearest the changed files. State
in one line what was and was not covered.

## The Report

End every completion report with the `Verified:` lines printed by `uvx --from chewcw-artefact@latest artefact proof run`, then render the block in the reply with `uvx --from chewcw-skill-msg@latest skill-msg render verify-completion-report`, passing `source_file`, `criteria`, and `not_covered`. The `criteria` value counts machine-proven criteria only. The `not_covered` value lists manual SC IDs when any exist.

No block, no "done". A report that lacks the block is unfinished work wearing
a finished costume.

## Common Rationalizations

| Excuse | Reality |
|--------|---------|
| "Tests passed when I ran them a while ago" | Code changed, or it didn't. The run is cheap. Rerun it. |
| "The suite is slow, I'll run the changed file only" | Untested blast radius is how task N breaks task N+1. Run the full suite at the end. Per-file runs are for mid-task iteration only. |
| "The implementer subagent said tests pass" | Its report is a claim. Step 1 reruns the proof in the controller session before any verdict. |
| "It's just a docs/config change" | Then step 2 is the whole gate: re-read the contract and verify. Say that explicitly instead of skipping silently. |
| "I'm confident" | Confidence is not a run. The block is. |
