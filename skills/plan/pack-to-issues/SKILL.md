---
name: pack-to-issues
description: "Turn one sealed master plan pack into tracked queue work. Use when a receiver holds a sealed pack and says turn this pack into tickets. Use it also for these requests: publish this master plan, or make epics and stories from this pack. It creates one epic container, one story ticket per work package in the selected phase, and one proof task per phase. Default publishes one complete phase. It writes nothing without a plain yes on a dry run table. Not for writing specs. Spec writing stays with grill-to-spec and spec-from-issue."
compatibility: Requires work-queue and ai-path via uvx. Run with uvx --from chewcw-work-queue@latest work-queue && uvx --from chewcw-ai-path@latest ai-path
---

# Pack to issues

Message blocks use `skill-msg render` for report blocks only if a type exists.
This skill defines no new render type in version one.

## Defaults

Every question names one default, marked `[default]` on one option.
Silence takes it.
So does a run with no human present.
Say which default you took, and why, in one line.
A gate that decides whether work proceeds defaults to no.
A default never publishes, deletes, tags, merges, or rewrites shared history.

**Announce at start:** "I'm using the pack-to-issues skill. Handoff check first, then dry run, then publish one phase."

## Read first

Run `uvx --from chewcw-ai-path@latest ai-path plan-pack`.
It prints the pack directory.

| File | For |
|---|---|
| `references/templates.md` | epic, story, and proof ticket bodies and marker comments |
| `references/mapping-rules.md` | kind, priority, park reason, and blocked-by mapping |

Run `python3 scripts/markers.py <file>` to parse pack markers before any tracker search.

## Entry gate

Use the `master-plan` skill.
Run its `validate_pack.py <initiative-root> --handoff` mode.
Use `--tracker <state.json>` when a tracker state file exists.
Use `--rules-version <v>` only when the receiver names current rules.
If the master-plan skill is not installed, stop. Do not publish from an unverified pack.

The handoff mode resolves `CURRENT` and verifies the root seal.
It requires status `handed-off`.
It prints a `fit_report:` JSON line and a `handoff_report:` JSON line.
It stops the run on any finding.
Read the fit verdict from `fit_report:`.
Read create, adopt, and report-closed actions from `handoff_report:`.
Resume selection uses the same skill mention. Run its `validate_pack.py --resume <project-root>` mode for the next action.
If the master-plan skill is not installed, stop. Do not publish from an unverified pack.
Several initiatives stop the run.
Ask for an explicit selector in that case.

## Dry run

Build one table before any tracker write.
Give the table these columns: phase, work package, title, proposed kind, proposed priority, dependencies, fit, traces, and action.
Action values are create, adopt, move, and park.
Tracker writes need a plain yes on that table.
Silence writes nothing.
A run with no human present prints the table and stops.
Read the kind and priority mapping in `references/mapping-rules.md`.

## Publish

Publish only after a plain yes on the dry run table.
Create every ticket first.
Link tickets only after every issue number exists.

1. Create the epic with `work-queue create` and the epic template from `references/templates.md` when the handoff report says create.
2. Post the epic marker comment from the templates file.
3. Create each missing story with the story template. Set its kind with `work-queue kind`. Set its priority with `work-queue priority`.
4. Create the proof task with the proof template.
5. Create one parked ticket per blocking open question. Park reasons come from `references/mapping-rules.md`.
6. Link each story as a child of the epic with the parent flag on `uvx --from chewcw-work-queue@latest work-queue link`. Use `--issue <story> --parent <epic>`.
7. Link each story as blocked by each dependency story and by each blocking question ticket. Use `--issue <story> --blocked-by <other>`.
8. Link the proof task as blocked by every story in the phase.
9. Park each story with a fit fail at `human:triage`. Use the exact park reason from the handoff report. Move each remaining story to `agent:spec` with `work-queue move` when every dependency has a ticket. Park each other remaining story at `human:triage` with the waiting reason.
10. Rewrite the epic body with `work-queue edit-body`. The new body lists published tickets and pending work packages.

When the handoff report prints `TRACKER_OLD_VERSION_OPEN`, stop.
Report the old-version open issue.
When it prints `TRACKER_AMBIGUOUS_OPEN`, stop.
Report the competing open issues.
Neither code publishes anything.

## Modes

- Default mode publishes one complete phase.
- Full pack mode publishes all phases in pack order.
- Single work package mode publishes one story. It parks that story when a dependency ticket is missing.

## Markers and adoption

Markers carry provenance as `slug@version#WP`.
An epic marker carries `pack-epic:` and the `slug@version` provenance.
A story marker carries `pack:` and that provenance plus its `WP-` target.
A proof marker carries `pack-proof:` with its `P#` target.
Optional tokens `roadmap:<slug>` and `release:REL-<n>` follow when known.

Adoption takes three conditions together.
The parent is an epic with no queue label.
The parent carries a `pack-epic:` marker.
The source carries a `pack:` marker.
`scripts/markers.py` evaluates all three conditions.
A closed match is reported, never recreated.

## Fit park

A fit fail parks the story at `human:triage`.
The park reason is `too big for one spec: <WP-id> needs slicing`.
That reason is the exact `WP_OVERSIZE` text the handoff report prints.
Fit park beats the dependency park.
The epic body lists each oversize story under open questions.

## Hard rules

- Handoff first. A failed handoff stops the run.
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
