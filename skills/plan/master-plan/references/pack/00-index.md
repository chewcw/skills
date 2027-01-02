# 00-index.md

Render the pack index skeleton with `uvx --from chewcw-artefact@latest artefact format --kind pack-index --target file`. Fill it from `pack-format.md`. The other six pages keep their shapes in this folder and in the pack validator.

## Frontmatter and title

Set pack, title, status, version, date, requester, and tech_lead in frontmatter.
Set roadmap, release, and roadmap_revision from the handoff manifest.
Set rules_version to the current value in `pack-format.md`.
Set source_artifacts as nested entries with `path` and `sha256`.
Set id_map as nested entries with `source` and `target`.
Source `new` in id_map declares a new requirement.
Set questions_asked to twelve or fewer.
Write the summary in three sentences.
State what this pack is and what it is not.

## Read this if you are

This is a reading map and a work map.
The last two columns say what each reader decides and must leave alone.
Every `R#`, `A#`, `D#`, `O#`, `P#`, and `WP-` named here must resolve in some document.
The validator reports `INDEX_DANGLING` when one does not resolve.
The implementer row is where sizing lives.
The implementer does the work, so the pack never states a size.
A reader who needs sizing must produce it.

## Decisions

List what a reader owns before they hand anything on.
Anything not listed here is decided.
A default means the pack moves without them.
Mixed sources are fine: `A#`, `D#`, `O#`, a pinned row, or a plain acceptance.

## Load-bearing assumptions

Name two or three `A#` items whose failure changes the most work.
Do not list every assumption.
Pick the ones a reader of this page alone would need.
Each item names what breaks, so the reader can decide early.

## Vocabulary

List ten terms at most, one line each.
Include only words whose meaning is narrower inside this initiative than outside it.
A word that means what it says needs no row.
This page is the only document every role reads.
It is the only place to find a shared definition without opening another file.

## Where things live

List the landmarks a builder's first session needs.
Include the repository, tracker, dashboards or logs, and staging URL.
The seven documents describe the system.
This section says where to find it.
Write `[N/A — none yet]` when the delivery has no home yet.

## Changed since the last seal

Name the ids this version moved in one line.
A returning reader starts there instead of reading all seven documents again.
The full list stays in `CHANGELOG.md` at the initiative root.
The first version writes `[none - first seal]`.
This section is a pointer, not a copy.
It never restates a change the changelog explains.

## Hand this to an agent

Give a paste-able block, ten lines at most.
Say what to read, what to build, what proves it, and what not to touch.
Say when to stop and ask.
A delegating human needs this block.
Without it they write their own and lose the boundary.

## Phases

List each phase with its outcome and work packages.

## Trace summary

Report counts for requirements, work packages, assumptions, open questions, and delegated decisions.

## Excluded boundary

Name what this pack excludes in plain lines.
Copy the binding out-of-scope lines from `01` here.
A read-back reader answers the exclusion question from `00` alone.
An empty line here fails the read-back test.

## First work package

Name the first `WP-` by id.
State its acceptance proof in one line.
Copy that proof from `05` without changing its meaning.
A reader proves the first step done from `00` alone.

## Start here

Give one sentence that tells the builder what to do first.

## What you owe back

State what the builder owes before and during the build.
Name their own sizing, their spec, and the proof-of-handoff exercises in 06.
Ask for written confirmation of any disputed item in 06 § Handoff acceptance.
A builder who owes nothing answers nothing.
