---
name: grill-to-spec
description: Interview the user, then write a spec. Grills in two phases (one-question-at-a-time intent first, then a design frontier in rounds) and turns the confirmed understanding into a dated design file under `.ai/specs/` plus a GitHub issue, labeled `ready-for-agent` only if it passes a readiness gate, so any agent can find the issue, read the spec, and plan the work. Use when the user says "grill me", "interview me", "stress-test this", "spec this out", or gives a vague feature ask with no plan yet.
---

# Grill to Spec

**Announce at start:** "I'm using the grill-to-spec skill. Intent interview, then design frontier, then a spec file and a GitHub issue."

Three skills in one pipeline. This file is the pipeline. It overrides the parts of each source skill it contradicts.

| Phase | Shape taken from | What it produces |
|---|---|---|
| A. Intent | `interview-me` | A confirmed statement of intent |
| B. Design | `grilling` | A settled design tree, no open branches |
| C. Spec | `to-spec` | `.ai/specs/` file + GitHub issue |

What this skill drops from the sources: `to-spec`'s "do NOT interview" rule (the interview is the point), and `grilling`'s "confirm before acting" as a separate step (it becomes the Phase C gate).

## When to use

- A feature ask with no spec and no plan: "add X", "make Y faster", "build me Z".
- The user explicitly invokes: "grill me", "interview me", "stress-test my thinking", "are we sure?".
- The user wants a spec that another agent will pick up from a GitHub issue.

**When NOT to use:**

- The idea is product-level and no boundary is agreed yet. That is the rung above: use `intent-to-scopes` first, then come back with one `ready-to-spec` ticket.
- One file, obvious fix, no decisions left open.
- A spec already exists. Go to `ccw-superpowers:writing-plans` or `to-spec-plan`.
- The user wants implementation now, not a spec.
- No live user. This skill needs answers, one at a time. In CI, `/loop`, or an autonomous run, stop and report the missing answers as a blocker. Do not guess.

**One specification per run.** If the run is a `ready-to-spec` ticket, this skill specs that ticket and nothing else. A second scope appearing mid-interview goes back to `intent-to-scopes`, not into this spec.

## Rules that override everything

1. **Phase A asks one question at a time. Phase B asks a round of numbered questions.** Never mix the shapes. Batching early invites skim-reading; one-at-a-time late wastes rounds on questions already unblocked.
2. **Facts are yours. Decisions are theirs.** Filesystem, tools, docs, repo state: look it up, or dispatch a sub-agent. Never ask the user for something you can find. Never decide something that is the user's call.
3. **Two gates, both explicit.** No Phase B before the intent yes. No Phase C before the design go. "Sounds good", "whatever you think", and silence are not yes. See the gate rules.
4. **Nothing is silently assumed.** A decision you made for them and never said out loud is a bug. Say it in one line and let them correct it.

## Phase A — Intent, one question at a time

Cheapest place to find the gap between what they asked for and what they want. Once a spec exists, they will rationalize the wrong thing into a good enough thing.

**Step 0. Load what is already settled.** Before the first question:

- If the run started from a `ready-to-spec` ticket, read its **Outcome** and **Boundary** sections and the intent file it links. Those are settled. Do not re-ask them.
- If an intent file exists at `.ai/intent/<slug>.md` for this work, read it whole. It is one read by design.
- Check the ticket's **Depends on** list. If a blocker is still open, stop and say so; the slice is not ready to spec.
- **Check the intent's frontmatter against the ticket's pointer.** If `triage: open`, stop: a revision landed and its downstream artifacts are not triaged yet. If the file's `revision` is higher than the revision the ticket records, the ticket may be stale. Stop and report it; do not spec against a revision you cannot see the effects of.
- The revision you read here is the one the spec records in its frontmatter.

Phase A then covers only what the slice leaves open. Product-level questions belong in `intent-to-scopes`, not here. If a settled decision looks wrong, say so in one line and ask whether to fix the intent first. Do not bend the spec around it quietly.

**Step 1. Hypothesize with a number, before asking anything.**

```
HYPOTHESIS: <your best read of what they want, one sentence>
CONFIDENCE: ~30% — missing: <what is still unresolved>
```

Below ~70%, always append the reason. A number with no reason cannot be helped.

The number is a real test, not decoration. If you wrote 80% but cannot predict their reaction to the next three questions, the number is wrong.

**Step 2. One question, with your guess attached.**

```
Q: <one focused question>
GUESS: <your hypothesis for the answer, and the reasoning that produced it>
```

Then wait. Do not stack a second question.

Why one at a time: they cannot react to buried guesses, the third question usually depends on the first answer, and their patience for careful thinking is finite.

Why a guess: reacting beats generating. It also commits you to a claim you can be visibly wrong about.

**Step 3. Watch for want vs. should-want.** Probe when the answer is best-practice talk, convention ("the standard way"), or a buzzword used as a goal ("scalable", "modern", "robust"). The probe:

> "If you didn't have to justify this to anyone, what would you actually want?"

**Step 4. Restate, then gate.** When you can predict their next three reactions:

```
Here's what I now think you want:

- Outcome:      <one line>
- User:         <one line — who benefits>
- Why now:      <one line — what changed>
- Success:      <one line — how we know it worked>
- Constraint:   <one line — the binding limit>
- Out of scope: <one line — what we are not doing>

Yes / no / refine?
```

"Out of scope" is not optional. Half of misalignment is silent disagreement about non-goals.

**Gate A.** Only a plain yes passes. Treat these as not-yes and re-ask with two concrete options as a choice:

- "Whatever you think is best" → they are delegating, so they are not at 95% either.
- "Sounds good" → ask "anything you would change?"
- "Sure, let's go" → often a polite exit.
- "ok" after a vague restate → restate concretely and ask again.

Fold corrections in and restate. Loop until an explicit yes.

## Phase B — Design frontier, in rounds

Map the work as a **design tree**: each decision branches into the decisions that hang off it.

The **frontier** is every decision whose prerequisites are settled — the ones you can ask now without guessing at answers you have not heard.

**Ask the whole frontier, numbered, each with your recommended answer.** One turn if it fits; consecutive turns if the list is long enough to be hard to read:

```
❓ **Q1** — **<question title>**: <question body>

➡️ <your recommended answer, and what it gives up>

---

❓ **Q2** — **<title>**: <body>

➡️ <recommendation>
```

Word each question so that a plain "yes" accepts your recommendation.

**The body must parse alone.** A question is read once, out of a chat, possibly tomorrow. It gets four parts, in this order:

1. **What exists now.** One line of current behaviour with the real names. "Groups are enabled only by an explicit call to `enableGroup(jid)`; nothing enables them implicitly." Without this the reader cannot judge the options.
2. **What is being decided.** One line, plain words, no shorthand.
3. **The options, each with its consequence.** Two is usually right. If one is clearly worse, still say what it costs, so the user sees what you rejected and why.
4. **Why now.** What gets locked in, broken, or made expensive if this waits.

Then the recommendation: what you would pick, and the one thing it gives up. Anything that would change the answer belongs in the body, not in the recommendation.

**A recommendation is a researched claim, not a first guess.** The failure this prevents: you recommend something, the user asks one follow-up, and you reverse, because the fact behind it was never checked. That burns their trust and a turn.

Before a question goes out, gather what its recommendation depends on:

- **Read the code it touches.** The real file, not your memory of it.
- **Check the library or API.** Actual signature, actual version, actual behaviour on the error path.
- **Look for prior art in the repo.** Something here may already solve it, and then the question changes.
- **Run it if cheap.** A five-second command beats a paragraph of speculation.
- **If a fact is out of reach, dispatch a sub-agent and hold that question.** Do not send a recommendation whose basis is still in flight.

Then show what the recommendation stands on, in one line, inside it:

```
➡️ Log the JID with the message, because `enableGroup` takes a JID and the operator has no
other way to get one — today's log line prints the subject only (`src/groups/enable.ts`).
```

No evidence line means guess. If you must send a guess, mark it: `➡️ (unverified, not checked against the codebase)`. A guess is allowed. A guess dressed as a checked fact is not.

**When the user pushes back, do not fold on contact.** Two cases, and only two:

- **They gave a fact you did not have.** Update immediately, and say what changed: "you're right — `enableGroup` accepts the subject too, so the JID is not the only path."
- **They only expressed doubt.** Hold the recommendation and restate the evidence: "nothing new came in, the log line still needs the JID. What am I missing?" If their doubt raises something you cannot settle from what you know, that is a signal to research, not to reverse.

Reversing because a user questioned you teaches them your recommendations are noise. Reversing because a fact changed is the whole point. If you notice you already reversed on doubt alone, say so plainly and re-open the question with the research done.

**Show an example when the answer is easier to recognise than to describe.** Not every question needs one; add one when the decision is about a shape, a wording, a format, or a boundary — a data shape, a log line, an error message, a file layout, an API call, a UI string. A tiny concrete instance settles in one line what a paragraph of description leaves fuzzy.

- Rather than "how should the error read?", show: `group not enabled: 1203630…@g.us "Team Standup" — enable with /enable 1203630…@g.us`
- Rather than "what shape should the config take?", show: `{ "groups": { "<jid>": { "enabled": true } } }`

Keep the example short and real. Use a value from the actual codebase where one exists, not `foo`/`bar`. Skip the example for a plain either/or policy choice — it just adds noise.

**Write in simple English.** Short sentences. Common words. One idea per sentence. Expand an abbreviation the first time it appears. Where a plain word exists, use it instead of the jargon: "keeps track of" over "maintains state for", "sends" over "dispatches". Project vocabulary that already appears in the code is fine and preferred; invented shorthand is not. If you would need the glossary to read your own question, rewrite the question.

**Keep a turn to about six questions.** Past that, group them under headings by branch, so each heading is one area of the design:

```
### Storage
❓ **Q1** …
❓ **Q2** …

### Failure handling
❓ **Q3** …
```

If even the grouped list is too long to read comfortably, put the groups in consecutive turns. One turn or three is the user's preference, not a correctness rule; ask if you cannot tell. What matters is order:

- A question whose prerequisite is already settled goes out now, as early as it can be read.
- A question whose prerequisite is still unanswered waits for its answer, in this turn or the next.
- Never hold a question back just to keep a turn short.

If the grouped frontier still runs past about eight questions, that is not a formatting problem. It means the topic is more than one spec. Say so, and propose which part to spec first.

**Never point at a thing by letter or number.** `(a)`, `Option C`, `the second item`, `as covered above`, `Q3's answer` — all dead references. The user cannot resolve them without scrolling, and neither can the agent reading the spec later. Restate in a clause that stands on its own:

- Dead: "that log line is deliverable (a) of discovery."
- Alive: "that log line is the whole discovery mechanism: an operator pastes the JID from it into the enable call, so a message that only says 'group not enabled' with no JID leaves them nothing to paste."

Only the question numbers of the current round are allowed, and any later round that builds on one restates the decision, not its number.

**Self-check before sending a round:** cover the previous message and read each question. If it cannot be answered from itself, it is not finished.

Then wait. Their answers push the frontier outward and unblock questions that depended on them. Recompute the frontier and ask the next round. A question that depends on one still open in this round belongs to a later round.

**Facts never wait for the user.** If a frontier question needs repo state, an API's behaviour, a library's actual signature, or prior art in the codebase: dispatch a sub-agent, do not ask. Keep asking the rest of the frontier while it runs. Only the questions downstream of that fact wait for the report.

**Useful frontier branches for a feature:**

- Where the seam goes, and whether an existing seam already sits higher.
- The module boundary: what owns the state, what only reads it.
- Data shape and migration, if storage changes.
- Behaviour on failure, empty input, and concurrent use.
- What the tests will exercise, and which existing test is the prior art.
- What is explicitly out of scope.

**Done when the frontier is empty.** Every branch visited, nothing silently assumed.

**Gate B.** One line first, then the question:

```
Design tree is closed. <N> decisions settled. Write the spec now? (yes / change something)
```

## Phase C — Spec

Write no implementation code in this phase.

1. **Ground it in the repo.** Read the code the spec touches. Resolve real file paths, build and test commands, existing patterns. The spec template omits file paths on purpose; the *Seams* and *Testing Decisions* sections still need real names.
2. **Check the seams with the user** in one short round. Existing seam before new seam. Highest seam that works. Fewest seams wins; the ideal number is one. If this changes anything from Phase B, say so.
3. **Write the spec** with the template below.
4. **Self-review, then fix inline.** Placeholders and TBDs. Sections that contradict. Scope too wide for one plan. Any requirement a stranger could read two ways. Names that only make sense to someone who sat in this conversation — no "Option C", no reusing the repo's reserved words for your own sequencing.
5. **Write the file.** Save to `.ai/specs/YYYY-MM-DD-<topic>-design.md`. Do not add `.ai/` to `.gitignore`; the user decides whether to commit.
6. **Create or update the GitHub issue.** See the issue contract.
7. **Report** the two paths, one line each, and name the next skill: `ccw-superpowers:writing-plans`.

If `$asd-ste100` is available, read it first and apply Strict mode to requirements and procedures, STE-flavored mode to prose. Preserve facts, conditions, scope, certainty, and exact values. Keep code, commands, and paths unchanged.

### Spec template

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
```

### Readiness gate

`ready-for-agent` is a claim, not a stamp. It means exactly this:

> An agent with zero context can start a plan from this issue alone, without asking anyone anything.

Run this gate before publishing. Every line must hold:

- [ ] Phase A intent gate passed with an explicit yes. Not "sounds good", not "ok".
- [ ] Nothing in the spec contradicts the linked intent file: no refusal broken, no non-negotiable traded, no out-of-scope work pulled in. If the intent must change, it was changed first and the user saw it.
- [ ] The spec records the intent revision it was written against, and that revision was current when the run started.
- [ ] Phase B frontier empty. No open question survives in the spec.
- [ ] Every user story is testable. No "and it should feel nice".
- [ ] The Solution names the outcome, including how it is known to have worked.
- [ ] Seams agreed with the user, and named in the spec.
- [ ] No TBD, no "to be decided later", no placeholder in any section.
- [ ] Scope fits one plan. More than about 12 tasks means split it, per `writing-plans`.
- [ ] Self-review ran and its findings were fixed.

**All pass → `spec`, `ready-for-agent`.**

**Any miss → `spec`, `needs-triage`.** Set `status: needs-triage` in the frontmatter, and name the failing line to the user in one sentence. A spec that was still being questioned in the last round is a legitimate output. A green label on one is not.

The common real miss is the last one: a good interview can still produce something too big for one plan. That is a scope signal, not a defect. Split the topic in Phase B and spec one part.

### The issue contract

The body must be **byte-identical to the spec file minus its frontmatter**. That is what lets any agent recover the spec exactly with one command. Never add commentary to the body; put notes in an issue comment.

| Field | Value |
|---|---|
| Title | `spec: <topic>` |
| Labels | `spec`, plus `ready-for-agent` if the readiness gate passed, else `needs-triage` |
| Body | spec markdown, nothing else |

File frontmatter, so the link is reversible in both directions:

```yaml
---
topic: <topic>
status: ready-for-agent   # or needs-triage, or local-only
repo: <owner/name>
issue: 0        # number after creation; 0 = not yet published
intent: <slug>@3   # omit when the work has no intent file
---
```

Commands:

```bash
gh repo view --json nameWithOwner -q .nameWithOwner
gh label create spec --force
gh label create ready-for-agent --force
gh label create needs-triage --force
gh label create planned --force

# update instead of duplicating if this topic already has an issue
gh issue list --state open --search 'in:title "spec: <topic>"' --json number,title

# strip the frontmatter so the body stays byte-identical to the spec
awk 'NR==1&&/^---$/{f=1;next} f&&/^---$/{f=0;next} !f' \
  .ai/specs/YYYY-MM-DD-<topic>-design.md | sed '/./,$!d' > /tmp/spec-body.md

# gate passed
gh issue create --title 'spec: <topic>' --label spec --label ready-for-agent \
  --body-file /tmp/spec-body.md

# gate missed
gh issue create --title 'spec: <topic>' --label spec --label needs-triage \
  --body-file /tmp/spec-body.md
```

If the issue already exists, use `gh issue edit <N> --body-file /tmp/spec-body.md` and add or remove the readiness label to match the gate. A spec that was `ready-for-agent` and then reopened in conversation loses the label until it passes again.

The created issue prints its URL. Write its number back into the file frontmatter.

**Spec longer than 65536 characters:** the body will be rejected. Do not truncate. Keep the file, post an issue that opens with a link to the file, and tell the user the body did not fit.

**No `gh`, not authed, not GitHub, or no write access:** write the file, set `status: local-only`, skip the issue, say so in one line, and continue to the handoff. Do not stop the pipeline over it.

### Handoff and the pickup loop

Downstream: `ccw-superpowers:writing-plans` reads the spec file and writes `.ai/plans/YYYY-MM-DD-<feature-name>/`.

This is the loop the issue labels make possible, worth telling the user about:

```bash
# an agent with no context finds work
gh issue list --label ready-for-agent --state open --json number,title,url

# recovers the exact spec, then plans
gh issue view <N> --json body -q .body > .ai/specs/<date>-<topic>-design.md
```

```bash
# after planning, close the loop so no second agent plans it again
gh issue comment <N> --body 'Plan: .ai/plans/YYYY-MM-DD-<feature-name>/00-index.md'
gh issue edit <N> --remove-label ready-for-agent --add-label planned
# stays open: it is the record of what was specced and where the plan landed
```

Tell the user that those two steps are what keep the loop honest. An issue that stays `ready-for-agent` after it was planned gets planned twice.

## Red flags

- Two questions in one message during Phase A.
- A Phase A question with no hypothesis, or a confidence number under 70% with no reason.
- Entering Phase B before an explicit intent yes.
- Asking the user for a fact you could have read from the repo.
- A question body under about two sentences, where the actual content lives only in the recommendation.
- A question that refers to an earlier answer by letter, number, or "the above" instead of restating it.
- A question that only makes sense with the previous message uncovered.
- A question about a format, shape, or message with no example, when one line of example would have settled it.
- Jargon, invented shorthand, or an abbreviation used before it is expanded.
- A round far past six questions handed over as one unbroken list, or split into extra rounds when the whole frontier was askable now.
- A recommendation with no evidence line when the evidence was one file read away.
- Reversing a recommendation on the first follow-up, before any new fact arrived.
- A question held back only to keep a turn short.
- Accepting "scalable", "clean", "modern", or "the standard way" as a goal.
- A spec with no Out of Scope section.
- A spec whose body and file differ, or file paths copied into Implementation Decisions.
- Publishing an issue before the design gate.
- `ready-for-agent` without running the readiness gate — that is the failure this label exists to prevent.
- Re-opening a decision the intent file or the `ready-to-spec` ticket already settled, instead of speccing around it.
- Pulling a second scope into a spec that was opened for one ticket. Send it back to `intent-to-scopes`.
- Speccing while the intent says `triage: open`, or against a revision older than the file's.
- Splitting a spec to make it "fit" instead of telling the user the scope is too big.
- Reporting done with no issue number, no file path, or no mention of the next skill.

## Verification

- [ ] Phase A opened with a hypothesis line and a confidence number
- [ ] Phase A asked one question at a time, each with a guess
- [ ] At least one want-vs-should-want probe ran against a convention-signaling answer
- [ ] Intent restate covered Outcome, User, Why now, Success, Constraint, Out of scope
- [ ] The user gave an explicit yes before Phase B (not "sounds good", not "ok")
- [ ] Phase B asked frontier rounds with numbered questions and recommendations
- [ ] Each Phase B body states current behaviour, the decision, the options with consequences, and why now
- [ ] Each question parses alone: no letter or number references to earlier rounds
- [ ] Shape, format, and wording questions carry a short concrete example
- [ ] Questions are in simple English, abbreviations expanded on first use
- [ ] A round over ~6 questions is grouped by branch, and a very large frontier was raised as a scope signal
- [ ] Every recommendation carried its evidence, or was marked unverified
- [ ] No recommendation reversed without a new fact, and any reversal named what changed
- [ ] All repo facts were looked up, not asked
- [ ] The frontier emptied before Phase C, and the design gate got an explicit go
- [ ] Seams were checked with the user
- [ ] Spec self-review ran and its findings were fixed inline
- [ ] The intent file was loaded before Phase A, and no settled decision was re-asked
- [ ] The intent revision matched the ticket's pointer, and `triage` was not `open`
- [ ] The readiness gate ran, and its result is visible in the labels
- [ ] Every failing gate line was named to the user in one sentence
- [ ] Spec file path and issue number both reported
- [ ] Issue body matches the file, or the reason it does not is stated
- [ ] Next skill named
