---
name: grill-to-spec
description: Interview the user, then write a spec. It grills in two phases. The first phase settles the intent, one question at a time. The second runs a design frontier in rounds. It turns the settled understanding into a dated design file in the specs directory, and stops there. The `spec-to-issue` skill files that file and moves the issue to `agent:plan`. Use it when the user says "grill me", "interview me", "stress-test this", or "spec this out". Use it also when the user gives a vague feature ask with no plan yet.
disable-model-invocation: true
compatibility: Requires work-queue and ai-path and artefact and skill-msg via uvx. Run with uvx --from chewcw-work-queue@latest work-queue && uvx --from chewcw-ai-path@latest ai-path && uvx --from chewcw-artefact@latest artefact && uvx --from chewcw-skill-msg@latest skill-msg
---

# Grill to Spec

Message blocks use `skill-msg render <type>` (`--help` lists the values). Run it with `uvx --from chewcw-skill-msg@latest skill-msg render <type>`. If that run fails, stop and report.

## Defaults

Every question names one default, marked `[default]` on one option.
Silence takes it. So does a run with no human present.
Say which default you took, and why, in one line.
A gate that decides whether work proceeds defaults to no.
A default never publishes, deletes, tags, merges, or rewrites shared history.

**Announce at start:** "I'm using the grill-to-spec skill. Intent interview, then design frontier, then a spec file. The spec-to-issue skill files it."

Three skills in one pipeline. This file is the pipeline. It overrides each source skill it contradicts.

| Phase | Shape taken from | What it produces |
|---|---|---|
| A. Intent | `interview-me` (now `references/interview.md`) | A settled statement of intent |
| B. Design | `grilling` | A settled design tree, no open branches |
| C. Spec | `to-spec` | spec file from `uvx --from chewcw-ai-path@latest ai-path specs`, and nothing else |

Dropped from the sources: `to-spec`'s "do NOT interview" rule — the interview is the point. `grilling`'s rule to get approval before acting becomes the Phase C gate.

`interview-me` and `brainstorming` are no longer separate skills in this repo. Both folded in here. Their bodies live in `references/`. Nothing a caller could do with them is lost.

**Files**

- `references/spec-format.md` — the spec file, frontmatter and template. A vendored copy lives in the `spec-from-issue` skill under the same relative path. Keep both in sync.
- `references/gate.md` — the readiness lines, and the difference between a human answer and an AFK citation.
- `references/interview.md` — the long form of Phase A. It covers why one question at a time, how to sort a reply that is not an answer, want-versus-should-want, and the stop condition. Read it when a reply keeps failing to close a question.
- `references/design-dialogue.md` — the no-queue path: a design conversation that writes a design file and never touches an issue or a label. Also the visual companion's entry point.
- `references/visual-companion.md`, `references/output-clarity.md`, `references/spec-document-reviewer-prompt.md`, `scripts/` — the visual companion and the writing contract, vendored from the retired `brainstorming` skill.
- `evals/evals.json` — behavioural cases. `evals/eval_set.json` — trigger set for `run_eval.py`. `evals/vendored/` holds the retired `brainstorming` cases.

**This skill is human-started** (`disable-model-invocation`). Nobody should reach it on their own: the interview needs a person. When an item is at `agent:spec` and no human is present, that is `spec-from-issue`, not this skill.

## Fit test — your first output

The argument is a subject, not an order. A slash command does not raise the rung of the request inside it.

| Shape | Tell | Rung |
|---|---|---|
| Feature | "add X", design decisions unmade | here, Phase A |
| Design, no ticket | a design conversation with no issue and no rung wanted | here, then `references/design-dialogue.md`. A design that later needs a ticket goes to `spec-to-issue`, which publishes a finished file without re-interviewing |
| Settled in chat, no file | every decision is in this conversation, and nothing is on disk | here, Phase C only. Write the file from the conversation, then run the gate. No Phase A. No Phase B |
| Intent | product-level, no boundary agreed | `intent-to-scopes` |
| Plan | a spec exists and no human rejects it | `writing-plans` |
| Revise a rejected spec | a ticket names a ready spec. The human rejects it | here, revise entry only |
| Task | one file, obvious fix, no decisions left open | no interview. The entry gate still applies before code (`test-driven-development`) |

Three tells that the rung is wrong. Each ends the turn in your first message:

- The request names its own implementation ("using Playwright", "with Redis"). A tool choice is a plan decision, and a spec interview cannot settle it. It can only rubber-stamp it.
- Nothing is undecided. The one sentence already carries the job and its boundary.
- The ask is product-level: more than one feature, no boundary anywhere.

```
FIT: <shape> — <one clause of evidence>
ROUTE: <skill or action>, because <one clause>
```

If the shape is ambiguous, one fit question replaces the first interview question. Then stop and wait.

## When to use

- A feature ask with no spec and no plan: "add X", "make Y faster", "build me Z".
- The ask is bigger than one feature → `intent-to-scopes` first. This skill turns ONE scope ticket into a spec.
- The user explicitly invokes: "grill me", "interview me", "stress-test my thinking", "are we sure?".
- The user wants a spec that another agent will pick up from a GitHub issue.

**When NOT to use** — say the route in one line, then stop. Do not run it.

- The idea is product-level and no boundary is agreed → `intent-to-scopes`.
- One file, obvious fix, no decisions left open → just do it.
- A spec already exists and no human rejects it → `writing-plans`.
- The user wants implementation now → there is nothing to grill. Do the work or say what blocks it.
- No live user. In CI, `/loop`, or an autonomous run, report the missing answers as a blocker. Do not guess.

**One specification per run.** A `agent:spec` ticket gets that ticket and nothing else. A second scope appearing mid-interview goes back to `intent-to-scopes`.

## Rules that override everything

0. **This skill never writes code or a plan. It also never runs the skill that does.** Its writes are the spec file in Phase C, and one park when a gate line misses. When the request belongs at another rung, name that rung in one line, give the exact command, and stop. Naming a rung does not make it yours to run.

1. **Phase A asks one question at a time. Phase B asks a numbered frontier.** Never mix the shapes. Batching early invites skim-reading. One-at-a-time late wastes rounds on already-unblocked questions.
2. **Facts are yours. Decisions are theirs.** Filesystem, tools, docs, repo state: look it up or dispatch a sub-agent. Never ask the user for something you can find. Never decide something that is their call.
3. **Two gates, both explicit.** No Phase B before the intent yes. No Phase C before the design go. "Sounds good", "whatever you think", and silence are not yes. Default: no, so a missing answer holds the phase.
4. **Nothing is silently assumed.** Name the decision in one line. Let them fix it.
5. **The 0.8 rule: no advance below 0.8.** Before moving to the next question, round, or phase, two things must both hold:
   - the user's last answer was **explicit** — not "ok", "sure", "sounds good", "whatever you think", or silence.
   - your own **confidence in your reading of that answer is stated as a number and is above 0.8.**

   Below 0.8, do not advance. Ask one clarifying question about the part you cannot pin down, then state the new number. An answer you had to guess at is not an answer. Building the next question on a guess is how a whole round goes wrong.

   State the number plainly each time: `CONFIDENCE: ~85% — the retry policy is still unclear, but the trigger is fixed.` A number you would not defend is worse than no number.

6. **A reply is not an answer.** The question stays open until the user states a position on *that* question. Sort every reply before advancing:

   | What came back | What it is | What you do |
   |---|---|---|
   | States a position, even a rough one | An answer | Restate your reading with a number, then advance |
   | A question back ("why that guess?", "what do you mean by fast?") | **Not an answer** | Answer their question in full, then **re-ask the same question** with the guess revised from what they asked. A question-back never counts as agreement with the guess it was asked about. |
   | Restates or repeats your question | **Not an answer.** The question or its framing was unclear | Rewrite the question, not the guess. Name what you think made it unclear. |
   | Moves to a different decision | An answer to a different question | Follow it if it sits on the current frontier, then come back and re-ask the original one explicitly |
   | "ok", "sure", "go on", "whatever you think" | **Not an answer** | Name the guess you would otherwise take, and ask for a yes or a correction on it |
   | Challenges the premise ("the real issue isn't X") | A better answer than the one you asked for | Take it, drop the question, recompute the frontier |

   No question closes because the user replied. It closes when the user answers it. If their message ends in a question mark, you owe them an answer to *that* question plus the same question asked again. Silence, "ok", and a question-back are all still-open states.

   Keep one line per open question — `Q3 | answered: "…"` or `Q3 | open` — and never move a line to answered on your own. Only the user's words do that. A round is answered when every line in it is answered, not when every line got a reply.

## Asking So the User Can Decide

Every question here exists for one reason: the user has to make a call that is theirs, not yours. They may never have opened this repo, and they will not open it to answer you. So the question carries what the answer depends on, written for someone who has never seen the code.

A question with room for it carries these, as short blocks:

- **What changes depending on the answer.** Without it, the question is curiosity, not a decision.
- **The fact it turns on.** Current behaviour, the constraint, the file that enforces it. Restate it in the question, with `file:line` when it is real code. Never a citation to an earlier turn.
- **Each option's consequence.** What the user gets, what it costs, and what gets locked in once they pick. An option with a named upside and no downside is a sales pitch, not a choice.
- **Your guess, and the alternative.** A claim they can fix in three words, and the other answer they might mean.
- **A recommendation**, so they can answer in a word instead of writing a paragraph. In Phase A the guess is the recommendation. In Phase B, the Default block.

A question that needs two screens is either two questions or a decision you should have made and told them about. Tokens spent on detail they did not need to choose are wasted too.

Phase A uses the short form below: four lines, one question. Phase B uses the long form, because a boundary decided wrong costs a whole spec.

The compressed form is enough for a cooperative user with a specific ask. It is not enough when the ask arrives as a convention ("a dashboard"), a buzzword goal ("scalable"), or a moving target. Then read `references/interview.md`: it carries the reply-sorting table, the want-versus-should-want probe, and the stop condition. Nothing in that file loosens a gate here.

## Revise a rejected spec

This entry runs only after a human rejects the spec.
The ticket must name a ready spec in `issue:`.
A draft spec takes no entry.
A ready spec with no issue takes no entry.
If no ready spec names the ticket, the fit test above applies.

1. **Locate the old file.** Read the ready spec whose `issue:` field names the ticket.
   Show the human the spec path and three effects.
   The file becomes a draft. The ticket moves to `agent:spec`. This skill claims the ticket.
   Wait for an explicit yes. A no ends the run.
2. **Record the rejection.** Ask for a one-line reason.
   Run `uvx --from chewcw-work-queue@latest work-queue revise-spec --issue <n> --spec <file> --reason "<reason>"`.
   The command writes the draft status, rejection gate line, and rejection comment.
   It moves the ticket to `agent:spec`.
   A refused command stops and reports the refusal.
3. **Claim.** Run `uvx --from chewcw-work-queue@latest work-queue claim --stage agent:spec --issue <n>`.
4. **Ask the outcome question first.** Restate the outcome from the old spec.
   Ask if that outcome is still the target. Then ask what is wrong.
   Open a frontier over affected decisions only. Do not run Phase A again.
5. **Rewrite the same file.** Keep the path. Phase C step 5 does not rename it.
   Increase `revision` by one when a decision changes, and add a row.
   A wording-only change updates `base` and adds no bump or row.
   Record the reason and the change in the newest row.
   Run `uvx --from chewcw-artefact@latest artefact format --kind spec --write <spec-file>` and `uvx --from chewcw-artefact@latest artefact format --kind spec --check <spec-file>` before the gate.
6. **Run the gate again.** Run every line in `references/gate.md`.
   Record the explicit yes on the Gate A line. Set `base` to the current HEAD.
   Refresh `touches`. A miss sets `status: needs-triage` and parks the ticket at `human:triage`.
7. **Stop at the file.** Report the spec path and the issue number.
   Report `next: spec-to-issue, on <file>`. Run no publish step in this entry.

## Phase A — Intent, one question at a time

Cheapest place to find the gap between what they asked for and what they want. Once a spec exists, they will rationalize the wrong thing into a good enough thing.

**Step 0. Load what is already settled.** Before the first question:

- **Claim it.** If the work is a ticket:

  ```bash
  uvx --from chewcw-work-queue@latest work-queue claim --stage agent:spec --issue <n>
  ```

  Exit 1 means another runner holds it: stop. The claim matters most here, because an interview is long and an unclaimed ticket invites a second one.
- From a `agent:spec` ticket: read its **Outcome** and **Boundary** sections, plus the intent file it links. Those are settled. Do not re-ask.
- An intent file printed by `uvx --from chewcw-ai-path@latest ai-path get intent --name <slug>.md` is one read, whole.
- Read the ticket's **Depends on** list. A blocker still open means stop and say so.
- Inspect the intent frontmatter against the ticket's pointer. `triage: open` means stop: a revision landed and its downstream artifacts are not triaged. A file `revision` higher than the ticket's record means the ticket may be stale — stop and report. Do not spec against a revision whose effects you cannot see.

- The revision read here is the one the spec records.
- Read the project glossary with `uvx --from chewcw-ai-path@latest ai-path get glossary --name GLOSSARY.md`. Use its terms in the questions and the spec. If the glossary skill is not installed, read `docs/glossary/GLOSSARY.md` directly and continue.

Phase A covers only what the slice leaves open. Product-level questions belong in `intent-to-scopes`. If a settled decision looks wrong, say so in one line and ask whether to fix the intent first. Do not bend the spec around it quietly.

The fit line comes first. The fit test may have said INTENT, PLAN, or TASK. Then do not open with a hypothesis, because there is nothing here for a spec interview to settle. Route, or ask the fit question, and stop.

**Step 1. Hypothesize with a number, before asking anything.**

```
HYPOTHESIS: <your best read of what they want, one sentence>
CONFIDENCE: ~30% — missing: <what is still unresolved>
```

Below ~70%, always append the reason. The number is a real test: if you wrote 80% but cannot predict their reaction to the next three questions, the number is wrong.

This first number is a starting point, not a gate. Rule 5 decides when you may advance: an explicit answer plus your confidence in reading it, above 0.8.

**Step 2. One question, with your guess attached.**

Four short lines. Anyone who has never seen the repo should be able to answer from them alone.

```
Q: <one focused question>

**Why this needs you**
<what changes depending on the answer, one line>

**What it turns on**
<the repo fact or existing behaviour the answer depends on, restated here, with file:line if it is code>

**My guess**
<your hypothesis for the answer, and the reasoning that produced it; name the cost if they pick the other one>

**If I am wrong**
<the other plausible answer, named so it can be picked>
```

When the answer is one of a few known choices, list them instead of guessing: each with what it gets them and what it costs. A choice with no cost named is not a choice.

Then wait. Do not stack a second question. Reacting beats generating, and a stated guess commits you to a claim you can be visibly wrong about.

**After each answer, apply the 0.8 rule.** Restate your reading of the answer in one line, with a confidence number. Above 0.8, ask the next question. Below 0.8, ask what is still unclear before anything else — one question, still with a guess attached. Do not carry a guessed reading into the next question.

**If the reply was a question back, Rule 6 applies:** answer it, then re-ask the same question with the guess revised. Do not treat their question as agreement with the guess it interrupted, and do not spend the turn on the next question instead.

**Step 3. Watch for want vs. should-want.** Probe when the answer is best-practice talk, convention, or a buzzword used as a goal. Examples are "the standard way", "scalable", "modern", and "enterprise-grade":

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

CONFIDENCE: ~90% — <what is still uncertain, if anything>

Yes / no / refine?
```

"Out of scope" is not optional. Half of misalignment is silent disagreement about non-goals.

**Gate A.** Two conditions: a plain yes, and a stated confidence above 0.8 in your restate. A yes on a restate you are only 60% sure of is the user agreeing with your confusion. Treat these as not-yes, and re-ask with two concrete options as a choice:
- "Whatever you think is best" → they are delegating, so they are not at 95% either.
- "Sounds good" → ask "anything you would change?"
- "Sure, let's go" → often a polite exit.
- "ok" after a vague restate → restate concretely and ask again.

Fold corrections in and restate. Loop until an explicit yes.

## Phase B — Design frontier, in rounds

Map the work as a **design tree**: each decision branches into the decisions that hang off it. The **frontier** is every decision whose prerequisites are settled — the ones you can ask now without guessing at answers you have not heard.

Before the frontier closes, read the ADRs in the directory `uvx --from chewcw-ai-path@latest ai-path decisions` prints that touch this work. A settled ADR is not a frontier question. Do not put a choice an Accepted ADR already settles back on the frontier. If the `documentation-and-adrs` skill is not installed, write an ADR needed line in the spec and say that you did it inline.
Before the frontier closes, read the ADRs in the directory `uvx --from chewcw-ai-path@latest ai-path decisions` prints that touch this work. Skip a Phase B question when an Accepted ADR, the intent file, the spec text, or code precedent already picks the option. Record the pick as an assumption in the spec. State: `Took <pick> because <evidence>. Reply <other option> to change it.` Keep the ask when two options both stand. Keep it when reversal costs a lot. Keep it for a product preference. If the `documentation-and-adrs` skill is not installed, write an ADR needed line in the spec and say that you did it inline.
Before the frontier closes, read the ADRs in the directory `uvx --from chewcw-ai-path@latest ai-path decisions` prints that touch this work. Skip a Phase B question when an Accepted ADR, the intent file, the spec text, or code precedent already picks the option. Record the pick as an assumption in the spec. State: `Took <pick> because <evidence>. Reply <other option> to change it.` With no live user, put the took line in the report instead. Run no prompt. Keep the ask when two options stand, reversal costs a lot, or it is a product preference. If `documentation-and-adrs` is not installed, write an ADR-needed line in the spec and say so inline.

Ask the whole frontier, numbered, each with your recommended answer. Use one turn if it fits. Use consecutive turns if the list is hard to read:

Render each design question with `uvx --from chewcw-skill-msg@latest skill-msg render grill-to-spec-design-question`.

Word each question so that a plain "yes" accepts your recommendation.

**The body must parse alone.** A question is read once, possibly tomorrow. Use these blocks, in this order, as short paragraphs. Not one dense wall.

1. **What happens today.** Walk the real flow in numbered steps, with a `file:line` on every step that touches code. "The admin route calls `createEnabledGroups.enable` (`src/services/enabled-groups.ts:67`)." Every step must be checkable without asking you, and readable by someone who has never opened this repo. This block is where the research shows. With no code yet, say what does exist — decisions already made, the upstream contract, the current behaviour of whatever this replaces. Never invent a file reference.
2. **What that means today.** One or two lines: why the current behaviour is honest, or where it already hurts. This is the baseline the options get measured against.
3. **Where it breaks.** Name the concrete failure. When two different situations collapse into one visible symptom, say both and what the person on the other end does next. That difference is usually the whole reason the question exists.
4. **The decision.** One line, as a question, in plain words. If it fits in a sentence, do not spend a paragraph on it.
5. **The options.** One letter each, and each carries what it changes plus what it costs. A, B, C is fine here: every option is spelled out in this same message. Even a clearly worse option keeps its cost, so the user sees what you rejected.
6. **Why now.** What gets locked in, broken, or made expensive if this waits.
7. **What each answer looks like.** The concrete result a person sees, per option: a response body, a log line, a file, a screen. Two lines of real output beat a paragraph of description, and a real value from the codebase beats `foo`:

   ```
   B or C: {"error":"PERMANENT","reason":"the assistant must be an administrator of this group"}
   A:      {"error":"PERMANENT","reason":"group is not visible to the assistant"}
   ```

   Skip this block only when the choice has no visible output at all — an internal boundary with no observable difference.
8. **The recommendation.** The Default block names which option, restated in words rather than by letter alone, plus the one reason that decides it. Name what it keeps intact: an existing guard, a module's single job, a test that stays fake-only.

Anything that would change the answer belongs in the body. If the body argues for one option, it has failed as a question.

**A recommendation is a researched claim, not a first guess.** Otherwise one follow-up reverses it. That burns their trust and a turn.

Before a question goes out, gather what its recommendation depends on:

- **Read the code it touches.** The real file, not your memory of it.
- **Check the library or API.** Actual signature, version, and behaviour on the error path.
- **Look for prior art.** Something in the repo may already solve this, and then the question changes.
- **Run it if cheap.** A five-second command beats a paragraph of speculation.
- **If a fact is out of reach, dispatch a sub-agent and hold that question.** Never send a recommendation whose basis is still in flight. Keep asking the rest of the frontier. Only questions downstream of that fact wait.

Then show what the recommendation stands on, in one line:

```
- B: Log the JID with the message, because `enableGroup` takes a JID and the operator has no
  other way to get one. Today's log line prints the subject only (`src/groups/enable.ts`).
```

No evidence line means guess. If you must send a guess, add `(unverified)` after the letter. A guess is allowed. A guess dressed as a checked fact is not.

**When the user pushes back, do not fold on contact.** Two cases, and only two:

- **They gave a fact you did not have.** Update immediately and say what changed. For example: the group call accepts the subject too, so the JID is not the only path.
- **They only expressed doubt.** Hold the recommendation and restate the evidence: "nothing new came in, the log line still needs the JID. What am I missing?" Doubt you cannot settle from what you know is a signal to research, not to reverse.

Reversing because a user questioned you teaches them your recommendations are noise. Reversing because a fact changed is the whole point. If you already reversed on doubt alone, say so and re-open the question with the research done.

**Write in simple English.** Short sentences, common words, one idea each. Expand an abbreviation the first time. Prefer the plain word: "keeps track of" over "maintains state for", "sends" over "dispatches". Prefer project vocabulary from the code. Give an identifier or error code its plain meaning first. If you would need a glossary to read your own question, rewrite the question.

**Keep a turn to about six questions.** Past that, group them under headings by branch:

```
### Storage
**Q1:** …
**Q2:** …

### Failure handling
**Q3:** …
```

If the grouped list is still too long, use consecutive turns. What matters is order:

- A question whose prerequisite is settled goes out as early as it can be read.
- A question whose prerequisite is unanswered waits for its answer, this turn or next.
- Never hold a question back just to keep a turn short.

A grouped frontier past about eight questions is not a formatting problem: the topic is more than one spec. Say so, and propose which part to spec first.

**Never point outside the current message.** Letters labelling the options of one question are fine, because the reader sees them right there. What is banned is a reference to something not in this message: `(a)` from an earlier round, `Option C` from a previous question, `as covered above`, `Q3's answer`. The user cannot resolve those without scrolling, and neither can an agent reading the spec a week later. Restate in a clause that stands on its own:

- Dead: "that log line is deliverable (a) of discovery."
- Alive: "That log line is the whole discovery mechanism. An operator pastes the JID from it into the enable call. A message that only says 'group not enabled', with no JID, leaves them nothing to paste."
- Dead: "keep B, as we agreed."
- Alive: "keep the check in the enable service, as we agreed."

A recommendation restates what it picks in words, not by letter alone.

**Self-check before sending:** cover the previous message and read each question. If it cannot be answered from itself, it is not finished.

Then wait. Their answers push the frontier outward. Recompute it and ask the next round. A question that depends on one still open belongs to a later round.

**Apply the 0.8 rule to every answer in the round.** When the answers come back:

- Replay the settled decisions in one short list, so the user sees what you took from their words.
- State a confidence number for each answer you are acting on. Where one sits below 0.8, ask that single follow-up now, before computing the next frontier.
- A round is answered only when every answer is explicit and above 0.8. A partly answered round is still open, even if most questions came back clear.
- A question back on any item is not an answer to it. Answer it, then repeat that item, revised. Do not close the item because the user replied to it.

**Useful frontier branches:**

- Where the seam goes, and whether an existing seam already sits higher.
- The module boundary: what owns the state, what only reads it.
- Data shape and migration, if storage changes.
- Behaviour on failure, empty input, and concurrent use.
- What the tests exercise, and which existing test is the prior art.
- What is explicitly out of scope.

**Done when the frontier is empty.** Every branch visited, nothing silently assumed.

**Gate B.** Same two conditions as Gate A: a plain go, and a stated confidence above 0.8 that the tree is closed. One line first, then ask:

Render the gate with `uvx --from chewcw-skill-msg@latest skill-msg render grill-to-spec-spec-gate`, passing `decisions`, `confidence`, and `loose` when something is still uncertain.

A yes here is the last cheap moment to catch a wrong reading. A no sends you back to the frontier, not into the spec.
**Gate B.** Gate A and Gate B stay explicit yes gates. When confidence is above 0.8 and nothing is loose, write the draft spec without the `grill-to-spec-spec-gate` ask. Run every line in `references/gate.md`. A failed gate parks as today. State: `Took <pick> because <evidence>. Reply <other option> to change it.` When confidence is low or loose points remain, render the gate ask as today with `uvx --from chewcw-skill-msg@latest skill-msg render grill-to-spec-spec-gate`. Pass `decisions`, `confidence`, and `loose` when something is uncertain. A no sends you back to the frontier, not into the spec.
**Gate B.** Gate A and Gate B stay explicit yes gates. When a live user is present, confidence is above 0.8, and nothing is loose, write the draft spec without the `grill-to-spec-spec-gate` ask. With no live user, this skip does not run. Run every line in `references/gate.md`. A failed gate parks. State: `Took <pick> because <evidence>. Reply <other option> to change it.` When confidence is low or loose points remain, render the gate ask with `uvx --from chewcw-skill-msg@latest skill-msg render grill-to-spec-spec-gate`. Pass `decisions`, `confidence`, and `loose` when something is uncertain. A no sends you back to the frontier, not into the spec.

## Phase C — Spec

Write no implementation code in this phase.

**Two source modes.** *Written here* means Phase A and Phase B just ran. *Transcribed* means an earlier conversation settled the design. No file exists yet in that mode. Step 2 still runs. Write only decisions that conversation stated. Invent no decision. Leave a gate line unanswered when the conversation did not answer it.

1. **Ground it in the repo.** Read the code the spec touches. Resolve real paths, build and test commands, existing patterns. The template omits file paths on purpose. *Seams* and *Testing Decisions* still need real names.
2. **Check the seams with the user** in one short round. Existing seam before new seam. Highest seam that works. Fewest seams wins. The ideal number is one. If this changes anything from Phase B, say so.
3. **Write the spec.** Render the skeleton with `uvx --from chewcw-artefact@latest artefact format --kind spec --target file`. Fill it from `references/spec-format.md`, which holds the writing rules.
4. **Self-review, then fix inline.** Placeholders and TBDs. Sections that contradict. Scope too wide for one plan. Any requirement a stranger could read two ways. Names that only make sense to someone who sat in this conversation: no "Option C", no reusing the repo's reserved words for your own sequencing.
5. **Write the file** into the directory `uvx --from chewcw-ai-path@latest ai-path specs` prints, named `YYYY-MM-DD-HHMMSS-<topic>-design.md`, with the frontmatter that file describes, `status: draft`. Set `intent: <slug>@<rev>` from the intent file loaded in Phase A when the work has one. Omit the field only when no intent file exists. Do not add `.ai/` to `.gitignore`. The user decides whether to commit.
6. **Run the gate** in `references/gate.md`. Every line, with the answer it came from. A miss is a park, not a shrug. Write the verdict into the frontmatter: `gate: passed` with `status: ready`, or `gate: failed — <line>: <what is missing>` with `status: needs-triage`. On a pass, also set any backing draft ADR status to Accepted. On a fail, leave that ADR status at Proposed.

   On a pass, pass each newly settled term to the `glossary` skill. If the glossary skill is not installed, add the row to `docs/glossary/GLOSSARY.md` directly and say so.

   In transcribed mode, one missing line that only the user can answer gets one question. Then run the gate again. Two or more missing lines mean the conversation did not settle the spec. Write the draft with `gate: failed` and route to the full path.

7. **Stop at the file.** This skill does not publish. It runs no `publish-spec` and no move to `agent:plan`. The file is the deliverable, and `spec-to-issue` files it.

   One move is allowed, and only on the miss path. When the run started from a ticket and a gate line missed, park the ticket so the claim is released:

   ```bash
   uvx --from chewcw-work-queue@latest work-queue move --issue <n> --to human:triage --reason "gate failed: <line>"
   ```

   On the all-pass path the claim stays on the ticket. `spec-to-issue` releases it when it moves the rung.
8. **Report** with `uvx --from chewcw-skill-msg@latest skill-msg render grill-to-spec-design-closed`, passing `spec_path` and `gate_verdict`. Name no issue number on the no-ticket path, because there is none yet. Name the issue number on the revise path.

If `$asd-ste100` is available, read it first and apply Strict mode to requirements and procedures, STE-flavored mode to prose. Preserve facts, conditions, scope, certainty, and exact values. Keep code, commands, and paths unchanged.

### Spec template

The queue is `work-queue`, run through uvx.

Run with uvx first, no local install needed. Check with
`uvx --from chewcw-work-queue@latest work-queue --version`, and include that version in your report:

    uvx --from chewcw-work-queue@latest work-queue docs

The labels, gates and drift rules are printed by `uvx --from chewcw-work-queue@latest work-queue docs`.

**Where the file goes.** The directory belongs to the `ai-path` command, not to you. Run it and
use what it prints:

    uvx --from chewcw-ai-path@latest ai-path specs

Check: `uvx --from chewcw-ai-path@latest ai-path --version`. Kinds: `specs`, `plans`, `sdd`, `inbox`, `intent`, `retros`, `out-of-scope`, `scratch`.
`uvx --from chewcw-ai-path@latest ai-path docs` prints the map.

`references/spec-format.md`, and a vendored copy lives in the `spec-from-issue` skill under the same relative path. Keep both in sync. Read it rather than recalling it: the frontmatter fields are what `uvx --from chewcw-work-queue@latest work-queue verify` reads.

### Readiness gate

The lines are in `references/gate.md`. Here you have a human to answer them. `spec-from-issue` has only a citation.

- **All pass** → `status: ready` and `gate: passed`, written together. The file is then ready for `spec-to-issue`.
- **Any miss** → `status: needs-triage` and `gate: failed — <line>: <what is missing>`, and name the failing line to the user in one sentence. When the run came from a ticket, park it with step 7's `move`.

Never publish a spec whose gate missed, and never leave `gate: failed` under `status: ready`. A later run reads the marker and the status to decide whether the rung is done.

A spec still being questioned in the last round is a legitimate output. A green label on one is not.

### Publishing

Not this skill's step. `spec-to-issue` runs the search, picks the shape, sets the kind, publishes, and moves the rung to `agent:plan`. Its own `SKILL.md` holds that contract.

This skill's job ends when the file says `status: ready` and `gate: passed`. A file that stops there is a finished spec waiting for its ticket. It is not drift.

### Handoff

The next step is `spec-to-issue`, on the file just written. That skill publishes the file and moves the rung. After it, `writing-plans` reads the spec file and writes `YYYY-MM-DD-HHMMSS-<feature-name>/` under `uvx --from chewcw-ai-path@latest ai-path plans`.

The `## Further Notes` close-out command runs `move --to agent:build` with the sealed plan. Whichever skill publishes writes it. A spec this skill wrote gets it from `spec-to-issue`. Drift is detected centrally by `uvx --from chewcw-work-queue@latest work-queue verify`, not by a per-skill scan.

## Red flags

- Two questions in one message during Phase A, or a Phase A question with no hypothesis.
- Wrote code or a plan — or ran another skill — after naming a different rung.
- Started Phase A with no FIT line, or with no answer to the fit question.
- Treated the slash-command argument as an order that overrides the phase order.
- A Phase A question with no "what it turns on", so the user has to open the repo to answer.
- An option with no consequence, or one that names its upside and hides its cost.
- A confidence number under 70% with no reason attached.
- Entering Phase B before an explicit intent yes.
- Asking the user for a fact you could have read from the repo.
- A question body under about two sentences, where the content lives only in the recommendation.
- A question that is one dense paragraph: no numbered walk of today's behaviour, no file references, no separate options.
- An option listed without its cost or without what changes once it is picked, or the recommendation carrying a letter and no words.
- A decision with a visible output and no example of what each answer looks like.
- A question that refers to an earlier answer by letter, number, or "the above", or that only parses with the previous message uncovered.
- A shape, format, or wording question with no example, when one line would have settled it.
- Jargon, invented shorthand, or an abbreviation used before it is expanded.
- A turn far past six questions as one unbroken list, or a question held back just to shorten a turn.
- A recommendation with no evidence line, or one reversed on the first follow-up before any new fact arrived.
- Accepting "scalable", "clean", "modern", or "the standard way" as a goal.
- A spec with no Out of Scope section, or one whose file paths crept into Implementation Decisions.
- Publishing from this skill. Creating an issue here belongs to `spec-to-issue`, on a finished file.
- Handing off a file that does not carry `status: ready` and `gate: passed` together.
- A park that is not a park. The only move this skill runs is `--to human:triage`, on a missed line.
- A `ready` status under a `gate: failed` line. That pair is a failed draft wearing the label of a finished one.
- Advancing with a confidence under 0.8, or with no number stated at all.
- Advancing because the user replied rather than because they answered, including after a question-back, a restatement of your question, or a bare "ok".
- A question that ended in a question mark from the user being counted as agreement with the guess it interrupted.
- Calling a round answered when one answer was unclear, or carrying a guessed reading into the next question.
- Re-opening what the intent file or the ticket already settled, or pulling a second scope into a one-ticket spec.
- Re-interviewing a spec the conversation already settled.
- Filling a gap in a transcribed spec with a decision nobody stated.
- Speccing while the intent says `triage: open`, or against a revision older than the file's.
- Splitting a spec to make it "fit" instead of telling the user the scope is too big.
- Reporting done with no file path, no gate verdict, or no mention of `spec-to-issue`.

## Verification

- [ ] A FIT line (or an answer to the fit question) opened the run, before any tool call that writes
- [ ] A shape other than Feature was routed in one line and the turn ended there
- [ ] The intent file and any ticket were loaded before Phase A, with no settled decision re-asked
- [ ] Spec frontmatter records `intent:` when an intent file exists, and omits it only when none exists
- [ ] Phase A opened with a hypothesis and confidence number, then one question at a time with a guess
- [ ] Every question carried what its answer depends on, written for someone who has never seen the repo, and fit on one screen
- [ ] A want-vs-should-want probe ran against a convention-signaling answer
- [ ] The restate covered Outcome, User, Why now, Success, Constraint, Out of scope
- [ ] Every advance followed an explicit answer plus a stated confidence above 0.8
- [ ] Every reply was sorted by Rule 6. No question or round-closed item was closed without the user stating a position on it
- [ ] Each question the user answered back with a question of their own was answered, then asked again
- [ ] An explicit yes arrived before Phase B
- [ ] Each Phase B body walked today's flow in numbered steps with `file:line`. It then gave the failure, the decision, lettered options with costs, why now, and the visible result per option
- [ ] Each question parsed alone, in simple English, with an example where it helped
- [ ] Every recommendation carried its evidence or was marked unverified, and none reversed without a new fact
- [ ] The frontier emptied. Gate B got an explicit go or the live high-confidence skip ran
- [ ] A transcribed run skipped Phase A and Phase B, and invented no decision
- [ ] Seams were checked with the user, and the spec self-review findings were fixed inline
- [ ] The readiness gate ran, and its verdict sits in the file's `status:` and `gate:` lines
- [ ] No `publish-spec` ran here, and the file is the deliverable
- [ ] A missed gate line parked a claimed ticket, and nothing else moved the rung
- [ ] The report named the file path, the gate verdict, and `spec-to-issue` as next

## Next skill

- If the gate passes with `status: ready` and `gate: passed`: `spec-to-issue` - pass the spec file path. It publishes the file and moves the rung.
- If any gate line fails: stop here. Fix the line in this skill. Do not hand off a draft.
