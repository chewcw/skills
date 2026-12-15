# The spec format

<!-- Vendored from `grill-to-spec/references/spec-format.md`. Keep every copy in sync when the template changes: this one and the `spec-to-issue` copy. This copy keeps `spec-from-issue` installable on its own. -->

Same template as `grill-to-spec` (interview). This skill (AFK) reads this local copy. If the template changes, update both files.

## File

Run `uvx --from chewcw-ai-path@latest ai-path specs`, or the bare `ai-path specs` when it is on PATH, and write `YYYY-MM-DD-HHMMSS-<topic>-design.md` inside it. Where neither `ai-path` nor `uvx` is available, use `.ai/specs/` and say once that you fell back to it. Do not add `.ai/` to `.gitignore`. The user decides whether to commit.

## Frontmatter

```yaml
---
topic: <topic>
status: draft            # draft, ready, needs-triage, local-only, or superseded
gate: passed             # or: failed — <the line that missed>: <what is missing>
superseded-by: <specs-dir>/YYYY-MM-DD-HHMMSS-<topic>-design.md   # only with superseded. The spec that replaced this
repo: <owner/name>
issue: 0                 # scope ticket pointer: issue number after publishing; 0 = not published; none = no ticket wanted
spec_in: comment         # or body, when the spec is the issue body
intent: <slug>@<rev>     # fill from the intent file loaded or linked at spec start; omit only when no intent file exists
revision: 1              # 1 at the gate; bump on a direction change, not on a rewording
base: 3f2a1cd            # git rev-parse HEAD when the gate passed
touches:                 # the existing code this spec assumes, as git pathspecs
  - src/auth/session.ts
---
```

`verify` in the work queue reads `issue:` and `status:`. A wrong value there makes the issue look unspecced, so write both even when the spec was not published.

`issue: none` is the one value that means "this design will never have a ticket". It is written by hand, on a design file from the no-queue path, when the user does not want a ticket. `verify` skips it. So a deliberate standalone design stops being reported as a spec with no ticket. `publish-spec` writes `issue:` and `spec_in:` itself. Do not edit them by hand after a publish.

`status` and `gate` are the file's own verdict, and they are what tells a failed draft from a finished spec:

- **`status: draft`** while the spec is being written. A run that stops before the gate leaves a draft, which is visibly unfinished even with no label to read.
- **`status: ready`** and **`gate: passed`** together, written in the same edit, only after every line in `gate.md` passes.
- **`status: needs-triage`** and **`gate: failed — <line>: <what is missing>`** after a line misses. The failing line stays in the file, so the next run answers that line instead of guessing which one stopped the last one.
- **`status: superseded`** when the design ran and stopped, or the need is gone. A revert whose cause is the design lands here. Add `superseded-by:` when a replacement spec exists. This status is never `ready`, so the queue sends the issue back to `agent:spec`.

Never leave `gate: failed` under `status: ready`. `work-queue move --to agent:plan` refuses that pair, and so does `reconcile`.

## Base and revision

`base` is the commit the spec was last checked against. The gate writes it once from `git rev-parse HEAD`. A planner compares it against the current HEAD before it writes anything. A spec with no `base` predates the check: say so once and treat it as unverified.

`touches` lists the existing code the spec assumes, as git pathspecs. A directory, a bare filename, and a wildcard all work. `touches: []` means the spec assumes no existing code, and the path check is skipped.

`revision` starts at 1 and moves only when a change contradicts a decision the spec made. A rename, a moved file, or a changed signature is mechanical. Amend the line that named it, set `base` to the new HEAD, and add a `## Revisions` row. Do not change `revision`. A clarification is not a revision.
A revert caused by a weak build is not a revision either. The spec still says what it said, so the plan is what changes.

The plan index records the pair it was planned from, so a later spec bump is a comparison and not a memory test: `spec: <path>@<rev>` and `base: <sha>`.

## Body

```markdown
## Problem Statement

The problem, from the user's perspective.

## Solution

The solution, from the user's perspective.

## User Stories

A long numbered list. `As an <actor>, I want a <feature>, so that <benefit>.`
Cover every aspect, not the three obvious ones.

## Implementation Decisions

Modules built or modified. Interfaces changed. Architectural decisions.
Schema changes. API contracts. Specific interactions.
Cite each architectural decision by its ADR id when one governs it. Add one line on what the decision means for this feature. Do not copy the ADR rationale into the spec.
For each dev tool this spec changes, record the bump kind: `patch`, `minor`, or `major`.
Write one line per tool. Patch covers a fix, a message, or a doc change. Minor covers a new
command, a flag, or behaviour that callers depend on. Major covers a break, such as a removed
or renamed public name or a changed default.
No file paths, no code snippets — they go stale.
Exception: a prototype snippet that pins a decision better than prose can
(state machine, reducer, schema, type shape). Inline it, trim to the decision.

## Seams

Where the feature is tested, at the highest existing seam that works.
New seams get one line of justification. Fewer is better.

## Testing Decisions

What makes a good test here (external behaviour only, not implementation detail).
Which modules get tests. The existing test that serves as prior art.
Commands to run them.

## Out of Scope

What this deliberately does not do.

## Further Notes

Anything else the implementer needs. Open risks, order hints, links.
When the spec was published: the issue number, and the command that moves the
issue once the plan exists.

## Revisions

Newest first. One row per change to `base`, and one per `revision` bump.

| Rev | Date | Base | What changed |
|-----|------|------|--------------|
| 1 | YYYY-MM-DD | <sha> | first gate |
```

## Writing rules

- **Ground it in the repo.** Read the code the spec touches. Resolve real paths, build and test commands, and existing patterns. The template omits file paths on purpose, but *Seams* and *Testing Decisions* still need real names.
- **No placeholders.** No TBD, no "to be decided later", in any section.
- **No conversation-only names.** Nothing that only parses for someone who sat in the interview. The forbidden shapes are "Option C" and a repo word reused for your own sequencing.
- **Self-review before the gate.** Placeholders. Sections that contradict each other. Scope too wide for one plan. Any requirement a stranger could read two ways.
- **Record the kind, not a number.** Never state the next version or the next tag for a
  tool. Record the bump kind instead, one line per tool. The release step resolves the
  number from the latest tag at release time. A current version is a fact about today, so
  it stays allowed as provenance.

## Publishing

Publish only a spec that carries `gate: passed`. The `<!-- spec: -->` marker is what makes the issue look specced. A draft that wears one is a failed draft. A later reader will mistake it for a ready spec.

`work-queue publish-spec`. Resolve the target first: an issue the user named beats a search, and a search beats creating one. An existing issue gets the spec as a marked comment and its body is never touched. Contract: `issue-publishing.md`.

```bash
work-queue search --query "group enable logging"
work-queue publish-spec --spec <specs-dir>/2026-01-01-120000-x-design.md --topic x --issue 12
work-queue publish-spec --spec <specs-dir>/2026-01-01-120000-x-design.md --topic x --new --kind kind:feature --label agent:plan --priority priority:high --dry-run
```

Publishing sets no labels on an existing issue. `publish-spec` records the number and the shape in the file's `issue:` and `spec_in:` fields, so there is nothing to write back by hand. The rung moves with `work-queue move --issue N --to agent:plan --spec <file>`, which also checks this spec against the gate's file rules.
