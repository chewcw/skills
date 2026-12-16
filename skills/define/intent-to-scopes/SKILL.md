---
name: intent-to-scopes
description: Interview the user about a vague, product-level idea. Then write one intent file and cut the idea into a small set of bounded slices, published as scope tickets at `agent:spec`. This skill is upstream of grill-to-spec, which turns one scope ticket into a spec. It also re-triages the artifacts already built from an intent that has since changed. Use it when the idea is bigger than one feature ("build me X", "what should we build first", "write the intent", "break this into scopes"). Use it when the user has a vision but no agreed boundary. Use it when the intent changed and the specs below it may be stale.
disable-model-invocation: true
compatibility: Requires work-queue on PATH or via uvx. Run with uvx --from chewcw-work-queue@latest work-queue
---

# Intent to scopes

## Defaults

Every question here names one default, marked `[default]` on one option.
Silence takes it. So does a run with no human present.
Say which default you took, and why, in one line.
A gate that decides whether work proceeds defaults to no.
A default never publishes, deletes, tags, merges, or rewrites shared history.

**Announce at start:** "I'm using the intent-to-scopes skill. Intent interview, then slices with boundaries, then an intent file and `agent:spec` tickets." When re-entered for a changed intent: "I'm using the intent-to-scopes Phase D triage. I will not rewrite specs that already have code behind them."

This is the rung above `grill-to-spec`. It settles the product, then names the pieces. It does not write a spec for any piece.

```
idea
  ├── intent.md            ← this skill        epic issue: kind:intent
  ├── scope ticket         ← this skill        agent:spec
  ├── spec                 ← spec-from-issue, or grill-to-spec then spec-to-issue   agent:plan
  └── plan                 ← writing-plans      agent:build
```

Labels, gates and the pickup loop: `work-queue docs`. This skill never writes a label by hand. It calls `work-queue`.

Run it with uvx first — no local install needed. Then run
`uvx --from chewcw-work-queue@latest work-queue --version`, and print that version in
your report:

    uvx --from chewcw-work-queue@latest work-queue docs

Commands in this skill show the bare name. Run each with the uvx prefix unless
`work-queue` is already on PATH. Install locally (`uv tool install
chewcw-work-queue@latest`) only when uvx is missing or the tool will run many times in
one job. The labels, gates and drift rules are printed by `work-queue docs`.

One artifact per rung. A rung that repeats the rung above it is a bug.

## Fit test — your first output

The argument is a subject, not an order. A slash command does not raise the rung of the request inside it.

| Shape | Tell | Rung |
|---|---|---|
| Intent | something to be, no boundary, no tool named | here, Phase A |
| Scope | one visible outcome, boundary still open | here only if it is one of 3–7 slices of a bigger intent. Otherwise `grill-to-spec` |
| Feature | "add X", design decisions unmade | `grill-to-spec` |
| Task | one file, one fix, or a tool already chosen | not an interview |

Three tells that the rung is wrong. Each ends the turn in your first message:

- The request names its own tool ("using Playwright", "with Redis"). A tool choice is a plan decision. It cannot appear in an intent.
- No product, no user, no refusal. Nothing exists to settle at intent level.
- One sentence already carries the whole job and its boundary.

```
FIT: <shape> — <one clause of evidence>
ROUTE: <skill or action>, because <one clause>
```

If the shape is ambiguous, one fit question replaces the first interview question. The question is: "Is this the whole job, or one slice of a bigger effort?" Then stop and wait.

Default: judged — intent when the idea names two or more slices, task when it names one.

| Phase | Shape | What it produces |
|---|---|---|
| A. Intent | One question at a time | A settled product statement |
| B. Slices | Breadth-first, then a round of numbered questions, each with its own body | 3–7 bounded slices, with edges |
| C. Publish | No interview | intent file from `ai-path intent` + epic issue + `agent:spec` tickets |
| D. Triage | No interview, cheapest rung first | a verdict on every artifact built against an old revision |

## When to use

- A product-level idea with no agreed shape: "a tool for X", "rewrite Y", "an agent that does Z".
- The user asks what to build first, or which part to start with.
- The user wants the intent written down before any feature work.
- A previous `grill-to-spec` run came out too big and needs splitting. Start at Phase B in that case.
- The intent changed and the specs below it may now be stale. That is Phase D.

**When NOT to use** — say the route in one line, then stop. Do not run it.

- Already one feature with a visible scope → `grill-to-spec`.
- Scope agreed and one slice picked → `grill-to-spec`.
- A plan or code is wanted → `writing-plans` if a spec exists, else `grill-to-spec`. Building now is not an option this skill offers.
- No live user. Phases A and B need answers, one at a time. Stop and report the missing answers. Do not invent intent.

## Rules that override everything

0. **This skill never writes code, a spec, or a plan. It also never runs the skill that does.** Its only writes are the intent file, stored with `ai-path put intent`, and the tracker writes in Phase C. When the request belongs at another rung, name that rung in one line, give the exact command, and stop. Naming a rung does not make it yours to run.

1. **Intent is settled before any slice is cut.** A slice inherits its boundary from the intent. Cut first and every slice argues for a different product.
2. **One editable copy, one frozen archive.** The file is the copy people edit. The epic issue holds no intent text in its body, only an index. Every revision is posted to the epic thread as its own comment, full text, and that comment is never edited again. Each copy has one writer and one lifetime, so neither can drift from the other.
3. **Every slice carries a boundary.** Outcome plus an explicit "does not do". A slice with no "does not do" hands the next rung a scope fight.
4. **3–7 slices. Coarse.** Not 27. What you cannot phrase sharply yet goes in the intent file's **Fog** section and graduates later. A big ticket list goes stale faster than it gets done.
5. **Fog is not a ticket, and out-of-scope is not fog.** Ticket when you can state the question sharply today. Fog when you can see the area but not the shape. Out of scope when the intent rules it out.
6. **Slices are capability, not layer or phase.** "Search by tag", not "the database work", not "phase 1".
7. **Facts are yours. Decisions are theirs.** Read the repo, the docs, the tracker. Never ask what you can find. Never decide what is the user's call.
8. **Two gates, both explicit.** No slices before an intent yes. No publishing before a slice-set yes. Default: no, so a missing answer holds the gate.
9. **The intent has a revision. Every artifact records it.** A direction change bumps the number. A reworded sentence does not. Stale is a comparison, never a feeling.
10. **One idea per line, air between blocks.** Nothing you write to the user is a single dense line. Each field gets its own line, and each block gets a blank line before it. No line holds two facts behind a semicolon or a comma. If a line needs a comma to carry three things, it is three lines. A restate, a question, or a slice set that reads as a wall gets skimmed. Skimmed answers are guessed answers.

## Asking So the User Can Decide

Every question here exists for one reason: the user has to make a call that is theirs, not yours. They may never have opened this repo, and they will not open it to answer you. So the question carries what the answer depends on, written for someone who has never seen the code.

A question with room for it carries these, as short blocks:

- **What changes depending on the answer.** At this rung that is the intent or a slice boundary. Without it, the question is curiosity.
- **The fact it turns on.** Something from the repo, from the intent file, or from an earlier answer. Restate it in the question, and never cite it by letter or number.
- **Each option's consequence.** At this rung, what it makes the slice set look like and what it gives up. An option with an upside and no cost is a sales pitch, not a choice.
- **Your guess, and the alternative.** A claim they can fix in three words.
- **A recommendation**, so they can answer in a word instead of writing a paragraph.

Enough to decide, no more. A question that needs two screens is either two questions or a decision you should have made and told them about. Phase A uses the short form. Phase B uses the long form, because a boundary read wrong costs a whole spec.

## Phase A — Intent, one question at a time

**Step 0. Load what is already settled.** Read the repo, existing docs, `AGENTS.md` / `CLAUDE.md`, prior `ai-path intent` files, and open issues. If an intent file already covers this idea, say so and ask whether to revise it or start a second one. Two intents for one product is usually a mistake.

Read the project glossary with `ai-path get glossary --name GLOSSARY.md`. Use its terms in the intent and slice names. Where neither `ai-path` nor `uvx` is available, use `docs/glossary/GLOSSARY.md` and say once that you fell back to it. If the glossary skill is not installed, read `docs/glossary/GLOSSARY.md` directly and continue. Do not write the glossary here.

If that intent file has `triage: open` in its frontmatter, stop. A revision landed and its downstream artifacts have not been triaged yet. Run Phase D first. Do not slice against a revision whose effects are still unresolved.

Then inspect the archive. Compare the newest revision comment on the epic with the file's `revision:` frontmatter. Equal: say nothing. File higher: revisions were bumped and never posted. Post the file as one comment for its current revision, and say in one line which numbers have no copy at all. Never edit or backfill an older comment: a renumbered archive is worse than a gap.

**Step 1. Hypothesize with a number, before asking anything.**

The fit line comes first. The fit test may have said SCOPE, FEATURE, or TASK. The user may not have answered the fit question. In either case, do not open with a hypothesis, because there is nothing here to settle at intent level. Route, or ask the fit question, and stop.

```
HYPOTHESIS: <your best read of the product, two sentences>
CONFIDENCE: ~30% — missing: <what is still unresolved>
```

Below ~70%, always append the reason. The number is a test: if you wrote 80% but cannot predict their next three reactions, it is wrong.

**Step 2. One question, with your guess attached.** Ask it in this shape, then wait. Do not stack a second question.

```markdown
Q: <one question, in plain words>

**Why I am asking**
<one line: what changes in the intent depending on the answer>

**What it turns on**
<the repo fact, or the earlier answer, restated here so the question stands alone>

**My guess**
<your hypothesis, and the cost if they pick the other one>

**If I am wrong**
<the other plausible answer, named so it can be picked>
```

When the answer is one of a few known choices, list them instead of guessing: each with what it gets them and what it costs. A choice with no cost named is not a choice.

Questions worth asking, in rough order:

- Who is this for, and what do they do today without it?
- What is the one thing it must do that nothing else does?
- What is it made of, in their head? Tools, interfaces, one app or several?
- What is the hard limit: time, money, a platform, a skill, a dependency?
- What would make you call this a failure even if it works?
- What do you refuse to build or do, even if it helps?

The last two are the valuable ones and the ones people skip. **Refusals are intent.** A product with no stated refusals has no boundary, and every later slice will argue for scope you never wanted.

**Step 3. Watch for want vs should-want.** Probe when an answer is best-practice talk, convention, or a buzzword used as a goal. Examples are "scalable", "modern", "enterprise-grade", and "properly":

> "If you didn't have to justify this to anyone, what would you actually want?"

**Step 4. Restate, then gate.**

```markdown
Here is what I now think this is.

**What it is**
<one short paragraph, no feature list>

**Who it is for**
<who, and what they do today without it>

**Why now**
<what changed>

**Success**
<how we know it worked, observable>

**Non-negotiables**
- <one item per line>
- <one item per line>

**Never**
- <refusal>
  Why: <one line, so a later slice does not reopen it>

**Hard limit**
<the binding constraint>

CONFIDENCE: ~<n>% — <what is still loose, if anything>

Yes / no / refine?
```

Do not align the fields into a column and do not squeeze two answers onto one line. The restate is the last cheap place to catch a wrong reading, and it is read once, at speed.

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

**Step 2. Write each question so it stands on its own.** A one-line question with a one-word guess is not enough at this rung. A Phase B answer decides a slice boundary, and a boundary read wrong costs a whole spec. Each question carries a body, read in this order, as short paragraphs:

````
❓ **Q3 — One migration command, or one per dialect?**

**What we already know**
- <settled fact, from the repo or from an earlier answer, restated so it needs no scrolling>

**The decision**
<the boundary question, in plain words, one sentence>

**The options**

**A. <short name>**
- Shape: <what it makes the slice set look like>
- Cost: <what that gives up>
- Slices touched: <creates, changes, or merges which slice>

**B. <short name>**
- Shape: <the other shape>
- Cost: <what that gives up>
- Slices touched: <same>

**➡️ A. <short name>**
<the reason, in words, on its own line>
**Default:** the ➡️ option, recorded as an assumption.
````

Rules for the body:

- **Intent level, not design level.** Options are different slice shapes, not implementation choices. "`BEGIN IMMEDIATE` or a retry loop" belongs in `grill-to-spec`. "One migration slice or two" belongs here.
- **Written for someone who has not opened the repo.** Every fact the answer depends on sits in the body. If they would have to read code to choose, the body is not finished.
- **Restate, never cite.** Every fact from Phase A, from the repo, or from the last turn is written out again in a clause. Letters and numbers from earlier turns are addresses into a message the reader no longer has.
- **Plain words over shorthand.** Expand the term the first time: "the refusal you gave — no second driver key" beats "refusal (c)". If the reader needs a glossary to answer, rewrite the question.
- **A plain yes accepts your recommendation.** Word it that way. Put the cost of the rejected option in the body, so the user sees what they turned down.
- **Keep a round to about six questions.** Past that, group them under short headings by branch. Past about eight, the idea is more than one effort: say so and ask which part is the real product.
- **Read it back before sending.** Cover the previous message and read each question alone. If it cannot be answered from itself, or you cannot picture the answer's effect on the slice set, it is not finished.

**Step 3. Draft candidate slices, then test each one.**

Every candidate has to pass all five:

- [ ] **One outcome**, stated as something a user can do or see.
- [ ] **A boundary**: a "does not do" line that a stranger would accept.
- [ ] **Standalone**: shippable and demoable without its blocked siblings.
- [ ] **One spec, one plan**: roughly 12 tasks or fewer once specced.
- [ ] **No hidden dependency** on an undecided fog item. If it has one, either the fog item becomes a slice, or this slice becomes blocked.

Over about 7 candidates, the idea is not one effort. Cut the destination, not the list: say so, and ask which part is the real product. The rest is still Fog or a second intent.

**Step 4. Name the edges.** For each slice, list the slices that must finish first. Order by risk, not by convenience: the slice that proves or kills the idea goes early, even if it is not the easiest. A slice that blocks nothing and is blocked by nothing is the first one.

**Step 5. Set the fog aside.** Write down what the answers pushed out of reach: the area you can see, the question you cannot phrase yet. Do not pre-slice it. One patch may become three tickets later, or none.

**Step 6. Present the set, then gate B.**

```markdown
Slices, in order. Risk first, not ease.

### 1. <name>

**Outcome**
<what a user can do or see>

**Does not do**
<the adjacent thing it deliberately leaves alone>

**Blocked by**
nothing

### 2. <name>

**Outcome**
<what a user can do or see>

**Does not do**
<the adjacent thing it deliberately leaves alone>

**Blocked by**
<slice name>

### Kept out of the slice set

**Fog**  
<number> areas, listed in the intent file, not ticketed yet.

**Out of scope**  
<what the intent rules out>

Cut it or keep it? (yes / change)
```

**Gate B.** Only a plain yes passes. If they want to add a slice, add it and re-test all five boxes. If they want a slice renamed or split, do it and re-present the set.

## Phase C — Publish

Write no implementation code, and no spec, in this phase.

1. **Write the intent file** with `ai-path put intent --name <slug>.md` using the template below. Keep the whole file under about 150 lines: every later slice session loads it in one read. A revision bump passes `--force`, because it rewrites the same name.
2. **Write the epic body** as an index only, and the revision comment as the whole file. See the issue contract.
3. **Create the epic issue.** Post revision 1 as a comment on it. Then create the child `agent:spec` tickets. Then add the blocking edges in a second pass, because issues need numbers before they can reference each other.
4. **Report** in this shape, one item per line:

```markdown
**Intent file**  
`intent/<slug>.md` (read it with `ai-path get intent --name <slug>.md`)

**Epic**  
#<n> — <title>

**Slices**  
- #<n> <name>
- #<n> <name>

**Pick up next**  
`grill-to-spec` on <slice name>, after loading the intent file.

**Partial?**  
<say so here if the file was written but the issue failed; otherwise omit this block>
```

If `$asd-ste100` is available, apply Strict mode to the intent's constraints and refusals. Preserve facts, conditions, and exact values. Keep paths and commands unchanged.

### Intent file template

```markdown
---
slug: <slug>
revision: 1    # bump on a direction change, never on a reworded sentence
updated: YYYY-MM-DD
epic: 0        # issue number; 0 = not yet published
triage: done   # open while a revision's downstream artifacts are untriaged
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

- [<name>](<url>): <one line>

## Out of scope
Work the intent rules out. Never graduates. If it ever comes back, that is a
new intent, not a resumed one.

## Revisions
Newest first. One row per revision bump. This is the index triage reads, so name
the affected slices and sections.

| Rev | Date | What changed | Why | Affected |
|-----|------|--------------|-----|----------|
| 1 | YYYY-MM-DD | intent created | — | all slices |
```

### Slice ticket template

```markdown
## Outcome
<one or two sentences: what a user can do or see when this is done>

## Boundary
- Does: <the narrow thing this slice covers>
- Does not: <the adjacent thing it deliberately leaves alone>

## Depends on
- #<N> <name>

## Intent
`intent/<slug>.md` at revision <N> — serves **<section name>**. The intent
is settled; do not reopen it here. If this slice contradicts it, stop and say
so. If the file's revision is higher than <N>, the slice may be stale: report
it and stop.

## Why this slice exists
<one line: what it proves, unblocks, or de-risks>
```

Omit **Depends on** when nothing blocks the slice.

### Revision comment template

One comment per revision, posted on the epic, never edited after that. The number stays in the first line because that line is how a reader resolves `@ revision 3`.

````markdown
## Intent revision <N> — <YYYY-MM-DD>

Why: <the Revisions row's "What changed" cell, copied verbatim>

<the whole intent file, verbatim, frontmatter included>
````

Post it from a file, not a heredoc, so the body is exactly the file:

```bash
work-queue comment --issue <epic> --body-file /tmp/revision-<N>.md
```

A snapshot, never a diff. A diff-only comment cannot be read on its own, which is the whole point of the archive. To find one: `grep -n '^## Intent revision'` over the thread.

### The issue contract

Four artifacts, four jobs. The file is the source of truth. The tracker is the work queue and the archive.

| Artifact | Holds | Never holds |
|---|---|---|
| `intent/<slug>.md` | the whole intent, as the working copy | ticket status |
| Epic issue (`intent` label) | pointer, slice index, revision comments | a copy of the intent in its body |
| Epic revision comment | one revision, frozen at posting | any later edit |
| Slice issues (`agent:spec`) | outcome, boundary, edges | a spec, or a restatement of intent |

Do not paste the intent into the epic body. That body is rewritten on every publish, so a pasted copy is replaced without a trace. The revision comments are the archive, and nothing rewrites one.

**Every artifact records the revision it was built against.** One file with many readers needs a pointer. Without one, drift is invisible until it costs a re-spec.

```
slice ticket   ## Intent section   `intent/<slug>.md` at revision 3
spec file      frontmatter         intent: <slug>@3
plan index     frontmatter         intent: <slug>@3
```

Nothing else carries a revision. No copies and no versions folder. Whether git holds the history depends on `.ai/` being committed. Where it is not committed, the epic's revision comments are the only archive. A revision nobody posted exists nowhere else.

| Field | Epic | Slice |
|---|---|---|
| Title | `<name>` | `<name>` |
| Labels | `kind:intent`, no queue label | `agent:spec` |
| Body | index: file link, fog count, revision index | slice template |
| Thread | one comment per revision, newest last | claim and verdict comments only |

Commands. Link each slice as a child of the epic with the parent flag on `work-queue link`. The command writes the edge and reads it back. The epic body keeps no slice list after the links land. With no tracker, the epic body keeps the plain-text slice list.

```bash
work-queue init          # creates kind:intent and the queue labels

# epic: a container, not a queue item, so no queue label
work-queue create --title '<name>' --body-file /tmp/epic.md --label kind:intent

# archive revision 1 in the epic thread; one comment per revision, never edited
work-queue comment --issue <epic> --body-file /tmp/revision-1.md

# one per slice, then edit in the "Depends on" lines once numbers exist
work-queue create --title '<name>' --body-file /tmp/slice-<name>.md \
  --kind kind:feature --priority priority:<value>
work-queue move --issue <N> --to agent:spec

# link each slice to the epic before the body rewrite
work-queue link --issue <slice> --parent <epic>

# index the slices back onto the epic and into the intent file
test -s /tmp/epic.md || { echo "epic file is empty, stop"; exit 1; }
work-queue edit-body --issue <epic> --body-file /tmp/epic.md
```

Link every slice before the epic body rewrite. Exit 3 on a link means the slice already sits under another parent. Report the slice number and the epic number in the publish report. Keep the slice list in the epic body when a link fails. The epic body Slices section holds one line after a clean publish: Tracked as sub-issues of this epic.

A slice is usually `kind:feature`. Use `kind:task` for a slice that is upkeep, and
`kind:bug` only when the slice exists to fix a defect the intent named.

The priority comes from the slice order the intent already fixed. An intent is an ordered set:
the slice that must land first is `priority:high`, the ones that follow are `priority:normal`, and
anything the intent marked as possibly later is `priority:low`. `priority:urgent` belongs to work
that stops everything else, which an intent cut does not normally contain.

This is a transcription, not a decision. The order was settled in Phase A. The label records it.
Write it on the same `create` call that writes the kind, because the next command moves the ticket
to `agent:spec` in the same run and no triage step ever sees it. The move to `agent:spec` refuses a slice that carries no priority.

The `move` to `agent:spec` is the gate: it refuses a ticket without `## Outcome` and `## Boundary`, applies the label, deletes any other queue label, and reads it back. Never add the label any other way — a label that quietly misses leaves the slice invisible for days.

Write the epic number into the intent file's frontmatter. A partial publish (file written, issue failed) is fine: set `epic: 0`, say so in one line, and continue.

**No `gh`, not authed, not GitHub, or no write access:** write the file and set `status: local-only`. Keep the slice set in the file's **Slices** section as plain text. Say so. Nothing enters the queue, so the epic does not exist for other skills. The contract is `work-queue docs` → No tracker.

### The pickup loop

Tell the user, and put it in the epic body so any agent finds it:

```bash
# an agent with no context asks what to spec next; blocked slices are hidden
work-queue list --stage agent:spec
work-queue claim --stage agent:spec
```

`claim` prints the ticket and takes it, so two runs cannot both spec the same slice. Then read the linked intent before speccing anything:

```bash
ai-path get intent --name <slug>.md
```

One slice per spec run. The rung above moves it with `work-queue move --to agent:plan`. This skill never touches a ticket again after handing it off.

**Picking a slice:** the frontier is whatever `list` prints. A slice whose **Depends on** still has an open issue is hidden, not merely discouraged. Parallel runs on two slices share no context, so they can answer the same intent question two ways. When that risk matters, take one at a time.

### Handing off

The next rung is a **human-started** interview, so you cannot invoke it:

> Ask the human to run `/skill:grill-to-spec` on this ticket, or leave it in the queue for `/skill:spec-from-issue` in an unattended run.

Say which one fits. A vague boundary needs the interview. A settled Outcome and Boundary is ready for the AFK path. Do not start either yourself.

## Phase D — Triage after an intent change

The intent is the top of the ladder. One real change at the top makes part of everything below it stale. The bulk fix ("update all the specs to match") is the expensive, shallow, wrong one. Triage instead: a verdict per artifact, cheapest rung first.

### 0. Read open retros first

List the names `ai-path list retros` prints. Archived files in `archive/` stay out, because list reports files at the kind root.
Read each file frontmatter `proposals:` list. A file with no frontmatter reads as all `open`.
Note any guardrail that touches this intent area from `open` and `routed` entries.
Bring one line per relevant retro into triage.
Skip `done` entries. Do not file a new ticket for a `routed` entry.
If no retro applies, say so in one line and move on.

Then run the backstop check on every `routed` entry that carries an `issue:`.
Check the ticket state first. Merged work means a merged pull request or commit closes that issue.
Closed with merged work means set the entry to `done`.
Closed with no merged work means set the entry back to `open`.
Add one line in the body naming the ticket and the close reason.
An open ticket leaves the entry `routed`.

After the check, move every file whose entries are all `done` into `archive/` in the retros directory.
Never archive a file with an `open` or `routed` entry.

### 1. Classify the change

| Kind | Test | What happens |
|---|---|---|
| Clarification | same product, sharper words | edit in place. No revision bump, no triage, nothing below moves |
| Direction change | a non-negotiable, a refusal, the success measure, or the destination moved | bump `revision`, add a Revisions row, run triage |
| Replacement | you would rewrite more than half of **What it is** or **Success** | new intent at `intent/<slug>-v2.md`. Old artifacts close as superseded. Do not graft onto the old file |

Most edits are clarifications. Re-triaging six tickets over a reworded sentence is how this workflow stops being used.

### 2. Revision row, bump, then archive

Write the row as the first row under the header and bump `revision` in the same edit. The row is the index triage reads, so it names what it touches: "affects tag search, ingest" beats "various".

Then post the bumped file to the epic thread as one comment, using the revision comment template. Do it before triage: a bump with no comment leaves the archive missing exactly the revision that made everything below it stale.

```markdown
| Rev | Date | What changed | Why | Affected |
|-----|------|--------------|-----|----------|
| <N> | <YYYY-MM-DD> | <one line> | <one line> | <slices and sections, by name> |
```

An old intent file converts its Changelog section to this table in the same edit as its next revision bump.

### 3. Freeze the frontier

Set `triage: open` in the intent frontmatter before touching anything else. From that moment no `agent:spec` ticket is picked up, and any session that loads the intent stops and says so.

The freeze covers the **ticket** frontier only. A spec or plan built against an older revision is stopped by its own revision pointer. So work already past the ticket rung is not blocked globally.

### 4. Find the stale set

Stale means: recorded revision is lower than the current revision.

```bash
ai-path get intent --name <slug>.md | sed -n '1,12p'   # revision and triage flag
rg -n "intent: <slug>@" "$(ai-path plans)"
for n in $(ai-path list specs)
do
  ai-path get specs --name "$n" | grep -q "intent: <slug>@" && echo "specs/$n"
done
work-queue search --query '"<slug>@<old revision>"' --json number,title,labels
```

An artifact may carry no pointer, because it was written before this rule or by another tool. Then fall back to the **Affected** column in the Revisions table. In an old intent file that has not converted yet, fall back to the **Affected** line in its Changelog section. Read only what it names. Nothing else.

### 5. Verdict each artifact, cheapest first

Tickets, then specs, then plans. A slice killed at ticket level never opens its spec at all.

| Artifact state | Verdict surface |
|---|---|
| closed scope ticket | leave it. History, not work |
| open `agent:spec`, not specced | still valid / boundary edit / close |
| spec gated, not planned | edit the affected sections, re-run the readiness gate, keep the issue number |
| spec at `agent:build`, not started | edit the spec, then regenerate its plan tickets |
| spec partly implemented | do not rewrite it. Add a divergence note, open a scope ticket for the remaining gap |
| merged | never rewrite. Note the divergence on the spec |

Exactly four verdicts, each ending in one action:

- **Still valid** → bump the recorded revision. Touch nothing else.
- **Boundary shifted** → edit outcome, boundary, or out-of-scope, then bump the revision.
- **Superseded** → close with one line and a link to what replaced it.
- **Out of scope now** → close, and add the one line of reason to the intent's **Out of scope**.

### 6. Record and unfreeze

Post one comment on the epic issue with the whole table, then set `triage: done`. One row per artifact, one verdict per row, and nothing packed behind a semicolon.

```
| Artifact | Was | Verdict | Why |
|---|---|---|---|
| scope: Tag search (#41) | @2 | boundary edit | tag matching is now fuzzy-only |
| spec: Bulk import (#52) | @2 | superseded | import merged into ingest |
```

Below the table, one block per artifact that changed, so the reason is readable without parsing a cell:

```
**scope: Tag search (#41)** — boundary edit
Tag matching is now fuzzy-only, so the outcome line drops exact-match wording. Revision bumped to @3.

**spec: Bulk import (#52)** — superseded
Import merged into ingest. Closed; nothing carries over.
```

One comment, no new label. Any later agent reads it in ten seconds and knows what moved.

### Rules that keep triage cheap

- **Never rewrite a spec that has code behind it.** A spec is the decision record at its revision. Divergence gets a note and a new scope ticket, never a retrofit. Retrofitting destroys the audit trail and teaches the next agent that specs are fiction.
- **An intent change does not mean re-grill everything.** Re-grill only the affected slices, and skip Phase A for what the intent already settles.
- **Unfreeze the ticket rung as soon as the tickets are done.** Specs and plans gate themselves by their own pointers. So they do not have to hold the frontier.

## Keeping the loop honest

- **Intent changed?** That is Phase D. Classify, freeze, verdict, record. Do not re-read every open ticket by hand and hope you catch them all.
- **A slice turned out too big?** Split it into two slices, with the same boundary discipline. Do not quietly raise its size and let the spec rung cope.
- **A slice turned out wrong?** Close it with a one-line reason. Move it to the intent's **Out of scope** if the reason is scope. Delete it if it was a mistake.
- **An intent question reopened in a slice session?** That is a bug in the intent, not in the slice. Fix the file, then continue.
- **Fog graduated?** Move it out of **Fog** into a ticket or into **Out of scope**. It must not live in both.

## Red flags

- Cutting slices before an explicit intent yes.
- Wrote code, a spec, or a plan — or ran another skill — after naming a different rung.
- Started Phase A with no FIT line, or with no answer to the fit question.
- Treated the slash-command argument as an order that overrides the phase order.
- An intent with no **Never** section, or a refusal written as a preference.
- More than 7 slices, or a slice named after a layer ("the API work") or a phase ("MVP").
- A slice with no "does not do" line.
- A slice ticket created with a kind and no priority.
- A slice that needs a fog item resolved before it can start, still sitting on the frontier.
- The intent pasted into the epic body, or restated inside a slice ticket.
- A revision bumped with no comment on the epic, or an older comment edited to match a newer file.
- A spec written during this skill, or implementation code, or a plan.
- Pre-slicing the fog into ticket-sized pieces.
- Phase B questions sent as bare one-liners with a one-word guess, so the user has to rebuild the context to answer.
- A question whose answer depends on a fact the user would have to open the repo to find.
- An option with no consequence, or one that names its upside and hides its cost.
- A question citing a letter, number, or answer from an earlier turn instead of restating it: "refusal (c)", "as above", "Q2's answer".
- Two facts packed into one line, or a field list aligned into a column that has to be read as a grid.
- A restate, a slice set, or a report sent as one wall of text and skimmable only by rereading.
- Slices ordered by ease instead of by risk.
- Accepting "scalable", "clean", "modern", or "the standard way" as a goal.
- Publishing before gate B.
- An intent edit with no Revisions row, or a revision bumped for a reworded sentence.
- Triaging by editing specs in bulk instead of judging artifacts one at a time.
- Rewriting a spec to match code that already exists.
- Slicing, speccing, or planning while `triage: open` is set.
- Reporting done with no file path, no epic number, or no slice numbers.

## Verification

- [ ] A FIT line (or an answer to the fit question) opened the run, before any tool call that writes
- [ ] A shape other than Intent was routed in one line and the turn ended there
- [ ] Phase A opened with a hypothesis line and a confidence number
- [ ] Phase A asked one question at a time, each with a guess
- [ ] Every question carried what its answer depends on, written for someone who has never seen the repo, and fit on one screen
- [ ] At least one want-vs-should-want probe ran against a convention-signaling answer
- [ ] The intent restate covered what it is, who it is for, why now, success, non-negotiables, never, and hard limit
- [ ] The user gave an explicit yes before slicing (not "sounds good", not "ok")
- [ ] Phase B ran breadth-first before any depth
- [ ] Every Phase B question carried a body. It had what we already know, the decision, the options with costs, and the effect on the slice set
- [ ] No question pointed outside its own message. Every prior fact was restated in a clause
- [ ] Each question, read alone, could be answered by someone who missed the earlier turns
- [ ] Every block sent to the user used one idea per line, blank lines between blocks, and no column-aligned field list
- [ ] Every slice passed all five boxes: outcome, boundary, standalone, one spec, no hidden dependency
- [ ] Slice count is 3–7, ordered by risk, with edges named
- [ ] Fog and out-of-scope items were separated, and neither became a ticket
- [ ] The user gave an explicit yes to the slice set before publishing
- [ ] `ai-path get intent --name <slug>.md` prints the file, which is under ~150 lines and filled in every section
- [ ] Epic issue is an index only, links the file, and carries one comment per revision
- [ ] The newest revision comment matches the file's `revision:` frontmatter
- [ ] Every slice ticket carries outcome, boundary, and a link to the intent file
- [ ] Blocking edges are written with real issue numbers
- [ ] Every slice ticket carries one `kind:` label, set before its move to `agent:spec`
- [ ] Every slice ticket carries one `priority:` label, written on its `create` call
- [ ] Every ticket is at `agent:spec`, and the epic carries `kind:intent` with no queue label
- [ ] The pickup loop is stated in the report and in the epic body
- [ ] File path, epic number, and slice numbers were all reported
- [ ] Next skill named: `grill-to-spec` on the first unblocked slice

### Phase D only

- [ ] The change was classified as clarification, direction change, or replacement, and the user agreed
- [ ] A direction change bumped `revision` and added a Revisions row naming the affected slices. The new revision was posted as one comment on the epic
- [ ] `triage: open` was set before any artifact was touched
- [ ] The stale set came from revision pointers or the Revisions table Affected column or an old file's Changelog section, not from guesswork
- [ ] Tickets were verdicted before specs, and specs before plans
- [ ] Every artifact got one of the four verdicts, and its action was taken
- [ ] No spec with code behind it was rewritten. Divergence was noted instead
- [ ] Every out-of-scope verdict added its reason to the intent's **Out of scope**
- [ ] The verdict table is posted as one comment on the epic issue. A readable block sits under it for every artifact that changed
- [ ] `triage: done` is set and the frontier is unfrozen

## Next skill

- `grill-to-spec` - pass the first unblocked slice name and the intent file.
