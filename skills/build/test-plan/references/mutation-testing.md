# Mutation testing: when it pays, and what it costs

Read this before the first mutant run in a project, and before promising anyone a
mutation gate.

## What it measures

Coverage asks: did the line run? Mutation testing asks: **would the suite notice
if the behaviour were wrong?** A tool injects small changes into the code — flip a
comparison, negate a condition, return a constant, delete a call — and runs the
suite against each one.

- A **killed** mutant made a test fail. The suite noticed.
- A **surviving** mutant kept the suite green. Either the behaviour is untested,
  the assertion is too weak, or the mutant is equivalent.

The property that matters: **delete an assertion and coverage does not move.
Mutation score drops.** That makes it the only common metric that a test-writing
agent cannot satisfy without actually solving the problem.

## Why it matters more with agents in the loop

An agent raises coverage cheaply. A test that calls a function and asserts the
result is not `null` covers the line and verifies almost nothing.

Observed in the wild, not theory:

- A reported experiment: a file at **100% statement, 75% branch coverage, with no
  direct unit tests**, where Stryker found **13 surviving mutants**.
- Roughly **27% of mutants survive** on audited projects that had already passed
  external review — those are injected bugs the suite would not have caught.
- Feeding surviving mutants back to a test-writing agent improved fault detection
  by **8.56%** over the best existing LLM methods on Defects4J (AdverTest, 2026).

Confidence: the 13-mutant and 27% figures are single-source and should be read as
illustrative. The 8.56% figure is a published benchmark result and is the one to
cite. A "63.3% over classic methods" figure also circulates second-hand — treat it
as unverified until you read the paper yourself.

## The cost, honestly

Runtime scales as `mutants × suite runtime`.

- 1,000 mutants against a 60-second suite is roughly 16 hours.
- A 10k-line JavaScript project with 500 tests can generate about 8,000 mutants,
  which is where a four-hour CI job comes from.

**Full-suite mutation on every commit is a non-starter.** Every source that
discusses adoption says the same thing: the concept was never the problem, the
operating loop was.

## What makes it usable

1. **`coverageAnalysis: perTest`.** Run only the tests that cover the mutated
   file, not the whole suite. Reportedly an order of magnitude of savings on its
   own.
2. **Diff-aware mutation.** Mutate only what the change touched. Feedback lands on
   the mutants that change introduced, which is the only set anyone can act on.
3. **Incremental cache.** Reuse the previous result for unchanged files.
4. **A threshold that fails the build.** Surviving mutants above the threshold are
   failures, not warnings. A warning nobody owns is worse than no gate.

With the first three, reported median runtimes land under three minutes, or
"2-5 minutes added to a healthy pipeline".

## Decisions this repo's test-plan writes

| Change shape | Decision |
|---|---|
| Money, auth, permissions, a parser, a state machine, a security boundary | **Required**, diff-aware, survivors fail |
| Ordinary business logic with real branching | **Recommended**, diff-aware, triage the first survivor of each run |
| Glue, config, generated code, UI layout | **Off**, and say why |
| Suite under 50% line coverage | **Off until coverage passes.** A mutant run on a barely-covered suite measures nothing and costs the most |

Systems report the same floor: do not start below about 50% coverage, and do not
start on legacy code with no tests.

## Thresholds

A starting point, not a target to chase:

- **Break the build** below 50% mutation score on the changed files.
- **Warn** between 50% and 60%.
- **Green** above 80%.

Set the threshold on the **changed files**, not the repo. A repo-wide score is a
number nobody can move in one change, and it fails a PR for debt that PR did not
create.

## Equivalent mutants

A mutant that changes the code but not the behaviour — a condition that is
logically redundant, a return that no caller observes. These are unavoidable, and
they are what kills mutation gates in practice: nobody knows what to do with them,
so the gate becomes noise.

Record each one, in the repo, in the same shape this repo already uses for a
rejected idea. `<out-of-scope-dir>` is the directory `ai-path out-of-scope` prints.
Where neither `ai-path` nor `uvx` is available, use `.ai/out-of-scope/` and say once
that you fell back to it.

```
<out-of-scope-dir>/mutant-<file>-<line>-<mutation>.md

Equivalent because: <the reasoning, one line>
Evidence: <the test that would have to exist, or why no test can observe this>
```

A survivor triaged as "probably equivalent" with nothing written down is the start
of the gate being ignored.

## Tools, by stack

| Stack | Tool |
|---|---|
| JavaScript, TypeScript | Stryker (`@stryker-mutator/core`) |
| .NET, Scala | Stryker |
| JVM | PIT (pitest) |
| Python | `mutmut`, `cosmic-ray` |
| Rust | `cargo-mutants` |
| Go | `go-mutesting`, `gremlins` |

Pick the maintained one for the stack already in use. This skill names a policy
and a threshold. It does not install a tool.

## When there is no tool, or no time

The two- or three-mutant manual check in the main file is the cheap substitute:
break a behaviour on purpose, run the suite, and see whether it stays green. It
finds the shallow-assertion pattern on the riskiest behaviours without a runner.

It is not a substitute for a gate, and it should not be reported as a mutation
score. Say which one ran.

## Sources

- PIT: Assessing and Improving the Mutation Testing Practice, arXiv 1601.02351
- Stryker, `coverageAnalysis` and `thresholds` configuration docs
- AdverTest / "Test vs Mutant" (2026), Defects4J fault-detection benchmark
- CircleCI, "What is mutation testing" — on runtime scaling and equivalent mutants
- Autotomy, "Mutation testing takes 4 hours. How do teams actually use it in CI?"
- Olympix/Olympix-style diff-aware mutation write-ups — the 27% survivor figure
- Böckeler's maintainability-sensor experiment — the 100%-coverage, 13-survivor case
