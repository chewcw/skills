---
name: pack-to-issues
description: "Turn one sealed master plan pack into tracked queue work. Use when a receiver holds a sealed pack and says turn this pack into tickets. Use it also for these requests: publish this master plan, or make epics and stories from this pack. It creates one epic container, one story ticket per work package in the selected phase, and one proof task per phase. Default publishes one complete phase. It writes nothing without a plain yes on a dry run table. Not for writing specs. Spec writing stays with grill-to-spec and spec-from-issue."
compatibility: Requires work-queue and ai-path via uvx. Run with uvx --from chewcw-work-queue@latest work-queue && uvx --from chewcw-ai-path@latest ai-path
---

# Pack to issues

Message blocks use `skill-msg render` for report blocks only if a type exists. This skill defines no new render type in version one.

## Defaults

Every question names one default, marked `[default]` on one option.
Silence takes it. So does a run with no human present.
Say which default you took, and why, in one line.
A gate that decides whether work proceeds defaults to no.
A default never publishes, deletes, tags, merges, or rewrites shared history.

**Announce at start:** "I'm using the pack-to-issues skill. Seal check first, then dry run, then publish one phase."

## Read first

Run `uvx --from chewcw-ai-path@latest ai-path plan-pack`. It prints the pack directory.

| File | For |
|---|---|
| `references/templates.md` | Epic, story, and proof ticket bodies and marker comments |
| `references/mapping-rules.md` | Kind, priority, park reason, and blocked-by mapping |

- Run `python3 scripts/markers.py <file>` to parse pack markers before any tracker search.
Read file `00` for status and version. Read file `05` for phases and work packages. Read file `06` for open questions.

## Entry gate

- Read `CURRENT` at the initiative root. Read the value after `current:` as the live version folder.
- Run the seal check from the initiative root. Use `sha256sum -c <version>.sha256 --quiet`.
- A failed seal stops the run.
- Pack file `00` status must read `handed-off`. Any other status stops the run.
- Search the tracker for an open `pack-epic:` marker for the slug. A match on an older version stops the run with a report.
- With no tracker, print the dry run report only and stop. Set epic to 0 in the report.

## Dry run

Build one table before any tracker write. Give the table these columns: phase, work package, title, proposed kind, proposed priority, dependencies, fit, traces, and action. Action values are create, adopt, move, and park. Tracker writes need a plain yes on that table. Silence writes nothing. A run with no human present prints the table and stops.
The table carries a fit column. One fit verdict applies per work package.
Read the fit rules in `references/mapping-rules.md`.
A fit fail sets the action to park.

## Publish

Publish only after a plain yes on the dry run table.
Create every ticket first. Link tickets only after every issue number exists.

1. Find the epic by marker search. Create it with `work-queue create` and the epic template from `references/templates.md` if no match exists. The epic carries the `kind:epic` label and no queue label.
2. Post the epic marker comment from the templates file. The marker starts with `pack-epic:`.
3. Create each missing story with the story template. Its marker starts with `pack:`. Start each story title with its work package id. Set its kind with `work-queue kind`. Set its priority with `work-queue priority`.
4. Create the proof task with the proof template. Its marker starts with `pack-proof:`.
5. Create one parked ticket per blocking open question. Park reasons come from `references/mapping-rules.md`.
6. Link each story as a child of the epic with the parent flag on `uvx --from chewcw-work-queue@latest work-queue link`. Use `--issue <story> --parent <epic>`.
7. Link each story as blocked by each dependency story and by each blocking question ticket. Use `--issue <story> --blocked-by <other>`.
8. Link the proof task as blocked by every story in the phase.
9. Park each story with a fit fail at `human:triage`. Use the fit park reason from `references/mapping-rules.md`. Move each remaining story to `agent:spec` with `work-queue move` when every dependency has a ticket. Park each other remaining story at `human:triage` with the waiting reason.
10. Rewrite the epic body with `work-queue edit-body`. The new body lists published tickets and pending work packages. The open questions section lists each oversize story with its park reason.

## Modes

- Default mode publishes one complete phase.
- Full pack mode publishes all phases in pack order.
- Single work package mode publishes one story. It parks that story when a dependency ticket is missing.

## Rerun

- Search by marker before each create call. Adopt an open match.
- Stop on several open matches for one marker.
- Report a closed match with no recreation.

## Hard rules

- Seal first. A failed seal stops the run.
- Approval gate. Tracker writes need a plain yes on the dry run table.
- No hand labels. This skill writes no label by hand.
- Marker comments carry a visible line. A marker never posts alone.
- The pack stays read-only. This skill writes nothing into the pack.
- One ticket per work package. Each work package gets one story ticket.
- Traces copy full rows. Copy each trace row in full into its story.
- No spec writing in this skill. Spec writing stays with the next skill.

## Report

The report lists these items:

- Epic URL. With no tracker, the report sets epic to 0.
- Created and adopted story numbers per work package.
- Proof numbers per phase.
- Parked numbers.
- Fit failures with park reasons.
- Moved count.
- Pending phases.
- Tool versions from `work-queue --version` and `ai-path --version`.

## Next skill

- Story tickets go to `spec-from-issue` or `grill-to-spec`.
- If `spec-from-issue` is not installed, use `grill-to-spec` instead.
- If `grill-to-spec` is not installed, stop and report the missing skill.
- A stale pack version stops the run with a report.
- No other skill runs in this run.
