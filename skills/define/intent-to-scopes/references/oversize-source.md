# Oversize work package source

Read this file when Step 1 names the oversize work package shape.
It governs intake, the fit verdict, and Phase C parent adoption for that shape.

## Entry test

All three facts hold:

- The source is one story ticket at `agent:spec`.
- The ticket carries an Outcome section and a Boundary section.
- The ticket failed the fit test for one spec.

A source that misses a fact is not this shape.
Route it by the current intake rules.

## Intake and fit verdict

Name the shape in the SOURCE line.
Use the exact shape name `oversize work package`.
Skip the Phase A interview.
Give the FIT VERDICT line with the three counts at intake.
Count outcomes, size, and bounded pieces from the ticket and the pack rows it cites.
The counts come from the ticket content.
No new fact comes from an interview in this run.

## Parent adoption test

Find the parent of the source ticket.
Adoption holds only when all three conditions hold:

- The parent carries `kind:epic` and no queue label.
- The parent thread carries a `pack-epic:` marker comment.
- The source ticket carries a `pack:` marker comment.

The vendored `../scripts/markers.py` copy evaluates the three conditions.
The two marker comments form the pack marker trail.
A parent with no trail is not adoptable.
Current Phase C behaviour then applies unchanged.

## Publish under the adopted parent

Create no new epic.
Link each slice ticket to the adopted parent with the parent flag on `work-queue link`.
Write slice tickets at `agent:spec` with Outcome and Boundary.
Keep slice kind and priority rules from Phase C.

Link each issue blocked by the original story to each replacing slice.
Each such issue gains one blocked-by link per slice.
Link the phase proof task to each replacing slice the same way.
Find the proof task as the open ticket blocked by the original story with a `pack-proof:` marker comment in its thread.

The epic body keeps no slice list after links land.
Its Slices section holds one line.
That line reads `Tracked as sub-issues of this epic`.

## Close the original story

Close the original story only after each replacement link lands.
Use `work-queue close` with reason `dup`.
The close note names each replacing slice by number.
The note starts with the word `Superseded`.
No slice ticket closes in this run.

## Report

The publish report names the adopted parent number.
It names no new epic.
Each slice line ends with a blocked-by clause.
The report states that the original story closed as superseded.
