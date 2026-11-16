---
name: intent-to-scopes
description: Interview the user about a vague, product-level idea, then write `.ai/intent/<slug>.md` and cut the idea into a small set of bounded slices, published as scope tickets labeled `ready-to-spec`. Upstream of grill-to-spec, which turns one scope ticket into a spec. Use when the idea is bigger than one feature ("build me X", "what should we build first", "write the intent", "break this into scopes"), or when the user has a vision but no agreed boundary.
---

# Intent to Scopes

**Announce at start:** "I'm using the intent-to-scopes skill. Intent interview, then slices with boundaries, then an intent file and `ready-to-spec` tickets."

This is the rung above `grill-to-spec`. It settles the product, then names the pieces. It does not write a spec for any piece.

```
idea
  ├── intent.md            ← this skill
  ├── scope ticket         ← this skill (label: ready-to-spec)
  ├── spec                 ← grill-to-spec (label: spec + ready-for-agent)
  └── plan                 ← to-spec-plan or ccw-superpowers:writing-plans
```

One artifact per rung. A rung that repeats the rung above it is a bug.

| Phase | Shape | What it produces |
|---|---|---|
| A. Intent | One question at a time | A confirmed product statement |
| B. Slices | Breadth-first, then a round of numbered questions | 3–7 bounded slices, with edges |
| C. Publish | No interview | `.ai/intent/` file + epic issue + `ready-to-spec` tickets |

## When to use

- A product-level idea with no agreed shape: "a tool for X", "rewrite Y", "an agent that does Z".
- The user asks what to build first, or which part to start with.
- The user wants the intent written down before any feature work.
- A previous `grill-to-spec` run came out too big and needs splitting. Start at Phase B in that case.

**When NOT to use:**

- The idea is already one feature with a visible scope. Go straight to `grill-to-spec`.
- The scope is agreed and one slice is picked. Go straight to `grill-to-spec`.
- The user wants a plan or code. Wrong rung: `to-spec-plan`, then implement.
- No live user. Phases A and B need answers, one at a time. Stop and report the missing answers. Do not invent intent.

## Rules that override everything

1. **Intent is settled before any slice is cut.** A slice inherits its boundary from the intent. Cut first and every slice argues for a different product.
2. **Intent is one copy, in the repo file.** The epic issue is an index that links to it. Tickets link to it by path. Nobody restates it, ever. Two copies drift, and the drift is silent.
3. **Every slice carries a boundary.** Outcome plus an explicit "does not do". A slice with no "does not do" hands the next rung a scope fight.
4. **3–7 slices. Coarse.** Not 27. What you cannot phrase sharply yet goes in the intent file's **Fog** section and graduates later. A big ticket list goes stale faster than it gets done.
5. **Fog is not a ticket, and out-of-scope is not fog.** Ticket when you can state the question sharply today. Fog when you can see the area but not the shape. Out of scope when the intent rules it out.
6. **Slices are capability, not layer or phase.** "Search by tag", not "the database work", not "phase 1".
7. **Facts are yours. Decisions are theirs.** Read the repo, the docs, the tracker. Never ask what you can find. Never decide what is the user's call.
8. **Two gates, both explicit.** No slices before an intent yes. No publishing before a slice-set yes.

## Phase A — Intent, one question at a time

**Step 0. Load what is already settled.** Read the repo, existing docs, `AGENTS.md` / `CLAUDE.md`, prior `.ai/intent/` files, and open issues. If an intent file already covers this idea, say so and ask whether to revise it or start a second one. Two intents for one product is usually a mistake.

**Step 1. Hypothesize with a number, before asking anything.**

```
HYPOTHESIS: <your best read of the product, two sentences>
CONFIDENCE: ~30% — missing: <what is still unresolved>
```

Below ~70%, always append the reason. The number is a test: if you wrote 80% but cannot predict their next three reactions, it is wrong.

**Step 2. One question, with your guess attached.** Questions worth asking, in rough order:

- Who is this for, and what do they do today without it?
- What is the one thing it must do that nothing else does?
- What is it made of, in their head? Tools, interfaces, one app or several?
- What is the hard limit: time, money, a platform, a skill, a dependency?
- What would make you call this a failure even if it works?
- What do you refuse to build or do, even if it helps?

The last two are the valuable ones and the ones people skip. **Refusals are intent.** A product with no stated refusals has no boundary, and every later slice will argue for scope you never wanted.

**Step 3. Watch for want vs should-want.** Probe when an answer is best-practice talk, convention, or a buzzword used as a goal ("scalable", "modern", "robust", "properly"):

> "If you didn't have to justify this to anyone, what would you actually want?"

**Step 4. Restate, then gate.**

```
Here's what I now think this is:

- What it is:      <one line>
- Who it's for:    <one line>
- Why now:         <one line — what changed>
- Success:         <one line — how we know it worked>
- Non-negotiables: <one line — what cannot be traded away>
- Never:           <one line — an explicit refusal>
- Hard limit:      <one line — the binding constraint>

Yes / no / refine?
```

**Gate A.** Only a plain yes passes. Treat these as not-yes and re-ask with two concrete options:

- "Whatever you think is best" → they are delegating, so they are not settled either.
- "Sounds good" → ask "anything you would change?"
- "Sure, let's go" → often a polite exit.
- "ok" after a vague restate → restate concretely and ask again.

Loop until an explicit yes. Do not cut slices on a maybe.

## Phase B — Slices, coarse and bounded

**Step 1. A breadth-first pass.** One round of numbered questions about the whole space, not depth on any one thread. The point is to find the seams, not to design each piece. Useful branches:

- The first outcome a user could see. What is the smallest thing that proves the idea?
- What in the idea is riskiest, most unsure, or least understood?
- What parts are clearly separable: separate users, data, or entry points?
- What must exist before anything else can work?
- Which parts are you unsure you even want? (These go to Fog, not to tickets.)

**Step 2. Draft candidate slices, then test each one.**

Every candidate has to pass all five:

- [ ] **One outcome**, stated as something a user can do or see.
- [ ] **A boundary**: a "does not do" line that a stranger would accept.
- [ ] **Standalone**: shippable and demoable without its blocked siblings.
- [ ] **One spec, one plan**: roughly 12 tasks or fewer once specced.
- [ ] **No hidden dependency** on an undecided fog item. If it has one, either the fog item becomes a slice, or this slice becomes blocked.

Over about 7 candidates, the idea is not one effort. Cut the destination, not the list: say so, and ask which part is the real product. The rest is still Fog or a second intent.

**Step 3. Name the edges.** For each slice, list the slices that must finish first. Order by risk, not by convenience: the slice that proves or kills the idea goes early, even if it is not the easiest. A slice that blocks nothing and is blocked by nothing is the first one.

**Step 4. Set the fog aside.** Write down what the answers pushed out of reach: the area you can see, the question you cannot phrase yet. Do not pre-slice it. One patch may become three tickets later, or none.

**Step 5. Present the set, then gate B.**

```
Slices, in order:

1. <name> — <outcome one line>
   does not do: <one line>
   blocked by: nothing

2. <name> — <outcome one line>
   does not do: <one line>
   blocked by: <slice name>

Fog: <n> areas, kept in the intent file, not ticketed yet.
Out of scope: <what the intent rules out>

Cut it or keep it? (yes / change)
```

**Gate B.** Only a plain yes passes. If they want to add a slice, add it and re-test all five boxes. If they want a slice renamed or split, do it and re-present the set.

## Phase C — Publish

Write no implementation code, and no spec, in this phase.

1. **Write the intent file** to `.ai/intent/<slug>.md` using the template below. Keep the whole file under about 150 lines: every later slice session loads it in one read.
2. **Write the epic body** as an index only. See the issue contract.
3. **Create the epic issue**, then the child `ready-to-spec` tickets, then the blocking edges in a second pass (issues need numbers before they can reference each other).
4. **Report** the file path, the epic number, the slice numbers, and the pickup command.

If `$asd-ste100` is available, apply Strict mode to the intent's constraints and refusals. Preserve facts, conditions, and exact values. Keep paths and commands unchanged.

### Intent file template

```markdown
---
slug: <slug>
updated: YYYY-MM-DD
epic: 0        # issue number; 0 = not yet published
---

# <Name>

## What it is
One short paragraph. No feature list; that is what slices are for.

## Who it is for
Who, and what they do today without this.

## Why now
What changed. One or two lines.

## Success
How we know it worked. Observable, not aspirational.

## Non-negotiables
What cannot be traded away. Platform, data, licence, latency, safety, taste.

## Never
Refusals. Things we will not build, will not depend on, will not promise.
Each with one line of why, so a later slice does not reopen it.

## Hard limits
The binding constraint: time, money, a platform, a dependency, one person's hours.

## Fog
Areas we can see but cannot phrase sharply yet. Not tickets. Name the area and
the question that will sharpen it. Graduate or delete as slices land.

## Slices
Index only: one line each, link to the ticket.

- [scope: <name>](<url>): <one line>

## Out of scope
Work the intent rules out. Never graduates. If it ever comes back, that is a
new intent, not a resumed one.
```

### Slice ticket template

```markdown
## Outcome
<one line: what a user can do or see when this is done>

## Boundary
- Does: <the narrow thing this slice covers>
- Does not: <the adjacent thing it deliberately leaves alone>

## Depends on
- #<N> scope: <name>

## Intent
`.ai/intent/<slug>.md` — serves **<section name>**. The intent is settled;
do not reopen it here. If this slice contradicts it, stop and say so.

## Why this slice exists
<one line: what it proves, unblocks, or de-risks>
```

Omit **Depends on** when nothing blocks the slice.

### The issue contract

Two artifacts, two jobs. The file is the source of truth. The tracker is the work queue.

| Artifact | Holds | Never holds |
|---|---|---|
| `.ai/intent/<slug>.md` | the whole intent | ticket status |
| Epic issue (`intent` label) | pointers + slice index | a copy of the intent |
| Slice issues (`ready-to-spec`) | outcome, boundary, edges | a spec, or a restatement of intent |

Do not paste the intent into the epic. A second copy drifts from the file silently, and the file wins the argument.

| Field | Epic | Slice |
|---|---|---|
| Title | `intent: <name>` | `scope: <name>` |
| Labels | `intent` | `ready-to-spec` |
| Body | index: file link, slice list, fog count | slice template |

Commands. Native sub-issue and blocking links render better in the tracker UI, but the CLI support is uneven. Use them if this repo already does; otherwise the body text is the contract, so the edges stay readable everywhere.

```bash
gh repo view --json nameWithOwner -q .nameWithOwner
gh label create intent --force
gh label create ready-to-spec --force

# epic
gh issue create --title 'intent: <name>' --label intent --body-file /tmp/epic.md

# one per slice, then edit in the "Depends on" lines once numbers exist
gh issue create --title 'scope: <name>' --label ready-to-spec --body-file /tmp/slice-<name>.md

# index the slices back onto the epic and into the intent file
gh issue edit <epic> --body-file /tmp/epic.md
```

Write the epic number into the intent file's frontmatter. A partial publish (file written, issue failed) is fine: set `epic: 0`, say so in one line, and continue.

**No `gh`, not authed, not GitHub, or no write access:** write the file, keep the slice set in the file's **Slices** section as plain text, and say so. Do not stop the pipeline over it.

### The pickup loop

This is the loop the labels make possible. Tell the user, and put it in the epic body so any agent finds it:

```bash
# an agent with no context asks what to spec next
gh issue list --label ready-to-spec --state open --json number,title,body,url

# read the linked intent before speccing anything
cat .ai/intent/<slug>.md
```

Then: one slice per `grill-to-spec` run, and it must load the intent first.

```bash
# after the spec exists, the label moves forward and never comes back
gh issue comment <N> --body 'Spec: #<spec issue> — .ai/specs/<date>-<topic>-design.md'
gh issue edit <N> --remove-label ready-to-spec
# the spec issue carries `spec` + `ready-for-agent` from here on
```

**Picking a slice:** skip any slice whose **Depends on** list still has an open issue. The remaining ones are the frontier. Take one. Parallel runs on two slices share no context, so they can answer the same intent question two ways; when that risk matters, take one at a time.

## Keeping the loop honest

- **Intent changed?** Re-read every open `ready-to-spec` ticket. Each is either still valid, needs its boundary edited, or is now out of scope. Do this before speccing any of them. Cheap now, expensive after specs exist.
- **A slice turned out too big?** Split it into two slices, with the same boundary discipline. Do not quietly raise its size and let the spec rung cope.
- **A slice turned out wrong?** Close it with a one-line reason, and move it to the intent's **Out of scope** if the reason is scope. Delete it if it was a mistake.
- **An intent question reopened in a slice session?** That is a bug in the intent, not in the slice. Fix the file, then continue.
- **Fog graduated?** Move it out of **Fog** into a ticket or into **Out of scope**. It must not live in both.

## Red flags

- Cutting slices before an explicit intent yes.
- An intent with no **Never** section, or a refusal written as a preference.
- More than 7 slices, or a slice named after a layer ("the API work") or a phase ("MVP").
- A slice with no "does not do" line.
- A slice that needs a fog item resolved before it can start, still sitting on the frontier.
- The intent pasted into the epic issue, or restated inside a slice ticket.
- A spec written during this skill, or implementation code, or a plan.
- Pre-slicing the fog into ticket-sized pieces.
- Slices ordered by ease instead of by risk.
- Accepting "scalable", "clean", "modern", or "the standard way" as a goal.
- Publishing before gate B.
- Reporting done with no file path, no epic number, or no slice numbers.

## Verification

- [ ] Phase A opened with a hypothesis line and a confidence number
- [ ] Phase A asked one question at a time, each with a guess
- [ ] At least one want-vs-should-want probe ran against a convention-signaling answer
- [ ] The intent restate covered what it is, who it is for, why now, success, non-negotiables, never, and hard limit
- [ ] The user gave an explicit yes before slicing (not "sounds good", not "ok")
- [ ] Phase B ran breadth-first before any depth
- [ ] Every slice passed all five boxes: outcome, boundary, standalone, one spec, no hidden dependency
- [ ] Slice count is 3–7, ordered by risk, with edges named
- [ ] Fog and out-of-scope items were separated, and neither became a ticket
- [ ] The user gave an explicit yes to the slice set before publishing
- [ ] `.ai/intent/<slug>.md` exists, is under ~150 lines, and every section is filled
- [ ] Epic issue is an index only, and links the file
- [ ] Every slice ticket carries outcome, boundary, and a link to the intent file
- [ ] Blocking edges are written with real issue numbers
- [ ] Every ticket is labeled `ready-to-spec`, none carries a spec or triage label
- [ ] The pickup loop is stated in the report and in the epic body
- [ ] File path, epic number, and slice numbers were all reported
- [ ] Next skill named: `grill-to-spec` on the first unblocked slice
