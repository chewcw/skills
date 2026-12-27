---
name: arena
description: "Arena this: run the same task several ways and graft the best parts. Trigger on arena this and run the same task several ways."
compatibility: Requires ai-path and artefact and skill-msg via uvx. Run with uvx --from chewcw-ai-path@latest ai-path && uvx --from chewcw-artefact@latest artefact && uvx --from chewcw-skill-msg@latest skill-msg
---

# Arena

Message blocks use `skill-msg render <type>` (`render <type> --help` gives values). Run it with `uvx --from chewcw-skill-msg@latest skill-msg render <type>`. If that run fails, stop and report.

## Defaults

Every question here names one default, marked [default] on one option.
Silence takes it. So does a run with no human present.
Say which default you took, and why, in one line.
A gate that decides whether work proceeds defaults to no.
A default never publishes, deletes, tags, merges, or rewrites shared history.

## Announce line

This skill runs the same task several ways and grafts the best parts into one base.

## Frame step

The artifact is one synthesized output built from several candidate builds.
Write a rubric of 3 to 6 concrete criteria before fan-out. Candidates see the task only.
Do not show candidates the rubric or the other candidates before they build.

## Workspace step

Give each candidate its own worktree through git-worktrees. If git-worktrees is not installed, use a separate temp folder per candidate. Never share one checkout across parallel candidates.

## Fan-out step

Start with 2 candidates. Use 3 only for large or contested work.
Require each candidate to name the alternatives it considered and rejected.
With no subagents, run candidates in sequence in separate folders.

## Freeze step

Label candidates A, B, and C. Worktree candidates record git rev-parse HEAD plus a git diff hash from sha256sum. Temp folder candidates record file hashes from sha256sum over the candidate files.

## Judge step

A fresh judge scores by label, criterion by criterion. Prefer another vendor when the host offers one. With one vendor only, state that the vendor check did not run. With no fresh judge, score by label in a separate pass after freezing and state that no fresh judge ran.
Judging takes no human ask.
State the graft pick and its rubric scores in one line.

## Pick step

Read every candidate in full. Pick the base a future maintainer can extend with the fewest broken invariants.

## Graft step

Fold one or two parts per loser into the base by hand.
On convergence, record one graft list line stating no graft ran because the candidates converged.
On divergence, each graft line names its source candidate. Never average divergent candidates.

## Dropout rule

Continue with N minus 1 when a candidate produces nothing. Note the dropout in the evidence folder.

## Proof step

Execute the synthesized artifact through `uvx --from chewcw-artefact@latest artefact proof run`.
Run: uvx --from chewcw-artefact@latest artefact proof run -- <test command>
Record a failed or skipped proof run in the evidence folder with its output. Never claim proof passed without the command exit.

## Output step

Leave the artifact at its real path. State the command `uvx --from chewcw-ai-path@latest ai-path evidence --name <slug>`. Write the evidence folder at the path it prints.
Hold the rubric, labels with hashes, judge scores, graft list, dropouts, proof output, stream notes, and report notes there.

## Close step

Print the closing block with `uvx --from chewcw-skill-msg@latest skill-msg render arena-close`, passing `artifact` and `evidence`.
Paste the command output block in the final message verbatim. Paraphrase is a failure of this step.

## Non-goals

No review of finished diffs. No UI mockup flow. No sealed plan execution.
