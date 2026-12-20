---
name: test-driven-development
description: Write the failing test before the code it demands. Pass the entry gate before any code at all. Use this skill for any implementation, such as a bug fix, a small change, a refactor, or a quick ask. Use it when you execute plan steps, where it governs the test cycle in a writing-plans task file. It decides how one test is written. It does not decide which behaviours get tests, or at what level. That is test-plan. The entry gate asks file-or-inline before the first line of code. Its exemption is a printed plan path or a queue claim receipt. Trigger words include "add a test", "fix this bug", "write tests for this", "just make this change", and "no plan, just do it". It also answers a green run that proves nothing, such as "the test passed on its first run". A first-run pass is a bug in the test. It owns the regression guard after a bug fix. Trigger phrases are "the bug is fixed, make sure it stays fixed" and "add a test so this cannot come back". The fix is not done until a test fails without it.
compatibility: Requires ai-path and artefact on PATH or via uvx. Run with uvx --from chewcw-ai-path@latest ai-path && uvx --from chewcw-artefact@latest artefact
---

# Test-Driven Development

## Defaults

Every question here names one default, marked `[default]` on one option.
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

Planned work does not skip this skill: a `writing-plans` task file embeds the
cycle below as Steps 1-4. This skill governs how those steps are actually run
— the plan says what, this says how.

## The Entry Gate

Runs before the first line of production code, in every session, at every size. It is
the one rung above the cycle: the cycle says how code gets written, the gate says
whether this session is allowed to write it.

**The exemption comes first.** Work backed by a plan that passes `artefact plan verify <plan-dir>`, or by a claimed queue item, passes. Print one receipt line, then go on:

```
gate: exempt — plan verify .ai/plans/2026-12-08-login
gate: exempt — claim #6 at agent:build
```

A receipt is a passing `artefact plan verify`, a plan path from disk, or the `artefact:` line of a `work-queue claim` that is yours. With no receipt, the gate fires.

**Otherwise, ask.** One message, two branches, one recommendation. Scale it to the size
of the ask: a one-line typo fix gets one short sentence, not a page.

```
No plan and no claim backs this change.
- File: I create the issue, route it, and stop. The queue builds it later.
- Inline: I write a short spec-and-plan note to the inline directory and build it here.
Recommendation: inline — one file, no open decisions.
Which one?
```

Default: file. A missing answer files the work instead of building it.

The inline directory is the path `ai-path inline` prints. Where neither `ai-path` nor `uvx` is available, use `.ai/inline/` and say once that you fell back to it.

Requires `artefact` on PATH or through `uvx --from chewcw-artefact@latest artefact`. With no tool, draft from the fallback lists in the entry gate reference and say once that you fell back to hand drafting.

Recommend **file** when any of these is true: more than one file or module, an
architectural decision, more than about thirty minutes of work, ambiguous requirements,
a new dependency, or a change to a public contract. Otherwise recommend **inline**. The
human may overrule in either direction, and the ask never proceeds on its own.

Render inline and gate bodies first with `artefact format --kind inline --target file --body-only` and `artefact format --kind gate --target issue`.

Then follow `references/entry-gate.md` for both branches: the exact file branch, the
inline short form, the routes copy, and the unattended rule. That file is the whole
procedure. This section is the trigger.

**No silent implementation.** There is no size that skips the ask, and no reading of the
request that counts as an answer. "Just do it" is an answer to the ask, given after the
ask. A session that writes production code without a printed receipt and without an
answer has already broken this gate.

## The Cycle

One behavior at a time. Three moves, in order:

1. **Red.** Write one test that names one behavior the code must have. State
   it in the test title as behavior, not as a task or spec identifier. Run it.
   Watch it fail. Check that it fails for the *expected reason* (assertion or the
   missing symbol — not an import error, not a typo in the test itself).
2. **Green.** Write the smallest change that makes that test pass. Nothing
   more. Run the test again. Watch it pass.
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
   `verify-completion`).

## Anti-Drift Rules for Executors

Subagents and plan executors drift toward fake TDD. These rules are the guard:

- **Never trust an unrun test.** Every red and every green is a command you
  ran and output you read. "It should pass" is not a result.
- **A test that passes on its first run is a bug in the test.** Stop. Either
  the behavior already exists (delete the test or test the actual gap) or the
  test asserts nothing (an assert that cannot fail, a mock checking itself,
  a test of a stub). Fix the test before any implementation.
- **A fix is not done until the test fails without it.** After fixing a bug,
  the guard test goes in and you prove it by reverting the fix or disabling the
  new branch: the test must go red. A guard test written after the fix and
  never seen failing is untested, and it is the one most likely to assert
  nothing. "Make sure it stays fixed" is a request for that test, not for a
  re-run of the suite.
- **Never write test and implementation in one step.** If you catch yourself
  with both on screen before the red run, delete the implementation part and
  run the test first.
- **A missing, skipped, or xfail test is an open defect**, not progress.
  Report it. Never hide it in a passing suite.
- **Test behavior, not implementation.** Assert on outputs and effects.
  Asserting on internal calls or private state is a test of the guess, not
  the behavior.

## Common Rationalizations

| Excuse | Reality |
|--------|---------|
| "It's a trivial change" | Trivial changes ship bugs too. The cycle is one red step — cheaper than the revert. |
| "There's no test framework here" | Write the smallest executable check that can fail (a script, an assert). One-off is allowed. Absent is not. |
| "I'll add tests after it works" | Tests written after the code encode the code's behavior, including its bugs. The red step is where behavior gets decided. |
| "The bug is flaky, I can't reproduce it" | Then Phase 1 is incomplete. Return to `systematic-debugging`. Do not fix blind. |
| "The plan already has the test code" | Good — run it first anyway. The red run is not optional. The plan's Step 2 exists because unrun tests lie. |

## Common Rationalizations, at the gate

These are the excuses for skipping the entry gate, carried over from the standalone spec
skill this gate replaced. That skill is no longer installed. The gate is the whole path.

| Excuse | Reality |
|--------|---------|
| "This is simple, I don't need a spec" | Simple work does not need a *long* note, but it still needs the ask answered. One line is a fine inline note. |
| "I'll write the spec after I code it" | That is documentation, not entry. The point is to decide before code, not to describe it after. |
| "The spec will slow us down" | Fifteen minutes of the ask beats hours of rework on work the human would not have approved. |
| "Requirements will change anyway" | Then file it and let the queue re-plan. An unanswered ask is not a shortcut past that. |
| "The user knows what they want" | Then the ask costs one line to answer. A clear request still has an unstated entry decision. |
| "It's one big feature, and splitting it is overhead" | Big is exactly what recommends **file**. Size steers the recommendation. It never steers the ask. |
| "I'll decompose during planning" | Planning is a later rung. The gate decides whether planning happens at all. |
| "They said 'just do it' earlier" | Earlier is not now. "Just do it" is an answer to the ask, and only after the ask. |
| "The plan is in my context, that is the receipt" | A receipt is a path you read from disk or a claim line you printed. Context is not a receipt. |

## See Also

- `test-plan` — what to test and at which level, before this cycle starts
- `writing-plans` — planned work embeds this cycle as task steps
- `systematic-debugging` — bug root cause before the reproduction test
- `verify-completion` — proving done after the last green run
- `references/entry-gate.md` — the ask, the two branches, and the routes copy

This skill governs how one test is written. It does not decide which behaviours
deserve a test, or whether the suite would notice a bug — that is `test-plan`,
and it runs first when a spec or plan is about to be implemented.

Task files from `writing-plans` hold the cycle as Steps 1 to 4. Run those steps as written. The red run is not optional even when the plan pastes test code.

## Next skill

- After the last green run: `verify-completion` - pass the passing test output.
