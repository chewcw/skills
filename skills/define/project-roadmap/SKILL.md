---
name: project-roadmap
description: Turn a system concept into a project definition, a requirements registry, and a multi-release roadmap before any implementation planning. Use it when the user arrives with a concept note, an idea for a whole system, or a system to replace. Use it when they ask what it is made of, and what goes into the first version. Use it when they ask what waits, or what to build first, second, and third. It covers "where do we start", "plan the next year of development", and "what do I show the board". It also covers "we have a wish list, what is the order". It stops at what to build and in what order. One release at that point goes to master-plan.
compatibility: Requires ai-path on PATH or via uvx. Run with uvx --from chewcw-ai-path@latest ai-path
---

# Project Roadmap

## Defaults

Every question here names one default, marked `[default]` on one option.
Silence takes it. So does a run with no human present.
Say which default you took, and why, in one line.
A gate that decides whether work proceeds defaults to no.
A default never publishes, deletes, tags, merges, or rewrites shared history.

**Announce at start:** "I'm using the project-roadmap skill. Discovery first, then the definition, requirements, and release order. No stack, no dates."

Settles what the system is, what it must do, what it is made of, and in what order it gets built. It stops where the technical plan starts.

```
concept (note | email | inventory | pitch)
  → discovery questions
  → PROJECT.md, REQUIREMENTS.md, ROADMAP.md, DECISIONS.md
  → approval on the release order → history/rev-01.md
  → one release → master-plan → its own spec and build
  → that release ships → as-built line, dispositions → next revision
```

## Fit check — before any question

| Shape | Tell | Where it goes |
|---|---|---|
| System | several user groups or several capabilities, more than one release | here |
| One idea, one effort | can be specced in one pass | `intent-to-scopes` |
| One feature in a live product | boundary already exists | `grill-to-spec` |
| One release chosen, needs a build plan | roadmap exists | `master-plan` |
| Spec exists, needs tasks | spec is settled | `writing-plans` |

When it is not this skill, name the route in one line and stop.

**Where the roadmap directory comes from.** Run `uvx --from chewcw-ai-path@latest ai-path roadmap`, or the bare `ai-path roadmap` when it is on PATH. Where neither `ai-path` nor `uvx` is available, use `docs/roadmap/` and say once that you fell back to it.

## What it writes

One folder per system: `<roadmap-dir>/<slug>/`. Four documents and one snapshot folder, one job
each.

| File | Holds | Never holds |
|---|---|---|
| `PROJECT.md` | vision, users, what they do today, in and out of scope, success, refusals, binding constraints, `A-` assumptions, `O-` open questions | a release plan, a feature list, a schedule |
| `REQUIREMENTS.md` | `RQ-` registry with source and acceptance criterion, `N-` non-functional targets, `C-` capability map | a design, an interface, a data model |
| `ROADMAP.md` | `REL-` releases with objective, capabilities, dependencies, exit criteria, scope boundary, parallel tracks, `revision` and changelog | dates, effort, cost, headcount, technology |
| `DECISIONS.md` | `D-` decisions deferred with owner and the release that must settle them. Settled decisions with date and source, pointing at their ADR | a decision this skill made on the user's behalf |
| `history/rev-<NN>.md` | a verbatim copy of `ROADMAP.md` at each approved revision, zero-padded so file order is revision order | an edited copy, a diff, a hash |

Identifiers: `RQ-01` requirement, `N-01` non-functional target, `C-01` capability, `F-01` foundation, `REL-1` release, `A-1` assumption, `O-1` open question, `D-1` deferred decision.

An `Out of scope` entry may name the `RQ-` it retires: `RQ-07 — supplier quality: SAP owns orders only.` Without the id, a retired requirement and a forgotten one look the same to the gate.

## Runtime

**Phase 0 — Load.** Read what exists: the note, the repo, prior docs. Print one screen: *known · will ask · out of reach*. Ask nothing a file already answers. Write no artifact yet.

**Phase 1 — Discovery.** Ask one question at a time. The questions are the problem and what people do today, and who uses it and who decides. They also cover observable success, what would make it a failure even if it worked, and the binding constraint. Each question carries your guess, what changes depending on the answer, and a recommendation. Stop once those five can be stated. Restate them, and wait for a plain yes. With no live user, record each unanswered question as an `A-` with your guess. Never call the set approved.
Default: the guess, recorded as an A-.

**Phase 2 — Requirements.** Elicit what the system must do and the targets it must hit. Each `RQ-` carries a source and an acceptance criterion a stranger could check. Non-functional targets get a number in `N-` (volume, latency, availability, retention, recovery). Anything unconfirmed becomes `A-` or `O-` with an owner. Nothing is silently invented.

**Phase 3 — Capabilities.** Group requirements into `C-` capabilities. A capability is something a user can do or see, never a layer ("the API work"), a phase ("MVP"), or a component ("the database"). It has an outcome and a boundary. Six to fifteen for one system. Past twenty, this is two systems: say so.

**Phase 4 — Foundations.** Name what must exist before capabilities work: identity, master data, integration, eventing, reporting. Each `F-` names the capabilities it unblocks. Never design one here. How it is built is a `D-`.

**Phase 5 — Sequence.** Each release gets one objective, the `C-` and `F-` it delivers, its dependencies, observable exit criteria, and what it leaves out. Order by value, dependency, and risk. The release that proves the riskiest assumption goes early, even if it is not the most valuable. State where work can run in parallel. A deadline the user gives cuts scope. It never expands a release.

**Phase 6 — Challenge, then approve.** Run the checks below and fix what fails. Then present one screen: releases in order, objective and exit criteria each, and the boundary. Ask for a plain yes. Set `status: approved` and bump the revision. Copy `ROADMAP.md` to `history/rev-<NN>.md` only after the plain yes.
Default: not approved. The status stays draft.

Then run the gate: `python3 scripts/validate_roadmap.py <roadmap-dir>/<slug>`. It exits 0 clean and 1 with one line per finding. Fix what it reports and run it again. A clean exit is not the approval. The plain yes was.

**Phase 7 — Change.** Two kinds, and they edit different things. Name which one you are doing before touching a file.

*7a — Revise the plan.* An implementation finding, a new stakeholder, or a dead capability. Classify it as scope, order, or definition. Touch only those sections. A shipped release is closed. New wants go to a later release.

*7b — Record a shipped release.* Walk that release's exit criteria when it ships. A criterion that fails, or that was met by work the roadmap never named, is drift. Drift is recorded, never edited away: append to that `REL-` block and change nothing else in it.

```
**As built** <date> — <what shipped>. Exit criteria <n> pass, <n> fails: <which>
**Disposition** <RQ- or C-> — re-homed to REL-<n> | merged into <C-> | dropped, out of scope: <why> | parked as <O-n>
```

Every `RQ-` or `C-` that shipped short gets exactly one disposition. Leftover never inherits its old slot: a re-home is a new sequencing decision made now, and the line records which one it was. Then run the checks below again on every release that moved, because a re-home can break a dependency line that was fine before.

Both kinds end the same way. Bump `revision` and write the changelog entry that names the affected releases. Write the entry first under `## Changelog`, above older entries. Take the plain yes. Then copy `ROADMAP.md` to the next `history/rev-<NN>.md` and run the gate again.

## Checks before approval

- Every release can be demonstrated by its own exit criteria, and none names a development activity as done.
- Every `C-` traces to an `RQ-`, and every `RQ-` sits in exactly one release or in out-of-scope with a reason.
- No release depends on a capability delivered later.
- Every `F-` has a home: inside a release, or in a labelled phase before the first release that needs it.
- Nothing names a technology, vendor, cost, effort or date the user did not state.
- The out-of-scope list is not empty, and the parallel note is present or the order is stated as strictly linear.

## Hard rules

1. **Discovery before requirements, requirements before capabilities, capabilities before releases.** A release list written before the capability map is a guess with headings.
2. **No estimate, no date, no cost, no headcount.** A constraint the user states is a fact in `PROJECT.md`. It never becomes a schedule. The team that builds sizes the work.
3. **No stack, no schema, no vendor, no interface.** Each leaves as a `D-` with an owner and the release that must settle it. This is the boundary that lets one release be planned properly later.
4. **An unmarked guess is a defect.** Unknown is `O-` with an owner and a date. Assumed is `A-`. Deferred is `D-`. Empty is not allowed.
5. **A capability with no requirement is scope creep. A requirement in no release is a dropped requirement.** Both are fixed before approval.
6. **A foundation is never invisible.** Hiding it in a release it does not fit makes the first release late and the second impossible.
7. **An approved roadmap changes by revision, not by edit.** Changelog names the releases that moved.
8. **A promise stays recoverable. A shipped release stays closed.** Every approved revision of `ROADMAP.md` has a byte-for-byte copy in `history/`. A closed release accepts two appends and nothing else. The first is an `**As built**` line. The second is one `**Disposition**` per item that shipped short. Rewriting it to match what happened destroys the only record that keeps the next release order honest.
9. **This skill writes no code, no repo scaffold, no spec, no tasks.** One approved release goes to `master-plan`. This skill never runs it.

## Red flags

- A roadmap in one file, or in the same file as the requirements.
- "MVP" as a release name with no exit criteria.
- Release 1 carrying every capability, or every foundation in its own release.
- A capability map that is the component list from a diagram.
- Effort, weeks, months, or a dollar total in the roadmap, or a stack buried in "technical notes".
- Requirements with no source, or acceptance criteria that restate the requirement.
- Calling the roadmap approved without a plain yes.
- A closed release rewritten to match what shipped, or a leftover quietly given a later slot.
- A revision bumped with no `history/rev-<NN>.md` beside it.

## Verification

- [ ] A fit line opened the run
- [ ] Questions came first. The first artifact was written after at least one answer
- [ ] All four documents exist under `<roadmap-dir>/<slug>/`
- [ ] `PROJECT.md` states vision, users, today's process, in and out of scope, success, refusals and the binding constraint
- [ ] Every `RQ-` has a source and an observable acceptance criterion, and maps to a `C-`
- [ ] Every `REL-` has objective, capabilities, dependencies, exit criteria and its scope boundary
- [ ] No date, effort, cost, headcount, or technology appears that the user did not state
- [ ] Every `revision:` in `ROADMAP.md` has a matching `history/rev-<NN>.md`, and the newest copy matches the current revision
- [ ] `python3 scripts/validate_roadmap.py <roadmap-dir>/<slug>` exits 0
- [ ] A shipped release carries an `**As built**` line and one `**Disposition**` per item that shipped short, and no other part of that `REL-` block changed
- [ ] The checks ran, the user gave a plain yes, and the changelog entry matches the approval

## Handing one release to master-plan

Give `master-plan` only: the `REL-` block, the `RQ-` and `N-` rows it names, the constraints and refusals from `PROJECT.md`, and the `D-` rows due in that release. It pins architecture, writes the scope statement and WBS, and sizes the work. If it contradicts the roadmap, that is a Phase 7a revision here, not an edit there.

Read `references/interview.md` before the first question and `references/example-mes.md` before drafting the first set. `references/validate.md` lists what the gate checks and what it cannot see, and `scripts/test_validate_roadmap.py` runs the gate's own tests.

## Next skill

- If one release is approved and chosen: `master-plan` - pass the `REL-` block, its named `RQ-` and `N-` rows, the `PROJECT.md` constraints and refusals, and the due `D-` rows.
- If no release is approved: stop here. This skill writes no spec and no tasks.
