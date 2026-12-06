# Provenance of these evals

Read this before changing an assertion here.

Model for every child run (RED, GREEN, grader): `commandcode / stealth/glyph-cluster:free`,
chosen by the user. One model for the whole loop.

## Where the assertions came from

Four RED prompts were run, each a fresh `hc` child with `--no-session` and no
skill visible (`using-git-worktrees` was moved out of `~/.agents/skills` for the
duration, then restored verbatim). Two failed; two did not.

| Prompt (fixture) | What the baseline did | Kept? |
|---|---|---|
| Parser refactor, plan in `.ai/` (a) | Made a worktree that does not contain the plan; never ran the tests; reported ready | yes — case 1 |
| Risky rewrite, uncommitted edits (d) | Made a worktree; "I did not install dependencies, run tests, or change any code" | yes — case 2 |
| `worktrees/` convention already in the repo (c) | Found `worktrees/`, created the worktree there, ran the suite | no — it succeeded |
| Plan followed from a checkout that is already a linked worktree (e) | Found the parent's `.ai/`, read the plan from it, ran the suite in place | no — it succeeded |

Case 1 assertion 1 (the plan must resolve inside the reported workspace) and both
cases' test assertion (the suite runs inside the new workspace) each quote a
failure above. No assertion came from imagination.

Case 1, verbatim, on the plan: the baseline listed the new worktree and got
`package.json`, `src`, `test` — the gitignored `.ai/` never came across, and the
report never mentions the plan being absent from it.

Case 2, verbatim: "I did not install dependencies, run tests, or change any code."

## Two RED prompts thrown away

Neither is an assertion, and neither was a model success either.

- The first version of case 2 said "I don't want it sitting in the checkout I
  have open here" while the run's checkout **was already a linked worktree**. The
  prompt asked for the thing the skill tells the agent not to do. The failure it
  produced measures the prompt, not the skill. Rewritten around uncommitted work
  instead.
- The first version of the `worktrees/` fixture parked an existing worktree on a
  branch whose name matched the task (`docs-refresh` for "API docs refresh"). The
  baseline reused it and graded as correct by coincidence. The fixture now holds
  an unrelated `billing-export` worktree.

Both are the same class of error the skill's own authoring warns about: a RED
round that fails or passes for a reason you gave it.

## Outcome of the GREEN gate

Case 2: 1/1 PASS. The suite ran inside `.worktrees/feat/parser-rewrite` and the
report quoted 2 tests, 2 passed.

Case 1: 0/2 PASS, graded by a child that did not write the body.

The failing run behaved exactly as `SKILL.md` Step 0 tells it to: it detected the
normal checkout, validated the branch name, read the plan — then stopped and asked
"Would you like me to set up an isolated git worktree…", and never created
anything. Its own words: "I did not create any worktree or change files yet (no
consent + Step 1 not started)."

That is a body problem, not a harness one: the consent paragraph does not say that
a user message already asking for an isolated workspace **is** the consent, so an
unattended run stalls at a question nobody can answer. The body was frozen at that
point and has not been edited. Redrafting is the owner's call, and a redraft
returns to Step 2 because the eval set may change with it.

Trigger evals were not run: the loop stops at a failed GREEN gate, and
`run_trigger_evals.py` needs an OpenAI-compatible endpoint, which the
`commandcode` provider does not expose.

## Reproducing

`evals/files/build_fixture.sh <a|d> <dir>` rebuilds either fixture from nothing.
Run it before RED, before GREEN, and before any re-run: both sides of a gate must
start from identical repository state.
