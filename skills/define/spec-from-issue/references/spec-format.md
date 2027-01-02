<!-- Original in `grill-to-spec`. Vendored copies in `spec-from-issue` and `spec-to-issue`. Keep all copies in sync. -->

# The spec format

`grill-to-spec` is the original of this file. `spec-from-issue` and `spec-to-issue` carry vendored copies. Keep all copies in sync. Readers are `grill-to-spec` (interview), `spec-from-issue` (from an issue), and `spec-to-issue` (to an issue).

## File

Run `uvx --from chewcw-ai-path@latest ai-path specs` and write `YYYY-MM-DD-HHMMSS-<topic>-design.md` inside it. Do not add the directories `ai-path` prints to `.gitignore`. The user decides whether to commit them.

## Frontmatter

Run `uvx --from chewcw-artefact@latest artefact format --kind spec --target file` for the canonical skeleton. The tool owns field names, order, and seed values.
Run `uvx --from chewcw-artefact@latest artefact format --kind spec --check <file>` before the gate. Run `--write` to reorder fields, headings, and revision rows.
Optional fields, when present: `intent`, `spec_in`, `superseded-by`, `approved`, `pack`, `work_package`.

`pack` and `work_package` name pack provenance when the work comes from a pack.
`pack` takes the binding in `slug@version#WP` form.
`work_package` takes the `WP-` id of its work package.
Downstream specs and plans carry both fields when the work comes from a pack.
A finding that shows the pack or roadmap is wrong names `pack@version`, the `REL-` release, and the affected ids.

`verify` in the work queue reads `issue:` and `status:`. A wrong value there makes the issue look unspecced, so write both even when the spec was not published.

`issue: none` is the one value that means "this design will never have a ticket". It is written by hand, on a design file from the no-queue path, when the user does not want a ticket. `verify` skips it. So a deliberate standalone design stops being reported as a spec with no ticket. `publish-spec` writes `issue:` and `spec_in:` itself. Do not edit them by hand after a publish.

`status` and `gate` are the file's own verdict, and they are what tells a failed draft from a finished spec:

Run `uvx --from chewcw-artefact@latest artefact spec check <file>` to validate the fields and the required sections. It prints one `path:line: CODE message` line per finding and exits 0 when clean, 1 on findings, and 2 when the file is missing. It never edits the file.

## Base and revision

`base` is the commit the spec was last compared against. The gate writes it once from `git rev-parse HEAD`. A planner compares it against the current HEAD before it writes anything. A spec with no `base` predates this step: say so once and treat it as unverified.

`touches` lists the existing code the spec assumes, as git pathspecs. A directory, a bare filename, and a wildcard all work. `touches: []` means the spec assumes no existing code, and the path scan is skipped.

`revision` starts at 1 and moves only when a change contradicts a decision the spec made. A rename, a moved file, or a changed signature is mechanical. Amend the line that named it, set `base` to the new HEAD, and add no `## Revisions` row. Do not change `revision`. A clarification is not a revision.
A revert caused by a weak build is not a revision either. The spec still says what it said, so the plan is what changes.

The plan index records the pair it was planned from, so a later spec bump is a comparison and not a memory test: `spec: <path>@<rev>` and `base: <sha>`.

## Body

The render command prints the section skeleton in order. Fill each section from the writing rules below.
Fallback section list, in order: Intent, Problem Statement, Solution, User Stories, Success Criteria, Implementation Decisions, Seams, Testing Decisions, Out of Scope, Further Notes, Revisions.
The Revisions table columns are Rev, Date, Base, What changed. Rows stay newest first.

## Writing rules

- **Ground it in the repo.** Read the code the spec touches. Resolve real paths, build and test commands, and existing patterns. The template omits file paths on purpose, but *Seams* and *Testing Decisions* still need real names.
- **No placeholders.** No TBD, no "to be decided later", in any section.
- **No conversation-only names.** Nothing that only parses for someone who sat in the interview. The forbidden shapes are "Option C" and a repo word reused for your own sequencing.
- **Self-review before the gate.** Placeholders. Sections that contradict each other. Scope too wide for one plan. Any requirement a stranger could read two ways.
- **Record the kind, not a number.** Never state the next version or the next tag for a
  tool. Record the bump kind instead, one line per tool. The release step resolves the
  number from the latest tag at release time. A current version is a fact about today, so
  it stays allowed as provenance.

### Per-section guidance

- **Problem Statement.** The problem, from the user's perspective.
- **Solution.** The solution, from the user's perspective.
- **User Stories.** One ID bullet per story. The shape is `- US-<n>: As an <actor>, I want a <feature>, so that <benefit>.` Cover every aspect, not the three obvious ones.
- **Success Criteria.** One bullet per functional claim. The shape is `SC-<n>: <claim in one line>. Proof: \`<exact command>\``. Hold one exact command in backticks.
- **Success Criteria IDs.** An ID names one claim for the life of the spec. It never moves to a different claim. It is never reused after removal.
- **Item IDs.** An ID names one item for the life of the spec. It never moves to a different item. It is never reused after removal. Only item sections carry IDs. Problem Statement, Solution, and Further Notes stay prose.
- **Success Criteria manual form.** A non-code claim writes `Proof: manual — <what was checked>. Recorded: <where>.` Manual criteria appear under Not covered. They never count as machine-proven.
- **Success Criteria scope.** The list is a floor, not a ceiling. A planner may add criteria found in the touched code.
- **Implementation Decisions.** One ID bullet per decision. The shape is `- DEC-<n>: <decision in one line>`. Modules built or modified. Interfaces changed. Architectural decisions. Schema changes. API contracts. Specific interactions. Cite each architectural decision by its ADR id when one governs it. Add one line on what the decision means for this feature. Do not copy the ADR rationale into the spec. For each dev tool this spec changes, record the bump kind: patch, minor, or major. Write one line per tool. Patch covers a fix, a message, or a doc change. Minor covers a new command, a flag, or behaviour that callers depend on. Major covers a break, such as a removed or renamed public name or a changed default. No file paths, no code snippets. Exception: a prototype snippet that pins a decision better than prose can. Inline it and trim to the decision.
- **Seams.** One ID bullet per seam. The shape is `- SM-<n>: <seam in one line>`. Where the feature is tested, at the highest existing seam that works. New seams get one line of justification. Fewer is better.
- **Testing Decisions.** One ID bullet per testing decision. The shape is `- TD-<n>: <testing decision in one line>`. What makes a good test here is external behaviour only, not implementation detail. Name the existing test that serves as prior art. Name the commands to run them.
- **Out of Scope.** What this deliberately does not do. The section must hold content. A blank section fails spec validation. An empty bullet alone fails too.
  - Every bullet carries an OOS ID first. The shape is `- OOS-<n>: <text>`.
  - With nothing excluded, write one line. The sample wording is: `- OOS-1: Nothing is excluded.`
  - A tagged bullet puts the tag after the ID. `never: <concept> — <reason>` marks a settled rejection. `later: <concept> — <reason>` marks wanted work deferred past this spec.
  - A tagged bullet needs the em dash. Both sides of the dash need text. A tagged bullet with no reason fails spec validation.
  - An untagged bullet is legal. It marks a boundary for this spec only.
- **Further Notes.** Anything else the implementer needs. Open risks, order hints, links. When the spec was published: the issue number, and the command that moves the issue once the plan exists.
- **Revisions.** Newest first. One row per revision bump.

## Publishing

Publish only a spec that carries `gate: passed`. The `<!-- spec: -->` marker is what makes the issue look specced. A draft that wears one is a failed draft. A later reader will mistake it for a ready spec.

`uvx --from chewcw-work-queue@latest work-queue publish-spec`. Resolve the target first: an issue the user named beats a search, and a search beats creating one. An existing issue gets the spec as a marked comment and its body is never touched.

```bash
uvx --from chewcw-work-queue@latest work-queue search --query "group enable logging"
uvx --from chewcw-work-queue@latest work-queue publish-spec --spec <specs-dir>/2026-01-01-120000-x-design.md --topic x --issue 12
uvx --from chewcw-work-queue@latest work-queue publish-spec --spec <specs-dir>/2026-01-01-120000-x-design.md --topic x --new --kind kind:feature --priority priority:high --dry-run
```

`publish-spec` records the number and the shape in the file's `issue:` and `spec_in:` fields, so there is nothing to write back by hand. It completes the route to human:approve, posts the triage marker, and appends the close-out line. `publish-spec` refuses a spec with no `## Success Criteria` heading. It never runs a proof command.
