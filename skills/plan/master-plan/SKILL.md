---
name: master-plan
description: Turn one requirement into a handoff pack another team and their agent can build from without interviewing you. It produces a scope statement and a requirement registry with IDs. It adds a pinned architecture, a design, and a phase split with a deliverable-oriented WBS and dictionary. It also adds a delegated/open list. All of it lives under `docs/plan/<YYYY-MM-DD-HHMMSS>-<initiative>/v1.0/`, sealed at handoff. It is a technical plan, not a project plan. It holds no estimates, no delivery dates, no budget, and no staffing, because the receiving team sizes its own work. Later changes go in a new version folder with a root changelog and diff. Use it when the user says "we have a requirement, plan the development", "write a master plan", or "scope this out for the dev team". Use it also for "make a WBS" or "produce a scope statement". Use it also when someone asks for scopes, work packages, a requirements list, architecture, or a phase split ahead of handing work to developers.
disable-model-invocation: true
compatibility: Requires ai-path and artefact on PATH or via uvx. Run with uvx --from chewcw-ai-path@latest ai-path && uvx --from chewcw-artefact@latest artefact
---

# Master Plan

## Defaults

Every question here names one default, marked `[default]` on one option.
Silence takes it. So does a run with no human present.
Say which default you took, and why, in one line.
A gate that decides whether work proceeds defaults to no.
A default never publishes, deletes, tags, merges, or rewrites shared history.

This skill is the handoff exit. It never writes to the execution-plans directory (`ai-path plans` names it) and never moves a queue label.

**Announce at start:** "I'm using the master-plan skill. Intake, five questions, draft the pack, correction pass, read-back, gate, seal."

One requirement in, one sealed handoff pack out. The receiving team specs, plans, and builds from the pack. This skill stops there.

```
requirement (paragraph | PRD | ticket | repo)
  → five human-only facts
  → seven documents + pack.json in v1.0/
  → read-back by a reader who did not write it
  → validate_pack.py
  → v1.0.sha256 at the initiative root
  → another team's spec → their plan → their build

later change:
  → copy numbered docs to v1.1/
  → edit, validate, approve, seal v1.1.sha256
  → CHANGELOG.md + CHANGELOG.diff at the root
```

## When to use

- A requirement exists and development is being planned or handed to another team.
- Someone asks for a WBS, a scope statement, a requirements list, a phase split, or a "master plan".
- Work is going to a contractor, a partner team, or a separate agent that cannot ask you questions later.

**When NOT to use:**

- You are about to build the work yourself in this session. Use `writing-plans`, which writes an execution plan with tasks.
- No boundary is agreed yet and the idea is still a wish. Use `intent-to-scopes` first.
- You are asked what the work will cost, how long it will take, or who should do it. Sizing belongs to the people who do the work. This skill produces the technical scope they size from. A number written here would be yours, not theirs.
- One file, obvious fix, no handoff.

**Do not write into the execution-plans directory (`ai-path plans` names it).** That directory belongs to execution plans and is parsed by `writing-plans`, `subagent-driven-development`, and `work-queue`. A master plan there is read as an executable plan by three tools.

## Read first

| File | For |
|---|---|
| `references/pack-format.md` | the shared pack rules: no sizing, capacity vs design input, picture pairing, layout, sealing |
| `references/pack/` | one file per page: the template and column contracts for `00` through `06` and the changelog |
| `references/ids.md` | `R#`, `WP-`, `A#`, `O#`, `D#`, `P#` rules and trace syntax |
| `references/questions.md` | the five questions, their exact shape, the twelve cap, and why there is no effort question |
| `references/depth-line.md` | what to pin, what to delegate, and the test between them |
| `references/wbs-rules.md` | decomposition rules, when to split, dictionary fields, why there is no estimate |
| `references/gate.md` | finding codes, seal, version folders, freeze, changelog rules |
| `evals/files/clean-pack/v1.0/` | a filled pack — read `00`, `03`, and `05` before drafting your first one |

**Where the pack directory comes from.** Run `uvx --from chewcw-ai-path@latest ai-path plan-pack`, or the bare `ai-path plan-pack` when it is on PATH. Where neither `ai-path` nor `uvx` is available, use `docs/plan/` and say once that you fell back to it.

## The pack

Written to `<plan-pack-dir>/<YYYY-MM-DD-HHMMSS>-<initiative>/v1.0/` in the target project. Dated folder per initiative, version folder per approved state.

| File | Holds |
|---|---|
| `00-index.md` | title, status, and version. A **role work map** (what each reader decides and must not decide), **decisions the reader owns**, **load-bearing assumptions**, and a **vocabulary**. A **paste-able agent brief**, phase summary, trace summary, and what the receiver owes back |
| `01-scope-statement.md` | problem, **current state**, in scope, out of scope, deferred, constraints, assumptions `A#`, authority |
| `02-requirements.md` | `R#` registry with priority, acceptance criterion, source, and **`Verification`**. It also holds the NFR targets, plus a stated reason for every quality category left without one |
| `03-architecture.md` | components and a **context picture**, external contracts, data ownership with an existing/new flag, auth, and NFR numbers. It also holds a **runtime view**, a **deployment view**, **alternatives considered**, **cross-cutting concepts**, **known limitations**, and pinned decisions with sources |
| `04-design.md` | flows, states, permissions, rules, failure states, **migration**, **release and rollback**, **edge cases**, and screens or a stated `[N/A]`. It needs a **picture** for a branched flow or a cyclic state set. It needs **ids on every citable list**: flows `F#`, states `ST#`, screens `SC#`, edge cases `E#` |
| `05-phases-wbs.md` | `P#` phases, `WP-` tree, WBS dictionary with **`Spec`, `Consumes`, and `Produces` columns**, a **dependency picture** — no estimate column, ever |
| `06-delegated-and-open.md` | `D#` decisions handed away, `O#` open questions, **external dependencies to get**, a **risk table**, change control, handoff acceptance, **`PROOF-` exercises the receiver runs before they accept** |
| `pack.json` | generated by the validator, never hand-edited |
| `<version>.sha256` | the seal, written last, at the initiative root — never inside the version folder |

Read the project glossary before writing pack vocabulary. Run `ai-path get glossary --name GLOSSARY.md` and reuse its terms. Where neither `ai-path` nor `uvx` is available, use `docs/glossary/GLOSSARY.md` and say once that you fell back. If the glossary skill is not installed, read that file directly. Do not write the glossary here.

Pictures are `mermaid` blocks inside the documents, never separate files. The seal covers the picture and the changelog diff shows it. `references/pack-format.md` says which sections need one. The validator compares each picture against the table beside it and against the prose. It reports `DIAGRAM_MISSING` or `DIAGRAM_DRIFT`.

Wire text follows the same rule. Route contracts live in `04 § Interfaces`. Error catalogues live in `04 § Errors`. Schemas and seed fixtures live as fenced `json` blocks in `04 § Data shapes`. All of it stays inside the pack. Never open a second normative folder beside the pack. A side folder is unsealed and a second truth. Binary test media are receiver-owned. The pack states the caps, and `06` verifies them.

**Every section is text first, picture second.** The prose is what the seal attests. The block is for human reading. Every box, participant, and state drawn must be named in the prose beside it.

At the initiative root, beside the version folders: `CURRENT` (which version is live and its seal hash). Also `CHANGELOG.md` and `CHANGELOG.diff` when there is a later change, and optionally `handoff-briefing.html`. None of them are pack documents. The validator ignores them.

## Runtime

**Phase 0 — Intake.** No questions. Read whatever arrived: pasted text, file paths, links, a PRD, a ticket, the repo. Print one screen: *known · will guess · must ask*. Nothing else.

**Phase 1 — Five facts.** One question at a time, in the shape `references/questions.md` gives. Boundary first. Twelve questions maximum for the whole run. Past twelve it becomes an `A#`. Never ask for a delivery date, a budget, a headcount, or how long the work takes. Those are the receiving team's to decide, and `references/questions.md` says why in full.

**Phase 2 — Draft.** All seven documents. Every guess carries `[ASSUMPTION A#]`, every gap carries `OPEN O#` with an owner and a date, every handed-away decision carries `[DELEGATED D#]`. Every `WP-` names its `Spec` section. Each graph-shaped section carries its `mermaid` block, drawn from the text rather than from memory. Nothing states an effort: no dev-days, no range, no total, no "roughly three weeks". Capacity stays: `2.1M rows`, `50 rps`, and a 90-day window are what the receiver sizes from. A blank section is a defect. A sized one is a different defect.

Render the index skeleton with `artefact format --kind pack-index --target file`. Fill it from `references/pack-format.md` and the index page template rules.
Fallback, for a run with no tool. Fields: pack, title, status, version, date, requester, tech_lead, source_artifacts, questions_asked.
Sections in order: Read this if you are, Decisions, Load-bearing assumptions, Vocabulary, Where things live.
Then: Changed since the last seal, Hand this to an agent, Phases, Trace summary, Start here, What you owe back.
Lines: **Summary (30 seconds):**, **This pack is:**, **This pack is not:**. Tables: Read this if you are, Decisions, Vocabulary, Phases.

**Phase 3 — Correction pass.** Name the three to five draft claims with the highest downstream impact and ask about those only. Everything unflagged stands unless the human volunteers a change.

**Phase 4 — Technical pass.** Separate round, separate person allowed. If no technical owner is available, the section becomes `[DELEGATED D#]`. Never invent an architecture to fill the space.

**Phase 4.5 — Read-back.** A reader who did not write the draft reads exactly two files. One is `00-index.md`. The other is the one document their role needs. For an interface-heavy delivery that document is `04`, which carries the wire contract in its `§ Interfaces`. They open nothing else, and answer four questions:

1. What is excluded?
2. Which work package comes first, and what proves it done?
3. What do you decide, and what must you leave alone?
4. Which fact did you need that is not in those two files?

A "don't know" on 1–3, or any answer to 4, sends you back to Phase 2. The result lives in the run, never in the pack: a read-back note is not a document and is never sealed.

A fresh agent session is the cheaper reader and the closer one — it is the reader the pack will actually have. Give it the two paths and nothing else. Handing it the whole folder, or this conversation, makes the test prove nothing.

**Phase 5 — Gate.** Run the validator. List findings. The read-back must also be clean: every gap it found is closed or turned into an `O#` with an owner and a date. Ask the readiness question only after both.
Default: not ready. A missing answer holds the seal.

```bash
python3 scripts/validate_pack.py <plan-pack-dir>/<dir>/v1.0            # findings, exit 1
python3 scripts/validate_pack.py <plan-pack-dir>/<dir>/v1.0 --emit     # findings + pack.json
python3 scripts/validate_pack.py <plan-pack-dir>/<dir>/v1.0 --seal --seal-root   # seal beside the folder
```

## The optional briefing

When the pack goes to a human who will not read seven documents, build one page beside the version folders, at `<initiative>/handoff-briefing.html`. It is a briefing, not a record. No fact in it may be absent from the numbered documents. It is never sealed, and rebuilding it is always allowed.

Read the shapes from `03`, `04`, and `05` in their sealed version. Do not add a component, a step, or a state that is not in the table. The tool is the reader's choice. This skill names none, and the page is a convenience rather than a deliverable.

Rebuild it when `CURRENT` changes. A briefing that is a version behind is a nuisance. Nothing downstream depends on it being right, which is exactly why it belongs outside the seal.

## Scripts

| Script | Purpose |
|---|---|
| `scripts/validate_pack.py` | the gate: findings as `path:line: CODE`, `--emit` writes `pack.json`, `--seal --seal-root` writes `<initiative>/<version>.sha256` |
| `scripts/test_validate.py` | 127 checks over the parser, the freeze, version folders, id allocation, and id stability. They also cover the no-estimate rule, picture pairing, drift in both directions, consume resolution, NFR coverage, and spec parity. Run it after changing the validator or any table header |

**Phase 6 — Handoff.** Set `version` and `status: handed-off` **before** sealing. Seal to the initiative root, write `CURRENT`, commit, then tell the receiving team:

```bash
cd <plan-pack-dir>/<dir> && sha256sum -c v1.0.sha256 --quiet && echo verified
```

**Phase 7 — Later change.** A sealed version folder is never edited. Copy only `[0-9][0-9]-*.md` into the next version folder. Never use `cp -r`, which would drag the seal along. Edit there and run the validator. Ask the seal question with the ids the change touches. Seal the new `<version>.sha256`. Write `CHANGELOG.md` and `diff -ruN -x pack.json v1.0 v1.1` at the root. Then update `CURRENT`.
Default: no seal. The version folder stays open and unsealed.

## Hard rules

1. **Twelve questions, maximum.** The cap is what keeps this from becoming a form.
2. **Never ask what an artifact already answers.** Asking something present in the supplied PRD is a defect in the run.
3. **No estimate, no delivery date, no budget, no headcount.** Not a column, not a total, not one sentence. The receiving team sizes its own work. The pack's job is to make their number possible, not to pre-empt it. `ESTIMATE_IN_PACK` enforces the mechanical half of this rule.
4. **No blank sections.** Unknown is `OPEN O#` with an owner and a date. Assumed is `A#`. Handed away is `D#`. Empty is not allowed.
5. **An unsourced pinned decision is an assumption.** If no document or person said it, it is `A#`, never a fact.
6. **Pin only what is expensive to reverse.** The test and the worked examples are in `references/depth-line.md`.
7. **A work package states an acceptance criterion and one owner role**, or it is not a work package.
8. **A sealed version folder is read-only.** A change is a new version folder, sealed at the root, plus `CHANGELOG.md` and its mechanical diff. Never edit a sealed folder, never re-seal one, never `cp -r` a sealed folder into the next version.
9. **Every `WP-` names its `Spec` section.** A receiver who cannot find the design invents one. The column is checked, not suggested.
10. **A picture never replaces a row, and never adds one.** The table is the record. The block is how a reader gets the shape. Every box, participant, and state in a block is named in the prose beside it. The validator says so in both directions: `DIAGRAM_DRIFT` when the block lost a row, and when the prose never mentions a name the block draws.
11. **A briefing is not a pack document.** An optional `handoff-briefing.html` at the initiative root may be rebuilt at any time. It is never sealed, cited, or handed over as the record.
12. **Capacity stays, effort does not.** A volume, a rate, a latency target, a window, or a retention period is a design input. It belongs in the pack. A duration, a cost, or a headcount does not belong in the pack.
13. **Every `R#` names how it is checked, and every quality category is answered.** `Verification` is test, inspection, analysis, or demo. A category with no target carries `[no target — reason]`, because silence cannot be told apart from never having considered it.
14. **A risk names its mitigation and the phase that absorbs it.** No probability score, no severity maths. A mitigation landing in no phase is a worry rather than a risk, and belongs in `O#`.
15. **A pack marked `ready` carries proof of handoff.** The receiver builds, deploys, diagnoses, restores, and rotates before they accept. Documents received is not control accepted.
16. **A received behaviour is written down before it is replaced.** `01 § Current state` says who uses what today and what must keep working. Without it, the receiver rebuilds the wrong half.
17. **A defect the receiver inherits is stated.** `03 § Known limitations` names the existing defects and debt in the area being changed. `§ Risks` looks forward. This looks back.
18. **A package states what it consumes and what it produces.** Order is not a contract. Two packages that must agree on a payload write the agreement down.
19. **A dependency that someone else has to hand over is not an `O#`.** `06 § External dependencies` names it, an owner, and the phase it must land by.
20. **The pack is the single normative source.** Exact wire text, error catalogues, payload schemas, and seed fixtures live inside the seven documents. They never live in a side folder. A side folder is unsealed and a second truth. An unsealed version folder may be edited in place. Seal before handoff, and after sealing a change is a new version folder.

## Common failures

- Decomposing into activities ("write code", "run tests") instead of deliverables. See `references/wbs-rules.md`.
- Producing twelve pages of prose the receiving team skims, with the boundary buried in paragraph four.
- Guessing the technical shape because the tech lead was not available, then presenting it as settled.
- Writing "4 dev-days" into a work package, or a "12 days total" line in `00`. The number is someone else's to give. It reads as agreed once sealed, and its author cannot defend it. The same holds for a deadline, a weekly capacity, or a team roster.
- Splitting a package because it "feels big" instead of because it holds two deliverables. That is an estimate with the number filed off.
- Leaving the out-of-scope list empty, which reads as "nothing is excluded".
- Sealing a pack with `O#` items that block phase one.
- Writing one unknown twice, as an `O#` with an owner and a date and again as an `A#` the
  pack assumes. `references/ids.md § Namespaces` says which one owns it.
- Editing a sealed version folder instead of opening the next version. The seal lives at the initiative root for exactly this reason: a copied folder cannot inherit it.
- Handing over a pack whose `00` does not say what the receiver decides. They read all seven documents to find out, or they read none and ask you.
- A picture that draws the system the author wishes existed: three tidy boxes, no `[ASSUMPTION A#]`, no open question. The reader never returns to the section that holds the caveats. If the diagram cannot carry the caveat, the prose beside it must carry it.
- Filling every section because the template has one. `[N/A — reason]` is a valid body for `00`, `01`, `03`, and `04`. Padding them with invented content costs more than an honest blank.
- Deleting `2.1M rows` or `50 rps` to stay clear of the no-estimate rule. That is the number the receiving team sizes from, and a pack without it hands them scope with nothing to measure it against.
- Pinning a provider, a schema, or a pagination style without recording what lost. The receiver rebuilds the rejected option, and the reason it lost is gone.
- Moving stored data with no `04 § Migration`, or releasing with no `04 § Release and rollback`. The receiving team meets both in production, on data they cannot put back.
- Adding a node to a `mermaid` block and not to the prose. The human reads the picture, the agent reads the paragraph, and they finish with different facts.
- Listing nine quality categories with a target each because the list exists. Six `[no target — reason]` lines say more than nine invented targets, at less cost.
- A risk table with probability and impact columns. Nobody measured either number. A reader treats the score as data. Trigger, mitigation, phase says what the receiver can act on.
- Reading proof of handoff as a formality. If they never built from a clean checkout or rolled back, they received documents, not a system. The first real test is then production.
- Letting `03 § Data` mark every entity `new` to stay clear of `MIGRATION_UNDECLARED`. Existing rows are the migration, and the flag is a fact about the data rather than a checkbox.
- Writing a vocabulary of thirty terms. It is a glossary for words whose meaning narrows inside this initiative, ten at most.
- Filling `§ Current state` with the history of the problem. Three bullets: who uses it, what exists, what must not break.
- Recording a dependency as an `O#`. "Is the sandbox ready?" reads as an unknown. "Sandbox account, Sam, P1" reads as a thing to chase, and the phase it blocks is visible.
- Skipping the read-back because the author is also the reader. Then the pack was never read the way its receiver will read it, and the first real reader is the one who quotes from it.
