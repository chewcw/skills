---
name: architect
description: "architect this. design this before code. A change adds a new module. Several modules change at once. One area keeps breaking and needs a cleaner shape instead of another patch. Session state needs a home. Workarounds pile up around one area. A multi-module change needs a shape first. A system shape question comes before code."
compatibility: Requires ai-path and skill-msg via uvx. Run with uvx --from chewcw-ai-path@latest ai-path && uvx --from chewcw-skill-msg@latest skill-msg
---

# Architect

Message blocks use `skill-msg render <type>` (`render <type> --help` gives values). Run it with `uvx --from chewcw-skill-msg@latest skill-msg render <type>`. If that run fails, stop and report.

## Defaults

Every question here names one default, marked `[default]` on one option. Silence takes it. So does a run with no human present. Say which default you took, and why, in one line.

A gate that decides whether work proceeds defaults to no.

A default never publishes, deletes, tags, merges, or rewrites shared history.

## Trace step

Name every system the change touches. List the boundaries between them. Do not write code yet. Write only what the change touches and where data crosses a boundary.

## Invariants step

Name the owner of each piece of state. One module owns each state item. No module keeps a shadow copy. Every reader and writer goes through the owner's API.

## Two shapes step

Shape A and Shape B each state types, signatures, module boundaries, and state owners. Draw both before picking one. Each shape lists its modules, its public signatures, and which module owns which state.

## Scoring step

Score both shapes on single ownership, one way per task, caller knowledge, and cost to reverse. Write the score for each shape next to its name.

## Pick step

A clear score margin picks the shape with no ask. Record the pick, the loser, and the reason it lost. Do not hide the loser.
State: `Took <shape> because <clear score margin reason>. Reply <loser shape> to change it.`
With no human, put that line in the sketch and the report. Run no prompt.

A score tie takes the shape that leads on single ownership.
If that criterion ties, use one way per task, then caller knowledge, then cost to reverse.
Name the loser and the reason it lost in the pick line.
A fact-contested design still asks the user to pick. Contested means the judges disagree on a fact, not on taste.
With no judge, state the agent-scored pick and name that no judge ran. Ask only when scores tie and the rubric cannot separate them.

## Candidate constraints step

Inspect the decisions and design artefacts at hand in this run.
Do not sweep stored decision records from other runs.
Sort each boundary, invariant, ownership rule, and quality attribute found.
An item is enforceable only when a tool can give a pass or fail result over a named artefact.
An item is rationale when it explains a choice and states no testable rule.
An item is non-automatable when no tool can read the artefact the rule needs.
Write every inspected item in field order: source trace, item type, sort class, statement.
An enforceable item carries the rule as its statement and names the artefact a tool could check.
An item in either other class carries the reason for its class as its statement.
Write no inspected items as one line with the single word none.
Write the file with `uvx --from chewcw-ai-path@latest ai-path put candidate-constraints --name YYYY-MM-DD-HHMMSS-<topic>-candidates.md`.
State the printed path in the closing report.
Do not define a fitness function in this step.
Do not execute a check in this step.
Write no trigger, execution method, evidence, severity, or lifecycle field.
Formalization belongs to a later step in the architecture-fitness workflow.

## Output step

Write the sketch into the spec when a spec exists. With no spec, write it under the `uvx --from chewcw-ai-path@latest ai-path brainstorm` directory. The sketch holds types, signatures, boundaries, state owners, scores, and the pick.

## ADR step

Send a durable choice through `documentation-and-adrs`. If that skill is not installed, write the ADR inline in the spec file and continue.

## Build loop step

Stop when code drifts from sketch signatures. Update the sketch or route to `spec-revalidate`. Do not let implementation outrun the design.

## Escalation step

For a large or contested design, point to `arena`. If `arena` is not installed, write two inline sketches side by side and state that no judge ran. With a judge, a score tie takes the score leader in the Pick step. With no judge, record the agent-scored pick. Ask the user only when the scores tie and the rubric cannot separate them.

## Close step

Print the closing block with `uvx --from chewcw-skill-msg@latest skill-msg render architect-close`, passing `sketch` and `picked`.

## Next skill

Hand the sketch path to `writing-plans` and stop. If `writing-plans` is not installed, write the index file yourself and stop.
