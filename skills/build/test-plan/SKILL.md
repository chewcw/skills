---
name: test-plan
description: Decide what to test and at which level before code exists. This covers the unit, integration, and end-to-end mix for a spec or plan task. It also covers which criteria no test can reach, and whether the change earns mutation testing. Use this skill when a spec or plan is about to be implemented. Use it when a suite is green but nobody trusts it. Use it when an agent wrote most of the tests, or when someone asks "are these tests any good" or "do we have enough coverage". Not for the red-green cycle itself, which is test-driven-development.
compatibility: Requires work-queue and ai-path via uvx. Run with uvx --from chewcw-work-queue@latest work-queue && uvx --from chewcw-ai-path@latest ai-path
---

# Test Plan

## Defaults

Every question here names one default, marked `[default]` on one option.
Silence takes it. So does a run with no human present.
Say which default you took, and why, in one line.
A gate that decides whether work proceeds defaults to no.
A default never publishes, deletes, tags, merges, or rewrites shared history.

`test-driven-development` owns how a single test is written: the red run, the
green run, the refactor. It does not ask **which behaviours get a test at all**,
or **at what level**, or **whether the suite would notice a bug**. That is this
skill, and it runs before the first test is written.

The output is short: a level per behaviour, the criteria that no test can reach,
and one mutation decision. It fits in the plan task file, and it is the thing
`executing-plans` reads.

## Entry gate

- If the chat has no acceptance criteria, no spec section, and no plan task ref, stop. Name the missing criteria and ask nothing else. Do not move on until you get it. Default: stop. End the run.

One criteria source takes no ask. State the took line with its evidence.
Derived criteria in a plan index count as a criteria source.
- Do not search the repo for specs or plans to test-plan.

## When

- A spec or plan task is about to be implemented, and its acceptance criteria
  have no stated test level.
- A suite is green and someone does not believe it.
- **An agent wrote most of the tests.** This is the strongest trigger. An agent
  raises coverage cheaply with shallow assertions. Only the mutation score drops when
  an assertion is deleted. See `references/mutation-testing.md`.
- A bug reached production past a green suite. The post-mortem question is
  "which test should have caught it", and this skill answers it.
- Someone proposes a coverage target as the quality gate.

Skip it for a one-line change with an obvious assertion. Say so and move on: a
plan for a typo fix is the overhead this skill exists to prevent.

## Step 1 — One level per behaviour

For each acceptance criterion and derived criterion, name the level and the reason. Not every criterion
gets a test. The ones that do not are Step 2.

| Level | Use it when | Cost |
|---|---|---|
| **Unit** | one behaviour, one seam, no I/O, the failure modes are all in the arguments | cheapest, and the only level cheap enough to run on every save |
| **Integration** | the risk is the seam itself — the query, the serializer, the wiring, the framework's behaviour | slow to write once, fast forever. It catches the class of bug a mock hides |
| **End-to-end** | the risk is the whole path: auth, the multi-step flow, a redirect, a payment | slow, flaky, expensive. Keep the smallest number that proves the path |
| **None, checked by hand** | no automatable oracle — layout, copy, a visual state, a one-off data fix | record it as manual, with who checks and when |
| **None, not worth testing** | the behaviour is trivial or already covered by the language | say which, do not leave it blank |

The rule that decides most cases: **test at the lowest level that can fail for
the right reason.** A unit test that mocks the thing the bug would be in is the
mock proving itself. If the risk is the seam, the test has to cross the seam.

## Step 2 — The criteria no test can reach

List them explicitly. Silence reads as coverage.

- **Visual or layout** — needs a screenshot diff or a human. Choose one, name it.
- **Performance** — needs a benchmark with a budget, not an assertion. If the
  criterion is "under 200ms", that is a benchmark, and this skill says so.
- **Concurrency or ordering** — needs a deterministic harness or it is a flake.
  If there is none, the criterion is untested and that is a finding.
- **A non-functional requirement** ("accessible", "secure", "observable") —
  belongs to `security-review` or a dedicated audit, not to a unit test.
- **A one-off data correction** — verified by the query you ran and its output,
  recorded, not by a test that would have to recreate production state.

Each one gets a line: criterion, why no test, what checks it instead.

## Step 3 — The mutation decision

Mutation testing asks the question coverage cannot: **would the suite notice if
the behaviour were wrong?** Coverage counts lines that ran. Delete an assertion
and coverage does not move. The mutation score drops. That property is why it
matters most here, in a repo where agents write both the code and the tests.

Write one of these four, with the reason:

| Decision | When |
|---|---|
| **Required** | money, auth, permissions, a parser, a state machine, a security boundary |
| **Recommended** | ordinary business logic with real branching |
| **Off** | glue, config, generated code, UI layout, or a suite under 50% line coverage — a mutant run there measures nothing |
| **Off, no tool** | no mutation runner for this stack. Say so once rather than pretending |

If it is on, scope it: **diff-aware only**, on the changed files, and treat a
surviving mutant as a failure to triage rather than a warning to ignore.

Thresholds, tools per language, and the equivalent-mutant problem are in
`references/mutation-testing.md`. Read it before the first run, not after a
surviving mutant has confused someone.

## Step 4 — Write it where the executor reads it

Into the plan task file, or the spec's testing section, in this shape:

```markdown
## Test plan for <task or criterion set>

| Criterion | Level | Note |
|---|---|---|
| <criterion> | unit / integration / e2e / manual / none | <the reason, one clause> |

**No test can reach:** <criterion> — <what checks it instead>
**Mutation:** required / recommended / off — <reason>; diff-aware on <paths>; survivors fail.
**Suite before starting:** <command> — <current result>
```

The last line matters: a mutation run or a coverage question on an unknown
baseline produces an argument instead of a number.

## Rules that keep this honest

- **A coverage target is not a gate.** It measures execution, not verification.
  Say so when someone proposes one, and offer the mutation decision instead.
- **One level per criterion, chosen for the risk.** Stacking a unit and an e2e
  test on the same behaviour buys the slower one and no new information.
- **A test that cannot fail is worse than no test**, because it reports coverage.
  `test-driven-development` already refuses a test that passes on its first run.
  This skill refuses one that passes when the behaviour is broken.
- **Every "none" is a decision with a reason**, never a gap discovered later.
- **Do not plan tests for code that does not exist yet at a level you cannot
  reach.** If there is no harness for integration, that is Step 2's problem, not
  a reason to write a unit test that mocks the seam.

## Optional: prove the suite bites

The cheap version of mutation testing, when no runner exists for the stack:

1. Pick one behaviour the suite claims to cover.
2. Break it on purpose — invert a condition, return the wrong value.
3. Run the suite. If it stays green, the assertion is weak, and that is a real
   finding about the test, not a hypothetical.

This is `test-driven-development`'s "a test that passes on its first run is a bug
in the test", applied after the fact. Two or three of these on the riskiest
behaviours catch the shallow-assertion pattern without a tool.

## Red flags

- A criterion with no level, so the reader assumes it is tested.
- An integration risk covered by a unit test that mocks the seam.
- A coverage percentage offered as evidence the tests are good.
- Every criterion at the e2e level, which is slow, flaky, and no better.
- A mutation decision of "required" on a suite with no baseline or under 50%
  coverage.
- A surviving mutant triaged as "probably equivalent" with nobody recording it.
- `None` for a criterion with no reason written down.
- A test with no SC and no derived-criteria line behind it.

## Verification

Before the plan is handed to `executing-plans`:

- [ ] Every acceptance criterion has a level, or a `None` with a reason.
- [ ] Derived criteria have a level, or a `None` with a reason.
- [ ] Every integration risk has a test that crosses the seam.
- [ ] The list of criteria no test can reach is written, with what checks each.
- [ ] The mutation decision is one of the four, with its reason.
- [ ] If mutation is on, it is diff-aware and survivors are set to fail.
- [ ] The suite command and its current result are recorded.
- [ ] The plan names where the test plan lives, so the executor finds it.

## See Also

- `references/mutation-testing.md` — thresholds, tools, cost, equivalent mutants
- `test-driven-development` — the red-green cycle this decides the scope of
- `writing-plans` — where the test plan is written into a task file
- `systematic-debugging` — when a bug passed the suite, which test should have caught it
- `security-review` — the non-functional criterion a unit test cannot reach

## Next skill

- If execution from a plan follows: `executing-plans` - pass the criterion table from this skill.
