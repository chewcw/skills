---
name: architect
description: "architect this. design this before code. A change adds a new module. Several modules change at once. One area keeps breaking and needs a cleaner shape instead of another patch. Session state needs a home. Workarounds pile up around one area. A multi-module change needs a shape first. A system shape question comes before code."
compatibility: Requires ai-path and skill-msg on PATH or via uvx. Run with uvx --from chewcw-ai-path@latest ai-path && uvx --from chewcw-skill-msg@latest skill-msg
---

# Architect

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

Record the picked shape. Record the rejected shape and the reason it lost. Do not hide the loser.

## Output step

Write the sketch into the spec when a spec exists. With no spec, write it under the `ai-path brainstorm` directory. The sketch holds types, signatures, boundaries, state owners, scores, and the pick.

## ADR step

Send a durable choice through `documentation-and-adrs`. If that skill is not installed, write the ADR inline in the spec file and continue.

## Build loop step

Stop when code drifts from sketch signatures. Update the sketch or route to `spec-revalidate`. Do not let implementation outrun the design.

## Escalation step

For a large or contested design, point to `arena`. If `arena` is not installed, write two inline sketches side by side and state that no judge ran. Then ask the user to decide.

## Close step

Print the closing block with:

```bash
uvx --from chewcw-skill-msg@latest skill-msg report --title "Architect close" --line "sketch: <path>" --line "picked: <shape>"
```

`skill-msg report` names the sketch path and the picked shape as report lines. If neither `skill-msg` nor `uvx` is available, print the same block by hand. Write `## Architect close` and one bullet per line. Say once that you fell back.

## Next skill

Hand the sketch path to `writing-plans` and stop. If `writing-plans` is not installed, write the index file yourself and stop.
