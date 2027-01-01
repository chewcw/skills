---
name: intent-to-scopes
description: Take any input shape — an epic, an idea, an intent, a requirement, a feature, a doc, a plan, or a casual ask. Name the source shape, then prove the work is too big for one spec and one plan with a three-count fit verdict. Interview only a vague input. Write an intent file only for a vague input with no source doc. Split by capability into pieces that are linkable, blockable, and plannable alone, with no count cap. Publish one `kind:epic` parent and one `agent:spec` ticket per bounded piece. Use it when the work is bigger than one feature and needs slicing before any spec.
disable-model-invocation: true
compatibility: Requires work-queue and artefact and skill-msg and ai-path via uvx. Run with uvx --from chewcw-work-queue@latest work-queue && uvx --from chewcw-artefact@latest artefact && uvx --from chewcw-skill-msg@latest skill-msg && uvx --from chewcw-ai-path@latest ai-path
---

# Intent to scopes

Message blocks use `skill-msg render <type>` (`render <type> --help` gives values). Run it with `uvx --from chewcw-skill-msg@latest skill-msg render <type>`. If that run fails, stop and report. A rendered block is chat text to print in the reply.

## Defaults

Every question names one default, marked `[default]` on one option.
Silence takes it. So does a run with no human present.
Say which default you took, and why, in one line.
Vague non-boundary replies take guesses. The repo answers facts. With no live user, vague runs stop and report missing answers. Invent no intent.
A gate that decides whether work proceeds defaults to no.
A default never publishes, removes, tags, merges, or rewrites shared history.

**Announce at start:** "I'm using the intent-to-scopes skill: intake, fit verdict, then bounded slices as agent:spec tickets."
When re-entered for a changed intent: "I'm using the intent-to-scopes Phase D triage. I will not rewrite specs with code behind them."

This is the rung above `grill-to-spec`. It settles the product, then names the pieces.

```
idea
  ├── intent.md            ← this skill        epic issue: kind:epic
  ├── scope ticket         ← this skill        agent:spec
  ├── spec                 ← spec-from-issue, or grill-to-spec then spec-to-issue   human:approve
  ├── approve-spec   agent:plan
  └── plan                 ← writing-plans      agent:build
```

Labels, gates and the pickup loop: `uvx --from chewcw-work-queue@latest work-queue docs`. This skill never writes a label. It calls `work-queue`.

Run `uvx --from chewcw-work-queue@latest work-queue --version`, and include that version in your report.

One artefact per rung.

## Step 1 — Intake, name the source shape

Name the source shape and origin in one line: `SOURCE: <shape> — <path, URL, or issue number>`.
`FIT VERDICT:` never appears here.
Shapes include an epic, idea, intent, requirement, feature, doc, plan, casual ask, or oversize work package.
Find facts in the repo, doc, and tracker first.
Classify the input as vague or settled. A doc, spec, intent, or plan that already names the outcome and boundary is settled.
Live users can also call it settled.
Vague inputs get the Phase A interview in order.
A settled doc input skips the interview. An oversize work package source skips the Phase A interview.
Settled inputs get gap questions about missing boundary facts only.
With no live user, a settled run records gaps as fog. Vague runs stop and report missing answers.
A feature-shaped input names one outcome and boundary. Give the fit verdict at intake. Do not interview first.

## Step 2 — Fit verdict, three counts

The fit verdict comes first and can route the run out. Cut no slice before it.
Vague runs give it after the Phase A intent yes. Settled runs give it after intake.
The exact line is: `FIT VERDICT: <source> — outcomes <n>, size <n> tasks or <n> decision clusters, bounded <n> pieces`.
The verdict line cites all three counts. A verdict with no count fails.
Count one counts independent demoable outcomes. Oversize needs at least two.
Count two is size past one plan. Oversize needs a task count past 12, or more than one spec-level decision cluster.
Count three is the pieces bounded today. Oversize needs at least two.
A failed count routes out in one line: no ticket, stop.
One outcome goes to `grill-to-spec`. Ready spec goes to `writing-plans`. System concept across releases goes to `project-roadmap`.
An already split epic or sealed plan is adopted as it stands. Keep its children and edges. Create no duplicates.
When a named tool forces the route, say `A named tool is a plan decision, not an intent decision.` in the route line.

## When to use

- A previous `grill-to-spec` run came out too big. Start at Phase B then.
- Epic that needs slicing.
- Product-level idea with no agreed shape.
- The user wants the intent written before any feature work.
- Requirement bigger than one feature.
- Feature too big for one spec.
- Doc naming bigger work.
- Plan needing bounded pieces.
- Casual ask about what to build first.
- The source changed and its pieces may be stale. That is the Phase D re-verdict.
- An oversize pack work package that failed the fit test.

**When NOT to use** — say the route in one line, then stop. Do not run it.

- Already one feature with a scope → `grill-to-spec`.
- Scope agreed and one slice picked → `grill-to-spec`.
- A plan or code is wanted → `writing-plans` if a spec exists, else `grill-to-spec`.
- Ready spec → `writing-plans`.
- System concept → `project-roadmap`.
- No live user on a vague run. Phase A asks one question at a time and Phase B one message per round. Stop and report missing answers. Do not invent intent.

## Rules that override everything

0. **This skill never writes code, a spec, or a plan. It never runs the skill that does.** Its only writes are the intent file, stored with `uvx --from chewcw-ai-path@latest ai-path put intent`, and the tracker writes in Phase C. When the request belongs at another rung, name that rung in one line, give the exact command, and stop. Naming a rung does not make it yours to run.

1. **Intake and fit verdict precede any slice.** Only vague runs need an intent yes first.
2. **One editable copy, one frozen archive.** On an intent-sourced run, one editable copy holds the intent file people edit. On a doc-sourced run, the parent issue is the split record and links the source path or URL in its body index. The epic issue holds only an index, never intent text. Every revision is posted to the epic thread as a full-text comment, never edited again. Each copy has one writer and lifetime. Neither drifts.
3. **Every slice carries a boundary.** Outcome plus an explicit "does not do". A slice with no "does not do" hands the next rung a scope fight.
4. **Count is a result, not a quota.** Publish every piece bounded today. Put pieces not bounded today in fog. A ticket list goes stale faster than it gets done.
5. **Fog is not a ticket, and out-of-scope is not fog.** Ticket when you can state the question sharply today. Fog when you can see the area but not the shape. Out of scope when the intent rules it out. Fog areas hold no ticket.
6. **Slices are capability, not layer or phase.** "Search by tag", not "the database work", not "phase 1".
7. **Facts are yours. Decisions are theirs.** Read the repo, the docs, the tracker. Never ask what you can find. Never decide what is the user's call.
8. **Explicit gates.** Gate A binds only vague runs. No publishing before a slice-set yes. Missing answers hold gates by default.
9. **The intent has a revision. Every artifact records it.** Specs and plans carry an intent: pointer only when one exists. Direction changes bump the number. Rewording does not. Stale is a comparison, never a feeling.
10. **One idea per line, air between blocks.** Nothing to the user is one dense line. Each field gets its line. Each block gets a blank line before it. Three things on one line need three lines. Skimmed answers are guessed answers.
11. **Conditional intent file.** Write it only for a vague input with no source doc.

## Asking So the User Can Decide

The user makes their own call. The question carries what the answer depends on, written for someone who never saw the code.

A question with room for it carries these, as blocks:

- **What changes depending on the answer.** At this rung that is the intent or a slice boundary.
- **The fact it turns on.** Something from the repo, from the intent file, or from an earlier answer. Restate it in the question. Never cite it by letter or number.
- **Each option's consequence.** At this rung, its effect on the slice set and what it gives up. An option with an upside and no cost is a sales pitch, not a choice.
- **Your guess, and the alternative.**
- **A recommendation.**

A question needing two screens is two questions, or a decision you should have made and told them about.

## Phase A — Intent, one question at a time

**Step 0. Load what is settled.** Read Step 1's source, then repo, docs, `AGENTS.md` / `CLAUDE.md`, and open issues. If an intent file covers this idea, say so and ask whether to revise it or start a second one.

Read project glossary with `uvx --from chewcw-ai-path@latest ai-path get glossary --name GLOSSARY.md`. Use its terms in intent and slice names. If the glossary skill is not installed, read `docs/glossary/GLOSSARY.md` and continue. Do not write the glossary.

If that intent file has `triage: open` in its frontmatter, stop. Run Phase D first. Do not slice against a revision whose effects are still unresolved.

Then inspect the archive. The newest revision comment sits last in the thread. Read its revision from the first row of its Revisions table. Compare that number with the file's `revision:` frontmatter. Equal: say nothing. File higher: revisions were bumped and never posted. Post the file as one comment for its current revision, and say in one line which numbers have no copy. Never edit or backfill an older comment.

With no intent file, skip this step.

**Step 1. Hypothesize with a number, before asking anything.**

A settled run may hold its fit verdict from intake. A vague run opens Phase A with the hypothesis/confidence lines. Its fit verdict follows the intent yes.

```
HYPOTHESIS: <your best read of the product, two sentences>
CONFIDENCE: ~30% — missing: <what is still unresolved>
```

Below ~70%, append the reason. If you wrote 80% but cannot predict their next three reactions, it is wrong.

**Step 2. One question, with your guess attached.** Ask it in this shape, then wait. Do not stack a second question.

```markdown
Q: <one question, in plain words>

**Why I am asking**
<one line: what changes in the intent depending on the answer>

**What it turns on**
<the repo fact, or the earlier answer, restated so the question stands alone>

**My guess**
<your hypothesis, and the cost if they pick the other one>

**If I am wrong**
<the other plausible answer, named so it can be picked>
```

When the answer is one of a few known choices, list them instead of guessing: each with what it gets them and what it costs.
Delegation is not an answer. Offer two concrete options with costs. Ask which one.

Questions worth asking, in rough order:

- Who is this for, and what do they do today without it?
- What is the one thing it must do that nothing else does?
- What is it made of, in their head? Tools, interfaces, one app or several?
- What is the hard limit: time, money, a platform, a skill, a dependency?
- What would make you call this a failure even if it works?
- What do you refuse to build or do, even if it helps?

The last two are the valuable ones and the ones people skip. **Refusals are intent.** A product with no stated refusals has no boundary, and every later slice will argue for scope you never wanted.

**Step 3. Watch for want vs should-want.** Probe when an answer is best-practice talk, convention, or a buzzword as a goal. Examples: "scalable", "modern", "enterprise-grade", "properly":

> "If you didn't have to justify this to anyone, what would you want?"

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

Do not align the fields into a column and do not squeeze two answers onto one line.

**Gate A.** Only a plain yes passes. Treat these as not-yes and re-ask with two concrete options:

- "Whatever you think is best" → they are delegating, so they are not settled either.
- "Sounds good" → ask "anything you would change?"
- "Sure, let's go" → often a polite exit.
- "ok" after a vague restate → restate concretely and ask again.

Loop until an explicit yes. Do not cut slices on a maybe.

## Phase B — Slices, coarse and bounded

**Step 1. A breadth-first pass.** One round of numbered questions on the space, not depth on one thread. Find seams. Do not design each piece. Useful branches:

- The first outcome a user could see. What is the smallest thing that proves the idea?
- What in the idea is riskiest, most unsure, or least understood?
- What parts are separable: separate users, data, or entry points?
- What must exist before anything else can work?
- Which parts are you unsure you want? (These go to Fog, not to tickets.)

**Step 2. Write each question so it stands on its own.** A one-line question with a one-word guess is not enough. A Phase B answer decides a slice boundary. A boundary read wrong costs a whole spec. Each question carries a body, read in this order, as paragraphs:

Render each Phase B question in the reply with `uvx --from chewcw-skill-msg@latest skill-msg render intent-to-scopes-design-question`.

Put every block of the round in one human-visible chat message, in template order. Paste each block into that reply. Tool output alone is not delivery. With no live user, put the message in the report. Past one readable message, continue in consecutive turns.

Skip a Phase B question when an Accepted ADR, intent file, spec text, or code precedent settles it. Record the pick as an assumption. State: `Took <pick> because <evidence>. Reply <other option> to change it.` With no live user, report it. Keep asking when two options stand, reversal costs a lot, or choice is a product preference.

Rules for the body:

- **Intent level, not design level.** Options are slice shapes, not implementation choices. "`BEGIN IMMEDIATE` or a retry loop" belongs in `grill-to-spec`. "One migration slice or two" belongs here.
- **Written for someone who has not opened the repo.** Every deciding fact sits in the body. If they must read code to choose, rewrite it.
- **Restate, never cite.** Write every fact from Phase A, the repo, or the last turn in a clause. Letters and numbers from earlier turns address a message the reader no longer has.
- **Plain words over shorthand.** Expand terms first time. "the refusal you gave — no second driver key" beats "refusal (c)". If a glossary is needed to answer, rewrite.
- **A plain yes accepts your recommendation.** Word it that way. State the rejected option cost in the body, so the user sees what they turned down.
- A vague or silent reply takes the guess on non-boundary questions. Say the guess and why in one line. Silence never settles a boundary. Boundary picks stay explicit.
- **Keep a round to about six questions.** Past that, group by branch under headings. Past about eight, say the idea is more than one effort and ask which part is the product.
- Cover the previous message and read each question alone. Unanswerable from itself means unfinished.

**Step 3. Draft candidate slices, then test each one.**

Every candidate has to pass all five:

- [ ] **One outcome**, stated as something a user can do or see.
- [ ] **A boundary**: a "does not do" line that a stranger would accept.
- [ ] **Standalone**: shippable and demoable without its blocked siblings.
- [ ] **One spec, one plan**: roughly 12 tasks or fewer once specced.
- [ ] **No hidden dependency** on an undecided fog item. If it has one, either the fog item becomes a slice, or this slice becomes blocked.

Pieces not bounded today go to fog, not to tickets. The set may hold more than seven pieces when every piece passes all five boxes.

**Step 4. Name the edges.** List blockers for each slice. Order by risk, not convenience. The slice that proves or kills the idea goes early. A slice that blocks nothing and is blocked by nothing is the first one.

**Step 5. Set the fog aside.** Write areas you can see but cannot phrase. Do not pre-slice them. Hold fog on the parent record. An intent-sourced run lists fog in the intent file.

**Step 6. Draft the set, then gate B.**

On an intent-sourced run, write the intent file draft with `uvx --from chewcw-ai-path@latest ai-path put intent --name <slug>.md` before Gate B, without slice-set ask. A doc-sourced run writes no intent file. A doc-sourced run holds the slice set and source link as the draft on the parent record. State it first: `Took draft before slice-set ask because Step 6 writes the draft before Gate B. Reply slice-set ask first to change it.` The report carries this took line.

Render the slice set in the reply with `uvx --from chewcw-skill-msg@latest skill-msg render intent-to-scopes-slice-set`. Pass source and fit on every run. Gate B is the publish ask.

**Gate B.** Only a plain yes passes. On an add, rename, or split request, update the draft, re-test five boxes, and re-present the set.

## Phase C — Publish

Write no implementation code and no spec. Phase C resumes the draft.

1. On an intent-sourced run, **resume the draft intent file** from Step 6. Update it in place with `uvx --from chewcw-ai-path@latest ai-path put intent --name <slug>.md`. Never a second copy. A doc-sourced run renders only the intent-epic and slice shapes. Render the shapes first: `uvx --from chewcw-artefact@latest artefact format --kind intent --target file` (intent), `uvx --from chewcw-artefact@latest artefact format --kind intent-epic --target issue` (epic body), `uvx --from chewcw-artefact@latest artefact format --kind slice --target issue` (each slice). The file carries an `updated` field and Hard limits. Each slice states Why this slice exists. Keep it under about 150 lines. A revision bump passes `--force`.
2. **Write the epic body** as an index only. See the issue contract.
3. Create one parent with `kind:epic` and no queue label. **Create the epic issue.** Post revision 1 as a comment on it with the pipeline in the Revision comment section. Then create the child `agent:spec` tickets. Add the blocking edges in a second pass after every slice issue exists.
Run the pass after the parent links land and before the publish report. An oversize work package source follows `references/oversize-source.md` for parent adoption. It creates no new epic when adoption holds.
For each edge from Phase B, link the blocked slice to its blocker.
Then rewrite the slice body file with the real issue numbers.
The Depends on section names each blocker by number and name.
Then write that body back to the blocked slice issue.
A slice with no blocker keeps no Depends on section.
Remove the placeholder Depends on section from its body file before create.
A failed link or a failed body write sets the partial line.
The partial line names the missing edge.
The report does not claim the split is complete.
4. **Report** in this shape, one item per line:

Render the report in the reply with `uvx --from chewcw-skill-msg@latest skill-msg render intent-to-scopes-publish-report`. Pass source and fit on every run. Pass slug as a full intent-file line on an intent-sourced run. Pass slug as none — doc-sourced run when no intent file exists. Pass epic_number, epic_title, slices once per slice, next_slice, and partial when the split was written but a child issue failed.
Each slice line ends with a blocked-by clause.
A blocked line names the blocker issue number and name.
An unblocked line ends with `blocked by nothing`.

If `$asd-ste100` is available, apply Strict mode to the intent constraints and refusals. Preserve facts, conditions, values, paths, and commands.

### Revision comment

This section binds only when an intent file exists. One comment per revision, posted on the epic, never edited after that.

The tool builds the body. Nothing posts until the render succeeds:

```bash
uvx --from chewcw-artefact@latest artefact format --kind intent --target issue --from-file <intent-file> > /tmp/revision-<N>.md
uvx --from chewcw-work-queue@latest work-queue comment --issue <epic> --body-file /tmp/revision-<N>.md
```

If the render exits non-zero, it prints findings and nothing posts. Never assemble the comment by hand.

A snapshot, never a diff.

A doc-sourced run posts each published split as one comment on the parent. That comment is the source record on the parent for later re-verdicts. Never edit a posted split comment.

### The issue contract

On an intent-sourced run, the file is the source of truth. On a doc-sourced run, the parent issue is the record.

| Artifact | Holds | Never holds |
|---|---|---|
| `intent/<slug>.md` (intent-sourced only) | the whole intent | ticket status |
| Epic issue (`kind:epic`) | pointer, slice index, revision comments | a copy of the intent in its body |
| Epic revision comment | one revision, frozen at posting | any later edit |
| Slice issues (`agent:spec`) | outcome, boundary, edges | a spec, or a restatement of intent |

Do not paste the intent into the epic body.

**Every artifact records its source record.** An intent-sourced artifact records the intent revision. A doc-sourced artifact records the parent split comment.

```
slice ticket   ## Intent section   `intent/<slug>.md` at revision 3 (intent-sourced)
spec file      frontmatter         intent: <slug>@3
plan index     frontmatter         intent: <slug>@3
doc-sourced ticket  ## Source record  parent split comment
```

Nothing else carries a revision. Keep no copies and no versions folder.

| Field | Epic | Slice |
|---|---|---|
| Title | `<name>` | `<name>` |
| Labels | `kind:epic`, no queue label | `agent:spec` |
| Body | index: source link or file link, fog count, slice index | slice template |
| Thread | one comment per revision, newest last | claim and verdict comments only |

Commands. Link each slice as a child of the epic with the parent flag on `uvx --from chewcw-work-queue@latest work-queue link`. After links land, the epic body keeps no slice list. With no tracker, it keeps the plain-text list.

```bash
uvx --from chewcw-work-queue@latest work-queue init          # creates kind:epic and the queue labels

# epic: no queue label
uvx --from chewcw-work-queue@latest work-queue create --title '<name>' --body-file /tmp/epic.md --label kind:epic

# archive revision 1 in the epic thread
uvx --from chewcw-artefact@latest artefact format --kind intent --target issue --from-file <intent-file> > /tmp/revision-1.md
uvx --from chewcw-work-queue@latest work-queue comment --issue <epic> --body-file /tmp/revision-1.md

uvx --from chewcw-work-queue@latest work-queue create --title '<name>' --body-file /tmp/slice-<name>.md \
  --kind kind:feature --priority priority:<value>
uvx --from chewcw-work-queue@latest work-queue move --issue <N> --to agent:spec

# link each slice to the epic
uvx --from chewcw-work-queue@latest work-queue link --issue <slice> --parent <epic>
# second pass after parent links land, one link line per edge
uvx --from chewcw-work-queue@latest work-queue link --issue <blocked> --blocked-by <blocker>
uvx --from chewcw-work-queue@latest work-queue edit-body --issue <blocked> --body-file /tmp/slice-<name>.md

# index the slices
test -s /tmp/epic.md || { echo "epic file is empty, stop"; exit 1; }
uvx --from chewcw-work-queue@latest work-queue edit-body --issue <epic> --body-file /tmp/epic.md
```

Link every slice first. Exit 3 means the slice sits under another parent. Fill Slices links from `work-queue url --issue <slice>`. Include each slice number and URL in the publish report. On link failure, keep the slice list in the epic body. After publish, its Slices section holds one line: Tracked as sub-issues of this epic.

A slice is usually `kind:feature`. Use `kind:task` for upkeep. Use `kind:bug` only for a defect the intent named.

Priority follows the order the intent fixed. First slice gets `priority:high`. Later slices get `priority:normal`. Anything marked possibly later gets `priority:low`. Save `priority:urgent` for work that stops everything.

Write priority on the same `create` call as kind. The next command moves to `agent:spec`. The move refuses a slice with no priority.

The `move` to `agent:spec` is the gate. It refuses a ticket without `## Outcome` and `## Boundary`. It applies the label, removes other queue labels, and reads it back. Never add the label any other way.

On an intent-sourced run, write the epic number into the intent frontmatter. A partial publish is fine when the split was written but an issue failed. Set `epic: 0`, say so in one line, and continue.

**No `gh`, not authed, not GitHub, or no write access:** write the file with `status: local-only`. Keep slices as plain text in its **Slices** section. Say so. Nothing enters the queue. No epic exists for other skills. Contract: `uvx --from chewcw-work-queue@latest work-queue docs` → No tracker.

### The pickup loop

Tell the user, and put it in the epic body:

```bash
# blocked slices are hidden
uvx --from chewcw-work-queue@latest work-queue list --stage agent:spec
uvx --from chewcw-work-queue@latest work-queue claim --stage agent:spec
```

`claim` prints the ticket and takes it. Read the linked intent file first when one exists. A doc-sourced run reads the source link on the parent instead:

```bash
uvx --from chewcw-ai-path@latest ai-path get intent --name <slug>.md
```

One slice per spec run. Publishing lands it at `human:approve`. `approve-spec` moves it to `agent:plan`. This skill never touches a ticket after handoff.

**Picking a slice:** the frontier is whatever `list` prints. A slice with an open dependency is hidden. Parallel runs can answer one intent question two ways. Take one slice at a time then.

### Handing off

The next rung is a **human-started** interview, so you cannot invoke it:

> Ask the human to run `/skill:grill-to-spec` on this ticket, or leave it in the queue for `/skill:spec-from-issue` in an unattended run.

Say which fits. A vague boundary needs the interview. A settled Outcome and Boundary suits AFK.

## Phase D — Triage after an intent change

The intent is the top of the ladder. One change there makes work below it stale. Triage per artifact, cheapest rung first.

### 0. Read open retros first

List the names `uvx --from chewcw-ai-path@latest ai-path list retros` prints. Archived files in `archive/` stay out.
Read each file frontmatter `proposals:` list. A file with no frontmatter reads as all `open`.
Note any guardrail for this intent area from `open` and `routed` entries.
Bring one line per relevant retro into triage.
Skip `done` entries. Do not file a new ticket for a `routed` entry.
If none applies, say so once.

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

### 2. Revision row, bump, then archive

Write the row as the first row under the header and bump `revision` in the same edit. Run `uvx --from chewcw-artefact@latest artefact format --kind intent --write <intent-file>` and `uvx --from chewcw-artefact@latest artefact format --kind intent --check <intent-file>` before you post the revision comment. Name what it touches: "affects tag search, ingest" beats "various".

Post the bumped file to the epic thread as one comment, using the pipeline in the Revision comment section. Do it before triage.

```markdown
| Rev | Date | What changed | Why | Affected |
|-----|------|--------------|-----|----------|
| <N> | <YYYY-MM-DD> | <one line> | <one line> | <slices and sections, by name> |
```

An old intent file converts its Changelog section to this table in the same edit as its next revision bump.

### 3. Freeze the frontier

Set `triage: open` in the intent frontmatter before touching anything else. From that moment no `agent:spec` ticket is picked up, and any session that loads the intent stops and says so.

The freeze covers the **ticket** frontier only. A spec or plan built against an older revision is stopped by its revision pointer. Work past the ticket rung is not blocked globally.

### 4. Find the stale set

Stale means: recorded revision is lower than the current revision.

```bash
uvx --from chewcw-ai-path@latest ai-path get intent --name <slug>.md | sed -n '1,12p'   # revision and triage flag
rg -n "intent: <slug>@" "$(uvx --from chewcw-ai-path@latest ai-path plans)"
for n in $(uvx --from chewcw-ai-path@latest ai-path list specs)
do
  uvx --from chewcw-ai-path@latest ai-path get specs --name "$n" | grep -q "intent: <slug>@" && echo "specs/$n"
done
uvx --from chewcw-work-queue@latest work-queue search --query '"<slug>@<old revision>"' --json number,title,labels
```

An artifact may carry no pointer. Then fall back to the **Affected** column in the Revisions table. In an old intent file that has not converted yet, fall back to the **Affected** line in its Changelog section. Read only what it names.

### 5. Verdict each artifact, cheapest first

Tickets, then specs, then plans. A slice killed at ticket level never opens its spec.

| Artifact state | Verdict surface |
|---|---|
| closed scope ticket | leave it. History, not work |
| open `agent:spec`, not specced | still valid / boundary edit / close |
| spec gated, not planned | edit the affected sections, re-run the readiness gate, keep the issue number |
| spec at `agent:build`, not started | edit the spec, then regenerate its plan tickets |
| spec partly implemented | do not rewrite it. Add a divergence note, open a scope ticket for the remaining gap |
| merged | never rewrite. Note the divergence on the spec |

Four verdicts, each ending in one action:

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

Below the table, one block per artifact that changed:

```
**scope: Tag search (#41)** — boundary edit
Tag matching is now fuzzy-only, so the outcome line drops exact-match wording. Revision bumped to @3.

**spec: Bulk import (#52)** — superseded
Import merged into ingest. Closed; nothing carries over.
```

One comment, no new label.

### Doc-sourced re-verdict

A doc-sourced change re-runs the verdict per piece. Give one verdict per piece, cheapest rung first.

Verdict against the source record on the parent. Newest split comment wins.

Post the verdict table as a comment on the parent. One row per affected piece. One action per row.

Never rewrite a spec with code behind it. Shifted takes one action: note divergence, open gap ticket.

### Rules that keep triage cheap

- **Never rewrite a spec with code behind it.** A spec is the decision record at its revision. Divergence gets a note and a new scope ticket, never a retrofit.
- **An intent change does not mean re-grill everything.** Re-grill only the affected slices, and skip Phase A for what the intent settles.
- **Unfreeze the ticket rung as soon as the tickets are done.** Specs and plans gate themselves by their pointers. They do not have to hold the frontier.

## Keeping the loop honest

- **Source changed?** Re-run the verdict per piece, cheapest rung first.
- **A slice turned out too big?** Split it in two. Do not raise its size for the spec rung.
- **A slice turned out wrong?** Close it with a one-line reason. Scope reasons go to **Out of scope**. Mistakes get removed.
- **An intent question reopened in a slice session?** That is a bug in the intent, not in the slice. Fix the file, then continue.
- **Fog graduated?** Move it to a ticket or **Out of scope**. Never both.

## Red flags

- Cutting slices before the fit verdict.
- Wrote code, a spec, or a plan — or ran another skill — after naming a different rung.
- Started a vague Phase A with no hypothesis line.
- Treated the slash-command argument as an order that overrides the phase order.
- An intent with no **Never** section, or a refusal written as a preference.
- A piece with no outcome, no boundary, or no standalone demo.
- A slice with no "does not do" line.
- A slice ticket created with a kind and no priority.
- A slice that needs a fog item resolved before it can start, still sitting on the frontier.
- The intent pasted into the epic body, or restated inside a slice ticket.
- A revision bumped with no comment on the epic, or an older comment edited to match a newer file.
- A spec written during this skill, or implementation code, or a plan.
- Pre-slicing the fog into ticket-sized pieces.
- Phase B questions sent as one-liners with a one-word guess, so the user has to rebuild the context to answer.
- A question whose answer depends on a fact the user would have to open the repo to find.
- An option with no consequence, or one that names its upside and hides its cost.
- A question citing a letter, number, or answer from an earlier turn instead of restating it: "refusal (c)", "as above", "Q2's answer".
- Two facts packed into one line, or a field list aligned into a column that has to be read as a grid.
- A restate, slice set, or report sent as one wall of text and skimmable only by rereading.
- Slices ordered by ease instead of by risk.
- Accepting "scalable", "clean", "modern", or "the standard way" as a goal.
- Publishing before gate B.
- An intent edit with no Revisions row, or a revision bumped for a reworded sentence.
- Triaging by editing specs in bulk instead of judging artifacts one at a time.
- Rewriting a spec to match existing code.
- Slicing, speccing, or planning while `triage: open` is set.
- Reporting done with no file path, no epic number, or no slice numbers.

## Verification

- [ ] Intake named shape and origin before any write
- [ ] The fit verdict cited three counts before slicing
- [ ] A vague run opened Phase A with a hypothesis line and a confidence number
- [ ] A vague run asked one question at a time, each with a guess
- [ ] Every question carried what its answer depends on, written for someone who has never seen the repo, and fit on one screen
- [ ] At least one want-vs-should-want probe ran against a convention-signaling answer
- [ ] The intent restate covered what it is, who it is for, why now, success, non-negotiables, never, and hard limit
- [ ] On a vague run, Gate A got an explicit yes before slicing.
- [ ] Phase B ran breadth-first before depth
- [ ] Every Phase B question carried a body: facts known, decision, options with costs, effect on the slice set
- [ ] No question pointed outside its message. Every prior fact was restated in a clause
- [ ] Each question alone could be answered by someone who missed earlier turns
- [ ] Every user block used one idea per line, blank lines between blocks, and no column-aligned field list
- [ ] Every slice passed all five boxes: outcome, boundary, standalone, one spec, no hidden dependency
- [ ] Every ticketed piece is bounded today, ordered by risk, with edges named
- [ ] Fog and out-of-scope items were separated, and neither became a ticket
- [ ] The user gave an explicit yes to the slice set before publishing
- [ ] An intent-sourced run wrote the intent file. A doc-sourced run wrote no intent file and linked its source on the parent
- [ ] An intent-sourced run posted one comment per revision. A doc-sourced run posted one split comment on the parent
- [ ] On an intent-sourced run, the newest revision comment matches the file's `revision:` frontmatter
- [ ] Every slice ticket carries outcome and boundary. Intent-sourced tickets link the intent file. Doc-sourced tickets carry the source record on the parent
- [ ] Blocking edges are written with issue numbers in the link, the Depends on line, and the report clause
- [ ] Every slice ticket carries one `kind:` label, set before its move to `agent:spec`
- [ ] Every slice ticket carries one `priority:` label, written on its `create` call
- [ ] Every ticket is at `agent:spec`, and the epic carries `kind:epic` with no queue label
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

- `grill-to-spec` - pass the first unblocked slice and the intent file. Doc-sourced: pass the source link on the parent when no intent file exists.
