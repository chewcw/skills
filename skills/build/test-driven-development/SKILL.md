---
name: test-driven-development
description: Write the failing test before the code it demands. Pass the entry gate before any code at all. Use this skill for any implementation, such as a bug fix, a small change, a refactor, or a quick ask. Use it when you execute plan steps, where it governs the test cycle in a writing-plans task file. It decides how one test is written. It does not decide which behaviours get tests, or at what level. That is test-plan. The entry gate asks file-or-inline before the first line of code. Its exemption is a printed plan path or a queue claim receipt. Trigger words include "add a test", "fix this bug", "write tests for this", "just make this change", and "no plan, just do it". It also answers a green run that proves nothing, such as "the test passed on its first run". A first-run pass is a bug in the test. It owns the regression guard after a bug fix. Trigger phrases are "the bug is fixed, make sure it stays fixed" and "add a test so this cannot come back". The fix is not done until a test fails without it.
compatibility: Requires ai-path and artefact and skill-msg and work-queue via uvx. Run with uvx --from chewcw-ai-path@latest ai-path && uvx --from chewcw-artefact@latest artefact && uvx --from chewcw-skill-msg@latest skill-msg && uvx --from chewcw-work-queue@latest work-queue
---

# Test-Driven Development

Message blocks use `uvx --from chewcw-skill-msg@latest skill-msg render <type>` (`render <type> --help` gives values). Run it with `uvx --from chewcw-skill-msg@latest skill-msg render <type>`. If that run fails, stop and report. A human-facing rendered block is chat text to print in the reply.

## Defaults

Every question names one default, marked `[default]` on one option.
Silence takes it. So does a run with no human present.
Say which default you took, and why, in one line.
A gate that decides whether work proceeds defaults to no.
A default never publishes, deletes, tags, merges, or rewrites shared history.

## The Iron Law

```
NO PRODUCTION CODE WITHOUT A FAILING TEST THAT DEMANDS IT
```

A test that was never seen to fail proves nothing. Code written before its
test is written to satisfy a guess, not a behavior.

Planned work does not skip this skill. A task file embeds cycle as Steps 1-4.

## The Entry Gate

Runs before production code, in every session. The cycle says how code gets written. The gate says whether this session may write it.

**The exemption comes first.** Work backed by a plan that passes `uvx --from chewcw-artefact@latest artefact plan verify <plan-dir>`, or by claimed queue item, passes. Print one receipt line. Go on:

Render the line in the reply with `uvx --from chewcw-skill-msg@latest skill-msg render test-driven-development-gate-receipt`, passing `receipt` as the plan path or claim receipt.

A receipt is a passing `uvx --from chewcw-artefact@latest artefact plan verify`, a plan path from disk, or the `artefact:` line of a `uvx --from chewcw-work-queue@latest work-queue claim` that is yours. With no receipt, gate fires.

**Otherwise, apply written rule.** A file recommendation asks. An inline recommendation skips ask. It builds inline in this session.

When inline wins, state: `Took inline because <reason>. Reply file to change it.` No entry-gate block renders.

For file, scale ask to size of work. A one-line fix gets one sentence.

Render the file ask in the reply with `uvx --from chewcw-skill-msg@latest skill-msg render test-driven-development-entry-gate`, passing `recommendation` and `reason`.

Default: stop. A missing answer takes no branch until an answer arrives.

The inline directory is the path `uvx --from chewcw-ai-path@latest ai-path inline` prints.

Requires `uvx --from chewcw-artefact@latest artefact`.

Recommend **file** when any of these is true: more than one file or module, an
architectural decision, more than about thirty minutes of work, ambiguous requirements,
a new dependency, or a change to a public contract. Otherwise recommend **inline**. An inline recommendation skips ask and builds inline in this session. The human may overrule in either direction.

Render inline and gate bodies first with `uvx --from chewcw-artefact@latest artefact format --kind inline --target file --body-only` and `uvx --from chewcw-artefact@latest artefact format --kind gate --target issue`.

Then follow `references/entry-gate.md` for both branches: exact file branch, the
inline short form, routes copy, and the unattended rule. That file holds the
procedure. This section is the trigger.

**No silent file branch.** A file recommendation waits for an answer. No reading of the request counts as an answer. "Just do it" is an answer to the ask, given after the ask. Writing production code without a printed receipt and without an answer has already broken this gate.

Silence never takes the file branch.
A file recommendation waits for a plain answer before any file is written.

## The Cycle

One behavior at a time. Three moves, in order:

1. **Red.** Write one test for one behavior the code must have. Name the
   behavior in the test title, not a task or spec identifier. Run it.
   Watch it fail. Check that it fails for the *expected reason* (assertion or the
   missing symbol — not an import error, not a typo in the test).
2. **Green.** Write the smallest change that makes that test pass. Nothing
   more. Run the test. Watch it pass.
3. **Commit.** Commit the test and the code together. Then refactor with
   tests green, if refactoring is needed.

Repeat per behavior. Do not batch: two behaviors in one red step is
speculative code in disguise.

## Bug Fixes (from systematic-debugging Phase 4)

Before any fix:

1. Write a test that **reproduces bug** — it fails on current tree for
   the reason the bug manifests.
2. A reproduction that cannot fail is not a reproduction. If you cannot make
   it fail, root cause is not found. Return to investigation.
3. Then fix. The fix turns reproduction green. The test stays in the
   suite.

## Unplanned and Small Work

No plan file exists for bug fix, small change, or quick ask. The cycle
holds:

1. List the behaviors the change must produce (one line each).
2. Red-green-commit each line in order.
3. Run the suite under the dispatch timeout before reporting done (see
   `verify-completion`).

## Anti-Drift Rules for Executors

Subagents and plan executors drift toward fake TDD. These rules are the guard:

- **Never trust unrun test.** Every red and every green is a command you
  ran and output you read. "It should pass" is not a result.
- **Bound every test run with the dispatch timeout.** Skip a second wrapper if
  the command has one.
  On timeout, report the blocked command and stop.
  Never report the full suite green after a timeout.
- **A test that passes on its first run is a bug in the test.** Stop. Either
  the behavior exists (delete the test or test the gap) or the
  test asserts nothing (an unfailable assert, a self-checking mock, a stub
  test). Fix the test before implementation.
- **A fix is not done until the test fails without it.** After fixing a bug,
  prove the guard test by reverting the fix or disabling the new branch. It must go red. A guard test never seen failing is untested. It is the one most likely to assert nothing. "Make sure it stays fixed" asks for that test, not a suite re-run.
- **Never write test and implementation in one step.** If both are on screen
  before the red run, delete the implementation and run the test.
- **A missing, skipped, or xfail test is an open defect**, not progress.
  Report it. Never hide it in a passing suite.
- **Test behavior, not implementation.** Assert on outputs and effects.
  Asserting on internal calls or private state tests the guess, not
  the behavior.

## Common Rationalizations

| Excuse | Reality |
|--------|---------|
| "It's a trivial change" | Trivial changes ship bugs too. The cycle is one red step, cheaper than the revert. |
| "There's no test framework here" | Write the smallest executable check that can fail (a script, an assert). One-off is allowed. Absent is not. |
| "I'll add tests after it works" | Tests written after the code encode the code's behavior, including its bugs. The red step decides behavior. |
| "The bug is flaky, I can't reproduce it" | Then Phase 1 is incomplete. Return to `systematic-debugging`. Do not fix blind. |
| "The plan already has the test code" | Good. Run it first. The red run is not optional. Step 2 exists because unrun tests lie. |

## Common Rationalizations, at the gate

These excuses skip the gate. The gate is the whole path.

| Excuse | Reality |
|--------|---------|
| "This is simple, I don't need a spec" | Simple inline work still needs its inline note. The ask is skipped. The note is not. |
| "I'll write the spec after I code it" | That is documentation, not entry. Decide before code, not after. |
| "The spec will slow us down" | Fifteen minutes of the ask beats hours of rework the human would not have approved. |
| "Requirements will change anyway" | Then file it and let the queue re-plan. An unanswered ask is no shortcut. |
| "The user knows what they want" | Then the rule decides inline or file. A clear request still needs its note or its ask. |
| "It's one big feature, and splitting it is overhead" | Big is exactly what recommends **file**. Size steers the recommendation. An inline recommendation skips the ask. |
| "I'll decompose during planning" | Planning is a later rung. The gate decides whether planning happens at all. |
| "They said 'just do it' earlier" | Earlier is not now. "Just do it" is an answer to the ask, and only after the ask. |
| "The plan is in my context, that is the receipt" | A receipt is a path you read from disk or a claim line you printed. Context is not a receipt. |

## See Also

- `test-plan` — what to test and at which level, before this cycle starts
- `writing-plans` — planned work embeds this cycle as task steps
- `systematic-debugging` — bug root cause before the reproduction test
- `verify-completion` — proving done after the last green run
- `references/entry-gate.md` — the ask, the two branches, and the routes copy

This skill governs how one test is written. It does not decide which behaviours deserve a test. That is `test-plan`. It runs first for a spec or plan about to be implemented.

Task files from `writing-plans` hold the cycle as Steps 1 to 4. Run those steps as written.

## Next skill

- After the last green run: `verify-completion` - pass the passing test output.
