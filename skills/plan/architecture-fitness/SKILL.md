---
name: architecture-fitness
description: "Formalize selected architectural constraints into executable fitness definitions, run stored definitions for evidence, and manage their lifecycle. Use when a candidate constraints file holds enforceable items that need a rule, a pass or fail condition, and an execution method. Use when the user asks to define fitness functions, turn one selected candidate into a check, or run fitness definitions for evidence. Use when the user asks to move a fitness definition through its lifecycle, assess a violation, or review obsolete checks. Not for discovering constraints, which stays with the architect skill."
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

## Execute step

Read one fitness file with `uvx --from chewcw-ai-path@latest ai-path get fitness-functions --name <file>`.
Run `uvx --from chewcw-ai-path@latest ai-path list fitness-functions` when the user names no file.
Ask the user to choose the file when the list holds more than one file.
Run this step only on a stored fitness file.
A formalize request never runs this step.
Name the stage from the user request when the request names one.
With a named stage, run only definitions whose trigger matches that stage.
Match the whole trigger phrase. Ignore case only.
With no named stage, run every definition in the file.
State the skipped count for stage mismatches in the closing report.
Run each named execution method as written.
Run each command from the target project root.
CI runs the same named command from project configuration.
Use no central runner. Add no runner script.
State no pass for a command you did not run.

## Verdict step

Pass needs exit code zero and output that meets the stated condition.
Fail records a nonzero exit code.
Fail also records output that does not meet the stated condition.
Error records a command that cannot start.
Error also records a condition that no output can judge.
Read no error as a pass.

## Run file step

Write one run file per execution.
Write the file with `uvx --from chewcw-ai-path@latest ai-path put fitness-functions --name YYYY-MM-DD-HHMMSS-<topic>-fitness-run.md`.
Write one line per attempted definition.
Carry source trace, fitness file name, trigger, command, condition, verdict, and exit code on each line.
Carry failure guidance on a fail line when the definition carries it.
Copy no full command output into the run file.
The command on the line is the replay path.
With a none fitness file, write one line with the single word none.
Edit no definition in the fitness file during execution.
State the run file path as code-review evidence in the closing report.

## Lifecycle step

Read one fitness file with `uvx --from chewcw-ai-path@latest ai-path get fitness-functions --name <file>`.
Run `uvx --from chewcw-ai-path@latest ai-path list fitness-functions` when the user names no file.
Ask the user to choose the file whose name ends in -fitness.md when the list holds more than one file.
Name the definition and the new state from the user request.
The five lifecycle states are proposed, active, violated, revised, and retired.
Legal moves are proposed to active, active to violated, violated to active, and violated to revised.
The remaining legal moves are active to revised, revised to active, and any state to retired.
Refuse a move outside the legal set. Write no file on a refused move.
State the refused move in the closing report.
Write the lifecycle state field when the definition carries none. Its first value is proposed.
Set the lifecycle state value on the definition line.
Append one dated note to the definition line for each move.
Name the run file that caused the violation in the note.
Keep the original source trace on every revision.
Write the changed file with `uvx --from chewcw-ai-path@latest ai-path put fitness-functions --name <file> --force`.
Name the Accepted ADR id in the note for a revision or retirement.
Carry the prior rule text in the note for a revision or a retirement.
A revision or a retirement needs an Accepted ADR in the decisions folder.
Run `uvx --from chewcw-ai-path@latest ai-path list decisions` to find the decision file.
Read the decision file with `uvx --from chewcw-ai-path@latest ai-path get decisions --name <file>` to check its Accepted status.
With no Accepted ADR, write a Proposed ADR through the documentation-and-adrs skill.
Stop before the move after you write the Proposed ADR.
Report the missing Accepted ADR in the closing report.
If the documentation-and-adrs skill is not installed, stop before the move and report the missing ADR.

## Assessment step

Read one run file with `uvx --from chewcw-ai-path@latest ai-path get fitness-functions --name <run-file>`.
Run `uvx --from chewcw-ai-path@latest ai-path list fitness-functions` when the user names no file.
Ask the user to choose the file whose name ends in -fitness-run.md when the list holds more than one file.
Read the fitness file name and source trace on each fail line.
Read each named fitness file with `uvx --from chewcw-ai-path@latest ai-path get fitness-functions --name <fitness-file>`.
Set violated on each active definition named by a fail line.
Append one dated note that names the triggering run file.
Write each changed fitness file with `uvx --from chewcw-ai-path@latest ai-path put fitness-functions --name <fitness-file> --force`.
An error line moves no lifecycle state.
Leave definitions in other states unchanged.
Report the violated definitions as evidence for a decision.
Revert no architecture on a violation and retire no definition in this step.
Change no rule, pass or fail condition, or execution method in this step.
Leave the run file and every other definition line unchanged.

## Review step

Run `uvx --from chewcw-ai-path@latest ai-path list fitness-functions` to name the stored definition files.
Pick the files whose names end in -fitness.md.
Read each stored definition file with `uvx --from chewcw-ai-path@latest ai-path get fitness-functions --name <file>`.
List every definition in revised or retired state with its source trace and decision link.
Run `uvx --from chewcw-ai-path@latest ai-path list decisions` when a source trace names a decision id.
Read the decision file whose name starts with that id with `uvx --from chewcw-ai-path@latest ai-path get decisions --name <file>`.
Name every active definition whose source decision is superseded.
Change no definition and write no file in this step.

## Guardrails step

Do not execute a check in the formalize step.
Run a named method only in the execute step.
Do not change a lifecycle state in the execute step.
Move a lifecycle state only in the lifecycle step or the assessment step.
Do not add a central runner, registry, or execution platform.
Do not replace an ordinary test with a definition.
Do not sweep stored candidate files from other runs.
Send a fresh architectural decision through the documentation-and-adrs skill.
If that skill is not installed, keep the source trace in each definition and continue.
Require an Accepted ADR for a revision or a retirement.
Accept no ADR in the architecture-fitness skill.

## Close step

State the definition count, the fitness file path, and the skipped item count.
State the recommended optional fields and the user's choice or the taken default in the closing report.
With an execution run, state pass, fail, and error counts, the skipped count, and the run file path.
With a lifecycle move, state the definition, the old state, the new state, and the note.
With an assessment run, state the violated definition count and the run file path.
With a review, state the revised and retired definition count and each decision link.
