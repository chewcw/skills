---
name: test-driven-development
description: Write the failing test before the code it demands. Use when writing or changing any code outside a plan task (bug fixes, small changes, refactors, quick asks), when fixing a bug found by systematic-debugging, or when executing plan steps — this skill governs how the test cycle in a writing-plans task file is actually run. Trigger words include "add a test", "fix this bug", "write tests for this".
---

# Test-Driven Development

## The Iron Law

```
NO PRODUCTION CODE WITHOUT A FAILING TEST THAT DEMANDS IT
```

A test that was never seen to fail proves nothing. Code written before its
test is written to satisfy a guess, not a behavior.

Planned work does not skip this skill: a `writing-plans` task file embeds the
cycle below as Steps 1-4. This skill governs how those steps are actually run
— the plan says what, this says how.

## The Cycle

One behavior at a time. Three moves, in order:

1. **Red.** Write one test that names one behavior the code must have. State
   it in the test title as behavior, not as a task or spec identifier. Run it.
   Watch it fail. Confirm it fails for the *expected reason* (assertion or the
   missing symbol — not an import error, not a typo in the test itself).
2. **Green.** Write the smallest change that makes that test pass. Nothing
   more. Run the test again; watch it pass.
3. **Commit.** Commit the test and the code together. Then refactor with
   tests green, if refactoring is needed.

Repeat per behavior. Do not batch: two behaviors in one red step is
speculative code in disguise.

## Bug Fixes (from systematic-debugging Phase 4)

Before any fix:

1. Write a test that **reproduces the bug** — it fails on the current tree for
   the same reason the bug manifests.
2. A reproduction that cannot fail is not a reproduction. If you cannot make
   it fail, the root cause is not found yet. Return to investigation.
3. Only then fix. The fix turns the reproduction green. The test stays in the
   suite permanently.

## Unplanned and Small Work

No plan file exists for a bug fix, a small change, or a quick ask. The cycle
still holds:

1. List the behaviors the change must produce (one line each).
2. Red-green-commit each line in order.
3. Run the whole suite before reporting done (see
   `verification-before-completion`).

## Anti-Drift Rules for Executors

Subagents and plan executors drift toward fake TDD. These rules are the guard:

- **Never trust an unrun test.** Every red and every green is a command you
  ran and output you read. "It should pass" is not a result.
- **A test that passes on its first run is a bug in the test.** Stop. Either
  the behavior already exists (delete the test or test the actual gap) or the
  test asserts nothing (an assert that cannot fail, a mock checking itself,
  a test of a stub). Fix the test before any implementation.
- **Never write test and implementation in one step.** If you catch yourself
  with both on screen before the red run, delete the implementation part and
  run the test first.
- **A missing, skipped, or xfail test is an open defect**, not progress.
  Report it; never hide it in a passing suite.
- **Test behavior, not implementation.** Assert on outputs and effects.
  Asserting on internal calls or private state is a test of the guess, not
  the behavior.

## Common Rationalizations

| Excuse | Reality |
|--------|---------|
| "It's a trivial change" | Trivial changes ship bugs too. The cycle is one red step — cheaper than the revert. |
| "There's no test framework here" | Write the smallest executable check that can fail (a script, an assert). One-off is allowed; absent is not. |
| "I'll add tests after it works" | Tests written after the code encode the code's behavior, including its bugs. The red step is where behavior gets decided. |
| "The bug is flaky, I can't reproduce it" | Then Phase 1 is incomplete. Return to `systematic-debugging`; do not fix blind. |
| "The plan already has the test code" | Good — run it first anyway. The red run is not optional; the plan's Step 2 exists because unrun tests lie. |

## See Also

- `writing-plans` — planned work embeds this cycle as task steps
- `systematic-debugging` — bug root cause before the reproduction test
- `verification-before-completion` — proving done after the last green run

Task files from `writing-plans` hold the cycle as Steps 1 to 4. Run those steps as written. The red run is not optional even when the plan pastes test code.
