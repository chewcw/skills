---
name: author-skill
description: Create a new agent skill with its evals, from an observed failure rather than from imagination. Use when the user asks to create a new skill, add a skill, or turn a repeated behaviour into one — "create a skill for X", "make a skill that does Y", "turn this into a skill", "we keep doing Y by hand, make it a skill". Not for editing an existing skill's wording or description, which is a normal edit.
---

# Author a skill

## Defaults

Every question here names one default, marked `[default]` on one option.
Silence takes it. So does a run with no human present.
Say which default you took, and why, in one line.
A gate that decides whether work proceeds defaults to no.
A default never publishes, deletes, tags, merges, or rewrites shared history.

Two rules that do not bend:

1. **No skill without an observed failure.** If an agent with no skill does the task correctly, the skill is dead weight. Say so and stop.
2. **The body is written once.** After the draft, only the frontmatter description changes. A gate that fails is reported, never patched away.

Why the second rule: rewriting the body to pass its own evals produces a skill fitted to the test. The evals stop being evidence and become a mirror.

## Before anything else — the `hc` gate

Every run in this process is an `hc` child. Before Step 0, before any writing,
verify that `hc` exists and answers on this host:

```bash
command -v hc && hc ls >/dev/null 2>&1 && echo HC_OK
```

If that does not print `HC_OK`, **stop immediately**. Report that `hc` is not
available and end the turn. No step runs, no child launches, nothing is written.
Do not look for a substitute — not `pi -p`, not a built-in task tool, not `tmux`
or `nohup`. A one-shot print mode cannot be watched, steered, or given another
turn, so a RED/GREEN loop run through one is not this process.

If `hc` stops answering mid-process, stop and report what completed. Re-check
with the same command whenever in doubt.

## Step 0 — Does it already exist

Search the project you are standing in before building. `--root` widens the
search to a named project when you are not standing in it.

```bash
python3 <this-skill-dir>/scripts/run_trigger_evals.py --dry-run | grep -i <topic>
grep -ril "<topic>" --include=SKILL.md . | head
```

If one covers it, say which and stop. Extending an existing skill is a normal edit, not this skill.

## How to run a child

All three runs — RED, GREEN, grader — go through `hc`. The full launch mechanics
— exact commands, why the brief goes through a file, `--no-session`, one terminal
per run, the `~/.agents/skills` snapshot guard, and mid-process failure handling —
live in `references/subagent-briefs.md` under **Launching**. Read it before the
first launch.

Model: children default to the parent's `$PI_PROVIDER` / `$PI_MODEL`. If the user
named a model or provider, use theirs for every child and for the trigger evals
(`SKILL_PROVIDER` / `SKILL_MODEL`) — the parent is the default, not a hard gate.

Default: the parent model and provider. Ask nothing.

Whatever is chosen stays fixed for the whole loop, and goes in the final report.

## Step 1 — RED gate

Write 2–3 task prompts a real user would type, and hand the child the same real
inputs a user would: a sample postmortem, a spark diff, a fixture. A baseline
starved of inputs fails for the wrong reason — it invents a template, and you
record your own missing fixture as a model failure. This skill's own authoring
produced both outcomes on one task for exactly that reason.

The child must not be told a skill exists, must not see this conversation, and
must not be asked about evals. It just does the task.

Run one fresh child per prompt with the RED brief in `references/subagent-briefs.md`,
using the commands above.

Record verbatim: what it did, in order, and what it got wrong.

- **No failure observed → stop.** Tell the user the skill is unnecessary and quote what the agent did right. Do not build it out of enthusiasm.
- **Failure observed → proceed.** Those failures are the assertions (Step 2) and the description keywords (Step 3).

## Step 2 — Write the evals from the failures

One case per RED prompt. The assertions are what the failing agent failed to do, phrased as observable properties.

- `evals/evals.json` — needs **both** `expectations` and `assertions`, identical content. See `references/evals-format.md` for why.
- `evals/eval_set.json` — at least 3 `should_trigger: true`, at least 3 near-miss `false`. Positives must be phrasings from the RED prompts, not paraphrases of the skill name.

**A negative case must name a skill that is in the roster.** The roster is only the
model-invocable skills: a skill with `disable-model-invocation: true` is never
offered to the router, so a case asserting it should *not* load proves nothing.
Worse, it scores a false positive when the model picks the nearest neighbour that
was actually available.

When a query's real owner is human-invoked, you have two honest options, and one
dishonest one:

- The query belongs to no roster skill → drop the case.
- The query belongs to a *different* roster skill → move the case there, as a
  positive. Never leave it as another skill's negative.
- Retargeting it as a negative for the nearest neighbour is the dishonest option.
  It rewards the roster for a skill the roster cannot contain.

Before finishing, read every `false` case and name the skill that *should* answer
it. If that skill is human-invoked, or absent from the roster, the case is
unscorable. `python3 <this-skill-dir>/scripts/run_trigger_evals.py --dry-run`
prints the roster the model actually sees; check your negatives against it.

```bash
python3 <this-skill-dir>/scripts/validate_evals.py <skill-name>
```

Exit 0 before writing the body. Exit 10 = warnings only; read them, they are usually real. Exit 1 = fix it.

Scaffolding is optional (example path only, not bundled): `python3 <skillforge>/scripts/init_skill.py <name> --path .` creates the directory shape, but its `TODO` placeholders are not evals. Replace every one.

## Step 3 — Draft the body, once

Every assertion should map to something in the body. If an assertion has no corresponding instruction, the body is wrong, not the assertion.

Description rules: trigger conditions only, third person, symptom keywords taken from the RED prompts, no workflow summary (agents follow a summary and skip the body).

Budget: `SKILL.md` under 1,500 words. Depth goes to `references/`, loaded on demand.

If the flow hands off to a later skill, end the body with a `## Next skill` section.
Each entry states the condition, the skill name in backticks, what to pass, and when to stop.
Omit the section when no later skill runs after this flow.
Do not list entry routes, prerequisites, boundaries, or a calling skill that resumes its own flow.

**The body is frozen from here.**

## Step 4 — GREEN gate

Run one fresh child per RED prompt, handing it the `SKILL.md` path explicitly —
GREEN brief in `references/subagent-briefs.md`. Then a **different** fresh child
grades the transcript against the assertions — grader brief, same file. You never
grade your own draft, and the grader never wrote it.

- **All assertions pass → Step 5.**
- **Any fails → STOP.** Do not rewrite the body. Report the failing transcript, the assertion it broke, and your best guess at the cause. Whether to redraft is the human's call. A redraft returns to Step 2, because the eval set may now be wrong too.

## Step 5 — Iterate the description only

```bash
python3 <this-skill-dir>/scripts/run_trigger_evals.py --dry-run <skill-name>          # roster sanity, no model
python3 <this-skill-dir>/scripts/run_trigger_evals.py --model "${SKILL_MODEL:-$PI_MODEL}" <skill-name>    # real scoring, same model as the children
```

Edit **only** the frontmatter `description`. Never the body, never the evals.

Each iteration: read the failure list, add the words users actually typed for the cases you missed, delete wording that pulls in the near-misses you wrongly fired on.

Cap: **5 iterations.** Then report residual failures and stop. A description that will not converge means the boundary between this skill and a neighbour is wrong — report that instead of widening the description until everything matches.

## Step 6 — Report, then stop

The skill directory goes **at the project root of the project being authored in**
— the project whose skills the new one will live beside. Never into
`~/.agents/skills`: a symlink there makes the skill live for every agent in every
project the moment it exists, before anyone has read it.

The human verifies the skill and creates the symlink. You do not.

Give the user:

| Item | Evidence |
|---|---|
| RED | verbatim failure(s), one line each |
| GREEN | assertions passed / total, grader name or model |
| Triggers | score, iterations used |
| Residual | any failure still open, and why it was not fixed |

Do not commit. Do not symlink into `~/.agents/skills` — that is the human's step,
after they have read the skill.

## Verification

Before reporting, every box must be true:

- [ ] RED: a fresh subagent actually failed, and its failure is quoted in my report
- [ ] the model that ran is named in the report, and is the user's choice or the parent's
- [ ] `evals/evals.json` carries both `expectations` and `assertions`, identical per case
- [ ] `evals/eval_set.json` has at least 3 `true` and 3 `false`
- [ ] `python3 <this-skill-dir>/scripts/validate_evals.py <skill-name>` exits 0
- [ ] GREEN: every assertion PASS, graded by a subagent that did not write the draft
- [ ] description iterations used ≤ 5
- [ ] `~/.agents/skills` is unchanged by every child run
- [ ] the skill directory sits at the project root, not symlinked anywhere
- [ ] nothing committed

## Anti-patterns

- Writing the body first, then evals to match it. The evals become a mirror.
- Assertions nobody observed, justified as "obvious".
- Grading your own draft, or reusing the RED subagent for GREEN.
- A description that summarises the workflow.
- Rewriting the body to turn GREEN green.
- Skipping RED because the failure "is clear".
- Leaving `TODO` placeholders in `evals/`.

## Files

The three references describe the loop in detail. They are loaded on demand, not
before.

- `references/evals-format.md` — the two eval files, both keys, path base, exit codes.
- `references/subagent-briefs.md` — RED, GREEN and grader briefs, plus contamination rules.
- `references/loop-rules.md` — what counts as body vs description, failure handling, escalation format.

## Where the scripts live and what they treat as the project

The tools this skill runs are in `scripts/`, **inside this skill**. They are
generic, not tied to the repository this skill was authored in:

- The project whose skills are checked or scored is the **current working
directory**, unless `--root <path>` says otherwise.
- Every script also accepts a skill directory as a positional argument, so a
  skill anywhere on disk can be checked without any root at all.
- Nothing hardcodes this repository, `~/.agents/skills`, or any skill name.

Installed as a symlink into `~/.agents/skills`, the skill works from any project:
`<this-skill-dir>` resolves through the symlink to the repository copy, and the
project is whatever directory the user is standing in.
