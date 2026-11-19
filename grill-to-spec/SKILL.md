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

Dropped from the sources: `to-spec`'s "do NOT interview" rule — the interview is the point. `grilling`'s "confirm before acting" becomes the Phase C gate.

**Files**

- `scripts/publish_spec.sh` — `search`, `publish`, `recover`, `close-loop`, `scan`. Usage and contract: `references/issue-publishing.md`.
- `references/issue-publishing.md` — the issue contract, markers, labels, commands, failure cases.
- `evals/evals.json` — behavioural cases; `evals/eval_set.json` — trigger set for `run_eval.py`.

## When to use

- A feature ask with no spec and no plan: "add X", "make Y faster", "build me Z".
- The user explicitly invokes: "grill me", "interview me", "stress-test my thinking", "are we sure?".
- The user wants a spec that another agent will pick up from a GitHub issue.

**When NOT to use:**

- The idea is product-level and no boundary is agreed. Use `intent-to-scopes` first, then come back with one `ready-to-spec` ticket.
- One file, obvious fix, no decisions left open.
- A spec already exists. Go to `ccw-superpowers:writing-plans` or `to-spec-plan`.
- The user wants implementation now.
- No live user. In CI, `/loop`, or an autonomous run, report the missing answers as a blocker. Do not guess.

**One specification per run.** A `ready-to-spec` ticket gets that ticket and nothing else. A second scope appearing mid-interview goes back to `intent-to-scopes`.

## Rules that override everything

1. **Phase A asks one question at a time. Phase B asks a numbered frontier.** Never mix the shapes. Batching early invites skim-reading; one-at-a-time late wastes rounds on already-unblocked questions.
2. **Facts are yours. Decisions are theirs.** Filesystem, tools, docs, repo state: look it up or dispatch a sub-agent. Never ask the user for something you can find. Never decide something that is their call.
3. **Two gates, both explicit.** No Phase B before the intent yes. No Phase C before the design go. "Sounds good", "whatever you think", and silence are not yes.
4. **Nothing is silently assumed.** A decision you made for them and never said out loud is a bug. Say it in one line and let them correct it.
5. **The 0.8 rule: no advance below 0.8.** Before moving to the next question, the next round, or the next phase, two things must both hold:
   - the user's last answer was **explicit** — not "ok", "sure", "sounds good", "whatever you think", or silence;
   - your own **confidence in your reading of that answer is stated as a number and is above 0.8.**

   Below 0.8, do not advance. Ask one clarifying question about the part you cannot pin down, then state the new number. An answer you had to guess at is not an answer, and building the next question on a guess is how a whole round goes wrong.

   State the number plainly each time: `CONFIDENCE: ~85% — the retry policy is still unclear, but the trigger is fixed.` A number you would not defend is worse than no number.

## Asking So the User Can Decide

Every question here exists for one reason: the user has to make a call that is theirs, not yours. They may never have opened this repo, and they will not open it to answer you. So the question carries what the answer depends on, written for someone who has never seen the code.

A question with room for it carries these, as short blocks:

- **What changes depending on the answer.** Without it, the question is curiosity, not a decision.
- **The fact it turns on.** Current behaviour, the constraint, the file that holds the check — restated in the question, with `file:line` when it is real code. Never a citation to an earlier turn.
- **Each option's consequence.** What the user gets, what it costs, and what gets locked in once they pick. An option with a named upside and no downside is a sales pitch, not a choice.
- **Your guess, and the alternative.** A claim they can correct in three words, and the other answer they might mean.
- **A recommendation**, so they can answer in a word instead of writing a paragraph. In Phase A the guess is the recommendation; in Phase B, the ➡️ line.

Enough to decide, no more. A question that needs two screens is either two questions or a decision you should have made and told them about. Tokens spent on a question the user cannot answer are wasted; so are tokens spent on detail they did not need to choose.

Phase A uses the short form below: four lines, one question. Phase B uses the long form, because a boundary decided wrong costs a whole spec.

## Phase A — Intent, one question at a time

Cheapest place to find the gap between what they asked for and what they want. Once a spec exists, they will rationalize the wrong thing into a good enough thing.

**Step 0. Load what is already settled.** Before the first question:

- From a `ready-to-spec` ticket: read its **Outcome** and **Boundary** sections, plus the intent file it links. Those are settled; do not re-ask.
- An intent file at `.ai/intent/<slug>.md` is one read, whole.
- Check the ticket's **Depends on** list. A blocker still open means stop and say so.
- Check the intent frontmatter against the ticket's pointer. `triage: open` means stop: a revision landed and its downstream artifacts are not triaged. A file `revision` higher than the ticket's record means the ticket may be stale — stop and report. Do not spec against a revision whose effects you cannot see.
- The revision read here is the one the spec records.

Phase A covers only what the slice leaves open. Product-level questions belong in `intent-to-scopes`. If a settled decision looks wrong, say so in one line and ask whether to fix the intent first; do not bend the spec around it quietly.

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

**Step 3. Watch for want vs. should-want.** Probe when the answer is best-practice talk, convention ("the standard way"), or a buzzword used as a goal ("scalable", "modern", "robust"):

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

Ask the whole frontier, numbered, each with your recommended answer. One turn if it fits; consecutive turns if the list is hard to read:

````
❓ **Q2** — **<the decision, asked as a question>**

**What happens today**
1. <step, with file:line>
2. <step, with file:line>

<one or two lines: what that means today>

**Where it breaks**
<the concrete failure, and the two different situations that look the same>

**The options**
- **A.** <what it changes>. Cost: <what it gives up>.
- **B.** <what it changes>. Cost: <what it gives up>.

**Why now**
<what gets locked in if this waits>

**What each answer looks like**
```
B: <real output>
A: <real output>
```

**➡️ B** — <the reason, in words, and what it keeps intact>
````

Word each question so that a plain "yes" accepts your recommendation.

**The body must parse alone.** A question is read once, possibly tomorrow, with the earlier messages scrolled away. Use these blocks, in this order, as short paragraphs. Not one dense wall, and not a heading with the real content parked in the recommendation.

1. **What happens today.** Walk the real flow in numbered steps, with a `file:line` on every step that touches code. "The admin route calls `createEnabledGroups.enable` (`src/services/enabled-groups.ts:67`)." Every step must be checkable without asking you, and readable by someone who has never opened this repo. This block is where the research shows. With no code yet, say what does exist — decisions already made, the upstream contract, the current behaviour of whatever this replaces. Never invent a file reference.
2. **What that means today.** One or two lines: why the current behaviour is honest, or where it already hurts. This is the baseline the options get measured against.
3. **Where it breaks.** Name the concrete failure. When two different situations collapse into one visible symptom, say both and what the person on the other end does next — that difference is usually the whole reason the question exists.
4. **The decision.** One line, as a question, in plain words. If it fits in a sentence, do not spend a paragraph on it.
5. **The options.** One letter each, and each carries what it changes plus what it costs. A, B, C is fine here: every option is spelled out in this same message. Even a clearly worse option keeps its cost, so the user sees what you rejected.
6. **Why now.** What gets locked in, broken, or made expensive if this waits.
7. **What each answer looks like.** The concrete result a person sees, per option: a response body, a log line, a file, a screen. Two lines of real output beat a paragraph of description, and a real value from the codebase beats `foo`:

   ```
   B or C: {"error":"PERMANENT","reason":"the assistant must be an administrator of this group"}
   A:      {"error":"PERMANENT","reason":"group is not visible to the assistant"}
   ```

   Skip this block only when the choice has no visible output at all — an internal boundary with no observable difference.
8. **The recommendation.** ➡️ Which option, restated in words rather than by letter alone, plus the one reason that decides it. Name what it keeps intact: an existing check, a module's single job, a test that stays fake-only.

Anything that would change the answer belongs in the body, not the recommendation. If the body already argues for one option, it has failed as a question.

**A recommendation is a researched claim, not a first guess.** Otherwise: you recommend, the user asks one follow-up, and you reverse, because the fact was never checked. That burns their trust and a turn.

Before a question goes out, gather what its recommendation depends on:

- **Read the code it touches.** The real file, not your memory of it.
- **Check the library or API.** Actual signature, version, and behaviour on the error path.
- **Look for prior art.** Something in the repo may already solve this, and then the question changes.
- **Run it if cheap.** A five-second command beats a paragraph of speculation.
- **If a fact is out of reach, dispatch a sub-agent and hold that question.** Never send a recommendation whose basis is still in flight. Keep asking the rest of the frontier; only questions downstream of that fact wait.

Then show what the recommendation stands on, in one line:

```
➡️ Log the JID with the message, because `enableGroup` takes a JID and the operator has no
other way to get one — today's log line prints the subject only (`src/groups/enable.ts`).
```

No evidence line means guess. If you must send a guess, mark it `➡️ (unverified)`. A guess is allowed; a guess dressed as a checked fact is not.

**When the user pushes back, do not fold on contact.** Two cases, and only two:

- **They gave a fact you did not have.** Update immediately and say what changed: "you're right, `enableGroup` accepts the subject too, so the JID is not the only path."
- **They only expressed doubt.** Hold the recommendation and restate the evidence: "nothing new came in, the log line still needs the JID. What am I missing?" Doubt you cannot settle from what you know is a signal to research, not to reverse.

Reversing because a user questioned you teaches them your recommendations are noise. Reversing because a fact changed is the whole point. If you already reversed on doubt alone, say so and re-open the question with the research done.

**Write in simple English.** Short sentences, common words, one idea each. Expand an abbreviation the first time. Prefer the plain word: "keeps track of" over "maintains state for", "sends" over "dispatches". Project vocabulary that already appears in the code is preferred; invented shorthand is not. An identifier, an enum value, or an error code gets its plain meaning the first time it appears: `PERMANENT` — the code that carries a reason, the one operators actually read. If you would need a glossary to read your own question, rewrite the question.

**Keep a turn to about six questions.** Past that, group them under headings by branch:

```
### Storage
❓ **Q1** …
❓ **Q2** …

### Failure handling
❓ **Q3** …
```

If even the grouped list is too long to read comfortably, use consecutive turns. One turn or three is the user's preference, not a correctness rule. What matters is order:

- A question whose prerequisite is settled goes out as early as it can be read.
- A question whose prerequisite is unanswered waits for its answer, this turn or next.
- Never hold a question back just to keep a turn short.

A grouped frontier past about eight questions is not a formatting problem: the topic is more than one spec. Say so, and propose which part to spec first.

**Never point outside the current message.** Letters labelling the options of one question are fine, because the reader sees them right there. What is banned is a reference to something not in this message: `(a)` from an earlier round, `Option C` from a previous question, `as covered above`, `Q3's answer`. The user cannot resolve those without scrolling, and neither can an agent reading the spec a week later. Restate in a clause that stands on its own:

- Dead: "that log line is deliverable (a) of discovery."
- Alive: "that log line is the whole discovery mechanism: an operator pastes the JID from it into the enable call, so a message that only says 'group not enabled' with no JID leaves them nothing to paste."
- Dead: "keep B, as we agreed."
- Alive: "keep the check in the enable service, as we agreed."

A recommendation restates what it picks in words, not by letter alone.

**Self-check before sending:** cover the previous message and read each question. If it cannot be answered from itself, it is not finished.

Then wait. Their answers push the frontier outward. Recompute it and ask the next round. A question that depends on one still open belongs to a later round.

**Apply the 0.8 rule to every answer in the round.** When the answers come back:

- Replay the settled decisions in one short list, so the user sees what you took from their words.
- State a confidence number for each answer you are acting on. Where one sits below 0.8, ask that single follow-up now, before computing the next frontier.
- A round is answered only when every answer is explicit and above 0.8. A partly answered round is still open, even if most questions came back clear.

**Useful frontier branches:**

- Where the seam goes, and whether an existing seam already sits higher.
- The module boundary: what owns the state, what only reads it.
- Data shape and migration, if storage changes.
- Behaviour on failure, empty input, and concurrent use.
- What the tests exercise, and which existing test is the prior art.
- What is explicitly out of scope.

**Done when the frontier is empty.** Every branch visited, nothing silently assumed.

**Gate B.** Same two conditions as Gate A: a plain go, and a stated confidence above 0.8 that the tree is closed. One line first, then ask:

```
Design tree is closed. <N> decisions settled. CONFIDENCE: ~<n>% — <what still feels loose, if anything>
Write the spec now? (yes / change something)
```

A yes here is the last cheap moment to catch a wrong reading. A no sends you back to the frontier, not into the spec.

## Phase C — Spec

Write no implementation code in this phase.

1. **Ground it in the repo.** Read the code the spec touches. Resolve real paths, build and test commands, existing patterns. The template omits file paths on purpose; *Seams* and *Testing Decisions* still need real names.
2. **Check the seams with the user** in one short round. Existing seam before new seam. Highest seam that works. Fewest seams wins; the ideal number is one. If this changes anything from Phase B, say so.
3. **Write the spec** with the template below.
4. **Self-review, then fix inline.** Placeholders and TBDs. Sections that contradict. Scope too wide for one plan. Any requirement a stranger could read two ways. Names that only make sense to someone who sat in this conversation: no "Option C", no reusing the repo's reserved words for your own sequencing.
5. **Write the file** to `.ai/specs/YYYY-MM-DD-<topic>-design.md`. Do not add `.ai/` to `.gitignore`; the user decides whether to commit.
6. **Publish** with `scripts/publish_spec.sh`. Contract and commands: `references/issue-publishing.md`.
7. **Carry the close-out instruction inside the spec.** Publish leaves the issue at `ready-for-agent`, and this skill cannot clear it: the plan does not exist yet. So the spec must say who clears it and how. Add to `## Further Notes`:

   `Issue #<n>: after the plan exists, run scripts/publish_spec.sh close-loop --issue <n> --plan <plan dir>/00-index.md`

   The planner reads the spec, so the instruction travels with it. Prose in a chat does not.
8. **Report** the file path and issue URL, one line each, the `close-loop` command for this issue, and the next skill: `ccw-superpowers:writing-plans`.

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
When the spec was published: the issue number, and the close-loop command to
run once the plan exists.
```

### Readiness gate

`ready-for-agent` is a claim, not a stamp:

> An agent with zero context can start a plan from this issue alone, without asking anyone anything.

Every line must hold before publishing:

- [ ] Gate A passed with an explicit yes. Not "sounds good", not "ok".
- [ ] Nothing contradicts the linked intent: no refusal broken, no non-negotiable traded, no out-of-scope work pulled in. If the intent had to change, it changed first and the user saw it.
- [ ] The spec records the intent revision it was written against, and that revision was current at the start of the run.
- [ ] Phase B frontier empty. No open question survives in the spec.
- [ ] Every user story is testable. No "and it should feel nice".
- [ ] The Solution names the outcome, including how it is known to have worked.
- [ ] Seams agreed and named.
- [ ] No TBD, no "to be decided later", no placeholder in any section.
- [ ] Scope fits one plan. More than about 12 tasks means split it, per `writing-plans`.
- [ ] Self-review ran and its findings were fixed.

**All pass → `spec` + `ready-for-agent`. Any miss → `spec` + `needs-triage`,** `status: needs-triage` in the frontmatter, and the failing line named to the user in one sentence. A spec still being questioned in the last round is a legitimate output; a green label on one is not.

The common real miss is the last but one: a good interview can still produce something too big for one plan. That is a scope signal, not a defect. Split it in Phase B and spec one part.

### Publishing

Run `scripts/publish_spec.sh` from the repo. Resolve the target first: an issue the user named beats a search, and a search beats creating one. An existing issue gets the spec as a marked comment with its body untouched.

```bash
scripts/publish_spec.sh search "group enable logging"
scripts/publish_spec.sh publish --spec .ai/specs/2026-01-01-x-design.md --topic x --gate pass --issue 12
scripts/publish_spec.sh publish --spec .ai/specs/2026-01-01-x-design.md --topic x --gate pass --new --dry-run
```

`references/issue-publishing.md` covers the marker, the label moves, the 65536-byte limit, and what to do when `gh` is missing or the repo is not GitHub. Read it before the first publish in a session.

### Handoff

Downstream is `ccw-superpowers:writing-plans`, which reads the spec file and writes `.ai/plans/YYYY-MM-DD-<feature-name>/`.

```bash
gh issue list --label ready-for-agent --state open --json number,title,url
scripts/publish_spec.sh recover --issue 12 > .ai/specs/2026-01-01-x-design.md
scripts/publish_spec.sh close-loop --issue 12 --plan .ai/plans/2026-01-01-x/00-index.md
```

`close-loop` moves the issue to `planned`. It runs after the plan exists, so this skill cannot perform it; that is why step 7 writes the command into the spec, where the planner will read it.

Nothing guarantees a later agent remembers, so the state is also checkable at any time. `scan` lists issues still at `ready-for-agent` that already carry a `Plan:` comment — planned twice, exactly what the label exists to prevent:

```bash
scripts/publish_spec.sh scan          # report drift
scripts/publish_spec.sh scan --fix    # relabel them
```

Run `scan` when you pick up work from the queue, and mention it if you leave a spec behind. Detection is by the `Plan:` comment, so a plan that was written but never recorded stays invisible — which is the reason step 7 exists.

## Red flags

- Two questions in one message during Phase A, or a Phase A question with no hypothesis.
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
- Publishing before Gate B, creating a new issue when an open one covers the topic, or overwriting an issue body.
- A spec comment with no marker, or a re-run that stacks a second identical spec.
- `ready-for-agent` without the readiness gate. That is the failure the label exists to prevent.
- Advancing with a confidence under 0.8, or with no number stated at all.
- Calling a round answered when one answer was unclear, or carrying a guessed reading into the next question.
- Re-opening what the intent file or the ticket already settled, or pulling a second scope into a one-ticket spec.
- Speccing while the intent says `triage: open`, or against a revision older than the file's.
- Splitting a spec to make it "fit" instead of telling the user the scope is too big.
- Reporting done with no issue number, no file path, or no mention of the next skill.
- Handing off with the issue left at `ready-for-agent` and no close-loop command carried in the spec.

## Verification

- [ ] The intent file and any ticket were loaded before Phase A, with no settled decision re-asked
- [ ] Phase A opened with a hypothesis and confidence number, then one question at a time with a guess
- [ ] Every question carried what its answer depends on, written for someone who has never seen the repo, and fit on one screen
- [ ] A want-vs-should-want probe ran against a convention-signaling answer
- [ ] The restate covered Outcome, User, Why now, Success, Constraint, Out of scope
- [ ] Every advance followed an explicit answer plus a stated confidence above 0.8
- [ ] An explicit yes arrived before Phase B
- [ ] Each Phase B body walked today's flow in numbered steps with `file:line`, then the failure, the decision, lettered options with costs, why now, and the visible result per option
- [ ] Each question parsed alone, in simple English, with an example where it helped
- [ ] Every recommendation carried its evidence or was marked unverified, and none reversed without a new fact
- [ ] The frontier emptied, and Gate B carried a confidence number and got an explicit go
- [ ] Seams were checked with the user, and the spec self-review findings were fixed inline
- [ ] The readiness gate ran, and its result is visible in the issue labels
- [ ] The target was resolved before publishing, and an existing issue kept its body
- [ ] The spec came back out of the issue with one `recover` call
- [ ] The spec's Further Notes carries the issue number and the close-loop command
- [ ] File path, issue URL, that command, and the next skill were all named
