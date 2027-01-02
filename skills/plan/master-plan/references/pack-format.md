# Pack format

Seven documents, one generated file (`pack.json`), one seal per approved version. Column **names** are the contract: the validator finds every table by its headers, so renaming one fails the gate. Adding a column passes, unless it is a sizing column. The column names live in the page files
under `references/pack/`. Keep them exactly.

**No sizing anywhere in the pack, and capacity is not sizing.** No estimate column, no dev-day
total, no duration, no schedule, no budget, no headcount. The builder sizes the work. The pack
gives the builder the scope, the acceptance checks, and the design sections to size it from. The
validator reports `ESTIMATE_IN_PACK` on a sizing column, a sizing heading, or an effort written
in days, weeks, or points, so this is checked rather than trusted.

Capacity is a design input and stays: `2.1M rows`, `50 rps`, `400 ms p95`, a 90-day window, a
retention period. Those are what the builder sizes from, so deleting them to stay clear of
`ESTIMATE_IN_PACK` costs the builder the one number needed.

**Every list the pack cites from elsewhere carries ids.** `R#`, `WP-`, `P#`, `A#`, `O#`, `D#`,
and `PROOF-` as before, and in `04` the flow headings (`F#`), state rows (`ST#`), screen rows
(`SC#`), and edge-case bullets (`E#`). Allocation rules and the shapes live in
`references/ids.md`. A token claimed twice anywhere in the seven documents is a finding, so a
citation always resolves to exactly one item.

**The text is the record. A picture is a view of it.** A graph-shaped section carries a `mermaid`
block for the human who reads shape rather than rows. Every node, participant, and state drawn
in that block is named in the prose beside it, so a reader who cannot see the picture loses
nothing, and the agent that reads only the text has the same facts. `DIAGRAM_MISSING` asks for
the block and `DIAGRAM_DRIFT` reports a block that has drifted from the text in either
direction.

Naming: `NN-<topic>.md`, numbered from `00`. One idea per document. A reader should be able to read only `00-index.md` plus the one document their role needs.

A document may be `[N/A — reason]` when the initiative genuinely has no such content. That holds for `00`, `01`, `03`, and `04`, and the validator only reports a document that is *absent*. `02`, `05`, and `06` never can. They are the handoff, and a pack without them hands over nothing.

A section whose content is a graph carries a picture in the same document, as a fenced `mermaid` block. The picture is not a separate file. It is text inside the authoritative document, so the seal covers it and the changelog diff shows it. No regeneration step can leave it behind. The table is the record. The picture is how a reader gets the shape without rebuilding it. Where both exist, the validator compares them.

Every section whose parts have arrows between them carries the pair, at a low bar. The bar is:

- two or more components in `03 § Context`
- a scenario that crosses a component boundary in `03 § Runtime`
- two or more environments in `03 § Deployment`
- more than one named party in `03 § Auth`
- two or more steps in `04 § Flows`
- two or more states in `04 § States`
- two or more packages that depend on something in `05 § Sequence`

In every one of these, the bullets come first and the block second. The text reader and the picture reader then finish with the same facts. The exception is stated, not silent. A section with a single part, or nothing to draw, writes one line saying so. The validator accepts that line in place of the block.

## Provenance in 00 frontmatter

The `00` frontmatter is the pack contract header.
It carries these fields:

- `roadmap` names the roadmap slug.
- `release` names the `REL-<n>` block.
- `roadmap_revision` names the approved roadmap revision.
- `rules_version` names the rules this version was sealed under.
- `source_artifacts` lists nested `path` and `sha256` entries.
- `id_map` lists nested `source` and `target` entries.
- Source `new` in `id_map` declares a new requirement.

The current `rules_version` is `1`.
State it here once.
Templates and fixtures repeat the value in frontmatter only.
Status is one of `draft`, `ready`, or `handed-off`.
Registers in `01` and `06` carry `Status`, `Superseded by`, and `Reopened by`.
Resolved rows leave the active tables.
A supersession target must resolve in some register.

## Layout

The index page shape comes from `uvx --from chewcw-artefact@latest artefact format --kind pack-index --target file`.
The other six pages keep their shapes in their page files under `references/pack/`.
The pack validator still checks the whole version folder.

```
<plan-pack-dir>/<YYYY-MM-DD-HHMMSS>-<initiative>/
  CURRENT                      live version and seal digest, written by the seal command
  v1.0/                        00…06 + pack.json — sealed and read-only
  v1.0.sha256
  v1.1/                        next approved state, edited copy
  v1.1.sha256
  CHANGELOG.md                 was → now, reason, ids and phases touched
  CHANGELOG.diff               diff -ruN -x pack.json vOld vNew, written at the root
```

The version folder is the pack.
The validator is given the version folder for normal checks.
It is given the initiative root for handoff and resume checks.
`CURRENT`, `CHANGELOG.md`, `CHANGELOG.diff`, and root `.sha256` files sit outside the version folder.
None of them is sealed.

Seal only with `--seal --seal-root <initiative-root>`.
That command writes the root `<version>.sha256` file.
It also writes `CURRENT` with two lines:

```
current: v1.1
seal: <sha256 of the seal file bytes>
```

`CURRENT` has those two lines only.
No hand-written root state exists.
Copy a version with `cp v1.0/[0-9][0-9]-*.md v1.1/`, never `cp -r`.
Keep the `version:` field in `00-index.md` equal to the folder name.
Set `version` and `status: handed-off` before sealing.
An old sealed version stays immutable under its recorded `rules_version`.
A new version carries any migration to current rules.

## Changelog relationships

`CHANGELOG.md` at the root describes the newest version transition.
It is rewritten at each transition.
`CHANGELOG.diff` is the mechanical diff between the two sealed version folders.
The changelog entry names the revision that caused the change.
It names the finding or pack link that caused it too.
The diff proves the changelog listed every changed file.

## The pages

Each page format lives in its own file under `references/pack/`, named for the document it
formats. The rules above apply to every page. The page files carry only what is specific to
that page, and never restate a rule from here. Open the page you are writing.

| File | Formats | What it settles |
|---|---|---|
| `pack/00-index.md` | `00-index.md` | the reading map, decisions, vocabulary, landmarks, and the paste-able agent brief |
| `pack/01-scope-statement.md` | `01-scope-statement.md` | problem, outcome, baseline, boundary, constraints, assumptions, authority |
| `pack/02-requirements.md` | `02-requirements.md` | the requirement table, the `Verification` kinds, and NFR coverage |
| `pack/03-architecture.md` | `03-architecture.md` | context, components, contracts, data, auth, runtime, deployment, cross-cutting concepts, known limitations |
| `pack/04-design.md` | `04-design.md` | flows, states, permissions, rules, interfaces, data shapes, migration, release, edge cases |
| `pack/05-phases-wbs.md` | `05-phases-wbs.md` | phases, the dictionary, consumes and produces, sequence. The splitting rules are `wbs-rules.md`'s subject |
| `pack/06-delegated-and-open.md` | `06-delegated-and-open.md` | delegated decisions, open questions, external dependencies, risks, change control, proof of handoff |
| `pack/changelog.md` | `CHANGELOG.md` at the initiative root | the audit log each version transition rewrites |
