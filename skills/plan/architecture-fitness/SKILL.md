---
name: architecture-fitness
description: "Formalize selected architectural constraints into executable fitness definitions. Use when a candidate constraints file holds enforceable items that need a rule, a pass or fail condition, and an execution method. Use when the user asks to define fitness functions or turn one selected candidate into a check. Not for discovering constraints, which stays with the architect skill. Not for running checks, which stays with a later execution step."
compatibility: Requires ai-path via uvx. Run with uvx --from chewcw-ai-path@latest ai-path
---

# Architecture fitness

## Defaults

Every question here names one default, marked `[default]` on one option.
Silence takes it. So does a run with no human present.
Say which default you took, and why, in one line.
A gate that decides whether work proceeds defaults to no.
A default never publishes, deletes, tags, merges, or rewrites shared history.

## Formalize step

Read one candidate file with `uvx --from chewcw-ai-path@latest ai-path get candidate-constraints --name <file>`.
Run `uvx --from chewcw-ai-path@latest ai-path list candidate-constraints` when the user names no file.
Ask the user to choose the file when the list holds more than one file.
Formalize only items with sort class enforceable.
Write no definition for a rationale item.
Write no definition for a non-automatable item.
State the skipped item count in the closing report.

## Fields step

Carry five core fields in each definition, in this order.
The fields are source trace, rule, pass or fail condition, execution method, and trigger.
Keep the source trace from the candidate unchanged.
State the rule from the candidate statement.
Name a pass or fail condition that a tool can measure over the named artefact.
Name one existing tool, script, or CI command as the execution method.
The named method returns pass or fail for that artefact.
Name the event or stage that triggers the run.
Recommend the optional fields that fit the rule.
Optional fields are evidence, failure guidance, ownership, severity, and lifecycle state.
Ask the user which recommended fields to include.
[default] With no answer from the user, write the core five fields only.
Write each chosen optional field after trigger in this order: evidence, failure guidance, ownership, severity, lifecycle state.
An included lifecycle state starts at proposed.

## Output step

Write one definition per selected candidate.
Write the file with `uvx --from chewcw-ai-path@latest ai-path put fitness-functions --name YYYY-MM-DD-HHMMSS-<topic>-fitness.md`.
State the printed path in the closing report.
With no selected enforceable candidate, the fitness-functions file holds one line with the single word none.

## Guardrails step

Do not execute a fitness function in this step.
Do not run the named execution method.
Do not add a central runner, registry, or execution platform.
Do not replace an ordinary test with a definition.
Do not sweep stored candidate files from other runs.
Send a fresh architectural decision through the documentation-and-adrs skill.
If that skill is not installed, keep the source trace in each definition and continue.

## Close step

State the definition count, the fitness file path, and the skipped item count.
State the recommended optional fields and the user's choice or the taken default in the closing report.
