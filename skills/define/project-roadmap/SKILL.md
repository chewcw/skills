---
name: project-roadmap
description: Turn a system concept into a project definition, a requirements registry, and a multi-release roadmap before any implementation planning. Use it when the user arrives with a concept note, an idea for a whole system, or a system to replace. Use it when they ask what it is made of, and what goes into the first version. Use it when they ask what waits, or what to build first, second, and third. It covers "where do we start", "plan the next year of development", and "what do I show the board". It also covers "we have a wish list, what is the order". It stops at what to build and in what order. One release at that point goes to master-plan.
compatibility: Requires ai-path via uvx. Run with uvx --from chewcw-ai-path@latest ai-path
---

# Project Roadmap

## Defaults

Every question names one default, marked `[default]` on one option.
Silence records `A-` for a guessable fact.
Silence records `O-` for a fact that must be named.
That includes authority.
Say which default you took, and why, in one line.
Status stays draft.
Silence never approves.
A gate that decides whether work proceeds defaults to no.
A default never publishes, deletes, tags, merges, or rewrites shared history.

**Announce at start:** "I'm using the project-roadmap skill. Discovery first, then the definition, requirements, and release order. No stack, no dates."

This skill settles what the system is, what it must do, and in what order it gets built.
It stops where the technical plan starts.

```
concept (note | email | inventory | pitch)
  → discovery questions
  → PROJECT.md, REQUIREMENTS.md, ROADMAP.md, DECISIONS.md
  → approval on the release order → history/rev-01.md
  → one approved release → handoff manifest
  → that release ships → --record-shipped → next revision
```

## Fit check — before any question

| Shape | Tell | Where it goes |
|---|---|---|
| System | several user groups or capabilities, more than one release | here |
| One idea, one effort | one effort, size still unproved | `intent-to-scopes` |
| One feature in a live product | boundary already exists | `grill-to-spec` |
| One release chosen, needs a build plan | roadmap exists | `master-plan` |
| Spec exists, needs tasks | spec is settled | `writing-plans` |

When it is not this skill, name the route in one line and stop.

**Where the roadmap directory comes from.** Run `uvx --from chewcw-ai-path@latest ai-path roadmap`.

## What it writes

One folder per system: `<roadmap-dir>/<slug>/`.
Four documents, one snapshot folder, and one snapshot hash file.

| File | Holds | Never holds |
|---|---|---|
| `PROJECT.md` | vision, users, today's process, in and out of scope, success, refusals, binding constraints, `A-`, `O-` | a release plan, a feature list, a schedule |
| `REQUIREMENTS.md` | `RQ-` registry with source and acceptance criterion, `N-` targets, `C-` capability map | a design, an interface, a data model |
| `ROADMAP.md` | `REL-` releases with objective, capabilities, dependencies, exit criteria, scope boundary, parallel tracks, `revision`, changelog | dates, effort, cost, headcount, technology |
| `DECISIONS.md` | `D-` decisions deferred with owner and settling release. Settled decisions with date and source | a decision this skill made on the user's behalf |
| `history/rev-<NN>.md` | a verbatim copy of `ROADMAP.md` at each approved revision | an edited copy, a diff |
| `history/snapshots.sha256` | one hash line per snapshot file | a hand-written status report |

Identifiers stay roadmap-local: `RQ-`, `N-`, `C-`, `F-`, `REL-`, `D-`, `O-`, `A-`.
The handoff manifest maps `RQ-` and `N-` to `R#`, and `D-`/`O-`/`A-` to pack forms.
`C-`, `F-`, and `REL-` stay roadmap-local.
An `Out of scope` entry may name the `RQ-` it retires.

## Runtime

**Phase 0 — Load.** Read what exists: the note, the repo, docs.
Print one screen: *known · will ask · out of reach*.
Ask nothing a file already answers.
Write no artifact yet.

**Phase 1 — Discovery.** Ask discovery questions batched by branch.
Cover the problem, today's process, users, the decider, success, failure, and the binding constraint.
Each question carries your guess and a recommendation.
Restate them, and wait for a plain yes.
With no live user, record guessable facts as `A-` and must-name facts as `O-`.

**Phase 2 — Requirements.** Elicit what the system must do and the targets it must hit.
Each `RQ-` carries a source and an acceptance criterion a stranger could check.
Non-functional targets get a number in `N-`.
Anything unconfirmed becomes `A-` or `O-` with an owner.
Nothing is silently invented.

**Phase 3 — Capabilities.** Group requirements into `C-` capabilities.
A capability is something a user can do or see, with an outcome and a boundary.
Six to fifteen for one system.
Past twenty, this is two systems: say so.

**Phase 4 — Foundations.** Name what must exist before capabilities work.
Each `F-` names the capabilities it unblocks.
Never design one.
How it is built is a `D-`.

**Phase 5 — Sequence.** Each release gets one objective, its `C-` and `F-`, dependencies, exit criteria, and exclusions.
Order by value, dependency, and risk.
State where work can run in parallel.
A user deadline cuts scope.
It never expands a release.

**Phase 6 — Challenge, then approve.** Run the gate and fix what it reports.

```bash
python3 scripts/validate_roadmap.py <roadmap-dir>/<slug>
```

Present one screen: releases in order, objective and exit criteria each, and the boundary.
Ask for a plain yes.
Set `status: approved` and bump the revision.
Copy `ROADMAP.md` to `history/rev-<NN>.md` byte-for-byte after the plain yes.
Then write `history/snapshots.sha256` with `--write-snapshot-hash`.

```bash
python3 scripts/validate_roadmap.py <roadmap-dir>/<slug> --write-snapshot-hash
```

A clean gate exit is not the approval.
The plain yes was.
Default: not approved.
The status stays draft.

**Phase 7 — Change.** Name which kind you are doing before touching a file.

*7a — Revise the plan.* An implementation finding, a new stakeholder, or a dead capability.
Classify it as scope, order, or definition.
Touch only those sections.
A shipped release is closed.
New wants go to a later release.
The changelog entry carries a date, a source, and the finding or pack link that caused the revision.
Bump `revision`, take the plain yes, copy the new snapshot, and rewrite the snapshot hashes.

*7b — Record a shipped release.* The only edit path is `--record-shipped`.
Give it structured `As built` text.
Give one `--disposition` per item that shipped short.

```bash
python3 scripts/validate_roadmap.py <slug-dir> --record-shipped REL-<n> --as-built "<text>" --disposition "ITEM=re-homed:REL-<n>"
```

Disposition kinds are `re-homed`, `merged`, `dropped`, and `parked`.
The command appends one `As built` line and one `Disposition` per flag.
It bumps the revision, adds the changelog entry, copies the snapshot, and rewrites `snapshots.sha256`.
It edits no other part of the closed release block.
A leftover never inherits its old slot.
A re-home is a new sequencing decision made now.

Read `references/interview.md` before the first question.
Read `references/example-mes.md` before drafting the first set.
`references/validate.md` lists what the gate checks and what it cannot see.
`scripts/test_validate_roadmap.py` runs the gate tests.
Resume a project with `--resume <project-root>` on the same script.
Use its next action, `master-plan` or `project-roadmap`.

## Hard rules

1. **Discovery before requirements, requirements before capabilities, capabilities before releases.** A release list before the capability map is a guess with headings.
2. **No estimate, no date, no cost, no headcount.** A stated constraint is a fact in `PROJECT.md`. It never becomes a schedule.
3. **No stack, no schema, no vendor, no interface.** Each leaves as a `D-` with an owner and the release that must settle it.
4. **An unmarked guess is a defect.** Unknown is `O-` with an owner. Assumed is `A-`. Deferred is `D-`. Empty is not allowed.
5. **A capability with no requirement is scope creep.** A requirement in no release and no out-of-scope row is dropped. Fix both before approval.
6. **A foundation is never invisible.** Hide it in no release it does not fit.
7. **An approved roadmap changes by revision, not by edit.** The changelog names the releases that moved.
8. **A shipped release stays closed.** Record it only through `--record-shipped`.
9. **This skill writes no code, no spec, and no tasks.** One approved release hands off by manifest.

## Red flags

- "MVP" as a release name with no exit criteria.
- A capability map that is the component list from a diagram.
- Effort, dates, or a stack in the roadmap.
- Requirements with no source.
- Calling the roadmap approved without a plain yes.
- A closed release rewritten to match what shipped.
- A revision bumped with no snapshot beside it.

## Verification

- [ ] A fit line opened the run, and questions came before artifacts
- [ ] All four documents exist under `<roadmap-dir>/<slug>/`
- [ ] `PROJECT.md` states vision, users, today's process, scope, success, refusals, and the binding constraint
- [ ] Every `RQ-` has a source and an observable acceptance criterion
- [ ] Every `REL-` has objective, capabilities, dependencies, exit criteria, and a scope boundary
- [ ] No unstated date, effort, cost, headcount, or technology appears
- [ ] Every revision has a snapshot and a hash line
- [ ] The gate exits 0, and any shipped release used `--record-shipped` only

## Handing one release to master-plan

Hand off with one manifest command:

```bash
python3 scripts/validate_roadmap.py <slug-dir> --handoff REL-<n> --out <file>
```

No hand-written handoff file exists any more.
The manifest carries the release block, its rows, its constraints and refusals, and the `id_map`.
If the master-plan skill is not installed, stop.
Hand the manifest path and the release id to the human.

## Next skill

- If one release is approved and chosen: use the `master-plan` skill with the handoff manifest.
- If `master-plan` is not installed, stop and hand the manifest to the human.
- If no release is approved: stop. This skill writes no spec and no tasks.
