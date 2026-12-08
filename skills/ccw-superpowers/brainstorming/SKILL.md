---
name: brainstorming
description: "You MUST use this before any creative work — creating features, building components, adding functionality, or modifying behaviour — and when someone asks how something should work or what the best way to do it is. Explores user intent, requirements and design through questions before implementation."
compatibility: Requires ai-path 0.3.x on PATH. Install with uv tool install chewcw-ai-path==0.3.0
---

# Brainstorming Ideas Into Designs

Help turn ideas into fully formed designs and specs through natural collaborative dialogue.

Start by understanding the current project context, then ask questions one at a time to refine the idea. Once you understand what you're building, present the design and get user approval.

<HARD-GATE>
Do NOT invoke any implementation skill, write any code, scaffold any project, or take any implementation action until you have presented a design and the user has approved it. This applies to EVERY project regardless of perceived simplicity.
</HARD-GATE>

## Route Instead

This skill explores intent and produces a design. When the destination is
the work-queue pipeline, the specialized skills keep the gates intact:

- Idea is **bigger than one feature** (a product, a rewrite, an unset
  boundary) → `intent-to-scopes` writes the intent and cuts scope tickets.
- One feature that must become a **pipeline spec + issue with the readiness
  gate** → `grill-to-spec` (human-present) or `spec-from-issue` (from an
  existing ticket).
- The idea needs **shaping before any commitment** (divergent options,
  stress-testing) and no spec is wanted yet → `idea-refine`.

Use this skill when the human wants a design conversation with no pipeline
destination, or as the design phase when the human explicitly opts out of
the gates above.

## Anti-Pattern: "This Is Too Simple To Need A Design"

Every project goes through this process. A todo list, a single-function utility, a config change — all of them. "Simple" projects are where unexamined assumptions cause the most wasted work. The design can be short (a few sentences for truly simple projects), but you MUST present it and get approval.

**Where the file goes.** The directory belongs to the `ai-path` command, not to you. Run it and
use what it prints:

    ai-path specs

Install it once if the command is missing, then confirm with `ai-path --version`:

    uv tool install chewcw-ai-path==0.3.0

Where `ai-path` cannot be installed, use `.ai/specs/` and say once that you fell back to it. The
kinds are `specs`, `plans`, `sdd`, `inbox`, `intent`, `retros`, `out-of-scope`, and `scratch`;
`ai-path docs` prints the whole map.

## Checklist

You MUST create a task for each of these items and complete them in order:

1. **Explore project context** — check files, docs, recent commits
2. **Offer the visual companion just-in-time** — NOT upfront. The first time a question would genuinely be clearer shown than described, offer it then (its own message); on approval its browser tab opens for you. If no visual question ever arises, never offer it. See the Visual Companion section below.
3. **Ask clarifying questions** — one numbered question per message, each with a why, options that carry costs, and one marked default that carries your guess (see "Every Question Stands On Its Own")
4. **Propose 2-3 approaches** — with trade-offs and your recommendation; ask for the pick as a numbered question whose default is your recommendation, using the heavier decision body
5. **Present design** — in sections scaled to their complexity, get user approval after each section
6. **Write design doc** — resolve the directory with `ai-path specs`, save `YYYY-MM-DD-<topic>-design.md` in it
7. **Spec self-review** — quick inline check for placeholders, contradictions, ambiguity, scope (see below)
8. **User reviews written spec** — ask user to review the spec file before proceeding
9. **Transition to implementation** — invoke writing-plans skill to create implementation plan

## Process Flow

```dot
digraph brainstorming {
    "Explore project context" [shape=box];
    "Ask clarifying questions" [shape=box];
    "Propose 2-3 approaches" [shape=box];
    "Present design sections" [shape=box];
    "User approves design?" [shape=diamond];
    "Write design doc" [shape=box];
    "Spec self-review\n(fix inline)" [shape=box];
    "User reviews spec?" [shape=diamond];
    "Invoke writing-plans skill" [shape=doublecircle];

    "Explore project context" -> "Ask clarifying questions";
    "Ask clarifying questions" -> "Propose 2-3 approaches";
    "Propose 2-3 approaches" -> "Present design sections";
    "Present design sections" -> "User approves design?";
    "User approves design?" -> "Present design sections" [label="no, revise"];
    "User approves design?" -> "Write design doc" [label="yes"];
    "Write design doc" -> "Spec self-review\n(fix inline)";
    "Spec self-review\n(fix inline)" -> "User reviews spec?";
    "User reviews spec?" -> "Write design doc" [label="changes requested"];
    "User reviews spec?" -> "Invoke writing-plans skill" [label="approved"];
}
```

**The terminal state is invoking writing-plans.** Do NOT invoke frontend-design, mcp-builder, or any other implementation skill. The ONLY skill you invoke after brainstorming is writing-plans.

## Every Question Stands On Its Own

A question exists to get one thing: a decision that belongs to the user. They may never have seen this codebase, and they will not open it to answer you. So the question carries what the answer depends on — the current behaviour, what each option costs, what it locks in — written out here, not cited from three messages ago.

Two rules deliver that. Every question carries an **ID and a default**, so an unclear reply resolves instead of stalling. And every question carries its **own context**, so it reads correctly with nothing above it. This holds for clarifying questions, approach picks, section approvals, the spec review gate, and the visual companion offer.

Enough to decide, no more. One screen per question, and one question per screen. If it needs two screens, it is two questions — sent one message apart — or a decision you should have made and stated in one line.

### The shape

> **Q3 — Where should the spec live?**
>
> **Why I am asking:** this path goes into every command you run later, and moving it afterwards means editing them all.
>
> - **A) the configured specs directory** (`ai-path specs`) — next to the existing specs, so nothing else has to change. Cost: none.
> - **B) `docs/specs/`** — groups specs with the rest of the docs. Cost: you set `specs = docs/specs` in `.ai-paths`, and anything that reads the default misses them.
> - **C) somewhere else** — name the path. Cost: nothing sits next to it yet.
>
> **If I am wrong:** you may want one spec folder per module, next to the code it describes.
>
> Default: **A**, because it keeps new specs next to the existing ones.

Each block is one short line unless it needs two:

- **Why I am asking** — what changes depending on the answer. A question with no consequence is one you should have decided yourself; decide it, and say that in one line.
- **The options** — at least two, lettered, each with what it gets the user and **what it costs**: the work it adds, what it breaks, or what they lose. An option with no cost reads as filler, and the user skips it.
- **If I am wrong** — the other plausible answer, named so it can be picked. Skip this block only when no second answer is plausible.
- **Default** — exactly one option, plus the reason. The reason is what lets the user override it in three words.

**The recommendation appears once, and last.** The default *is* your guess — say it there and nowhere else. Written twice, the two can drift apart and hand the user two answers to choose between, neither of them final. Options come before the default for the same reason: a guess read first becomes a filter over the list rather than a claim about it, and if it names a letter it points at something the reader has not reached yet.

**When nothing can be lettered** — the answer is free text, not one of a few choices — replace the options and the default with **My guess:** `<the answer>, because <the fact it stands on>`. That guess is the default: an unclear reply resolves to it, and saying which one you took is how the user corrects it. The user corrects a claim in three words; a blank question gets an essay, or nothing.

### IDs and defaults

- Number questions Q1, Q2, Q3 in the order you ask them, across the whole session. Never renumber, never reuse an ID, never end a message on an unnumbered question.
- Mark exactly one default. For a genuinely open question, the last option is "something else — tell me", and the default is still the option you would pick.
- Yes/no questions follow the same shape: A) yes, B) no, one of them default.
- Every ID in the examples below stands for whatever number comes next in your session. Copy the shape, not the number.

### Words that survive a second read

- **Restate, never cite.** No "as we said above", no "option C from earlier", no "Q2's answer". A letter or number from a previous message is an address the reader can no longer look up. Write the fact out again in a clause.
- **Plain words.** Expand a term the first time it appears. Prefer the plain word: "keeps track of" over "maintains state for". Vocabulary that already exists in the code beats shorthand you invented a minute ago.
- **One idea per line.** Two facts behind one comma get skimmed as one fact. Air between blocks.
- **Say how the options differ**, in words, when they look alike. If two options collapse to the same thing, they are one option.

### Self-check before sending

Cover the previous message and read this one alone. Four questions:

- Can it be answered from itself? If it needs the scroll-back, restate the missing fact.
- Can the user tell what changes depending on their answer? If not, the "why" is missing.
- Is one option already the obvious pick because it carries no cost while the rest carry pain? Fix the costs, not the default.
- Does it ask exactly one thing? Everything after the default line is the next message, not this one.

Then send one question and wait.

### One question, then stop

A question message ends at its default line. Full stop.

What must not follow:

- **A teaser for the next question** — "Then Q4: the deliverable shape..." — the user is reading one question and being told to also answer another, with none of Q4's context written out.
- **A second question, numbered or not**, in the same message.
- **A summary or recap** of where the conversation stands. Useful to you, not to a reader answering one question.

The message you have queued is Q4. It is the strongest message you have, because the answer just given is its context, and you can write that context out properly. Both of those are lost if you bolt it onto the current question. Hold it, wait, then send it as its own message with its own shape.

### When the question is a real decision

Some questions cost more than a line: an approach pick, a design section, a seam. These get the heavier body — what happens today (with `file:line` where code exists), where that breaks, the options with their costs, what each answer looks like for the user, then your recommendation and the fact it stands on. A recommendation with no evidence is a guess; mark it `➡️ (unverified)` when you could not check it.

That body is worth a page when the decision is lasting. Do not spend it on "what should this be called".

### Resolving the reply

Read it against the options before doing anything else.

- **Names or describes an option** (`B`, `2`, "the second one", "docs/specs") — take it. If the user invents an option you did not list, take that, and do not force it onto a letter.
- **Non-committal** (`ok`, `sure`, `sounds good`, "yes" on an A/B/C question, a reply that answers a different question, no reference to the options) — do not ask again. Take the default, say which one you took in one line, and continue: "Taking A, the configured specs directory."
- **Contradictory** (picks one option and describes another, or picks two) — do not re-ask the whole question. Name the conflict and the option you are proceeding with in one line, then continue: "You picked B but described C. C is the safer of the two, so I am going with C."

There is never a second ask for the same question. A wrong default costs the user one line when they see it named, and naming it is what lets them correct course. When you write the spec, record each question ID with both the question you asked and the answer you resolved, so a wrong default shows up at review.

## The Process

**Understanding the idea:**

- Check out the current project state first (files, docs, recent commits)
- Before asking detailed questions, assess scope: if the request describes multiple independent subsystems (e.g., "build a platform with chat, file storage, billing, and analytics"), flag this immediately. Don't spend questions refining details of a project that needs to be decomposed first.
- If the project is too large for a single spec, help the user decompose into sub-projects: what are the independent pieces, how do they relate, what order should they be built? Then brainstorm the first sub-project through the normal design flow. Each sub-project gets its own spec → plan → implementation cycle.
- For appropriately-scoped projects, ask questions one at a time to refine the idea
- Everything you ask is a numbered question in the shape above: why, lettered options with costs, one marked default that carries your guess — a free-text question puts the guess in place of the options
- Only one question per message - if a topic needs more exploration, break it into multiple questions
- Focus on understanding: purpose, constraints, success criteria

**Exploring approaches:**

- Propose 2-3 different approaches with trade-offs
- Present options conversationally with your recommendation and reasoning
- Lead with your recommended option and explain why
- Ask for the pick as a numbered question in the decision shape: what happens today, the options with their costs, your recommendation, and the fact it stands on; your recommendation is the default, so a vague reply still moves forward
- YAGNI ruthlessly - remove unnecessary features from every approach and design

**Presenting the design:**

- Once you believe you understand what you're building, present the design
- Scale each section to its complexity: a few sentences if straightforward, up to 200-300 words if nuanced
- After each section, ask a numbered approval question with its default (approve, or name the change), saying what changes if the section is wrong. A short "ok" resolves to the default; name the resolution and move on.
- Cover: architecture, components, data flow, error handling, testing
- Be ready to go back and clarify if something doesn't make sense

**Design for isolation and clarity:**

- Break the system into smaller units that each have one clear purpose, communicate through well-defined interfaces, and can be understood and tested independently
- For each unit, you should be able to answer: what does it do, how do you use it, and what does it depend on?
- Can someone understand what a unit does without reading its internals? Can you change the internals without breaking consumers? If not, the boundaries need work.
- Smaller, well-bounded units are also easier for you to work with - you reason better about code you can hold in context at once, and your edits are more reliable when files are focused. When a file grows large, that's often a signal that it's doing too much.

**Working in existing codebases:**

- Explore the current structure before proposing changes. Follow existing patterns.
- Where existing code has problems that affect the work (e.g., a file that's grown too large, unclear boundaries, tangled responsibilities), include targeted improvements as part of the design - the way a good developer improves code they're working in.
- Don't propose unrelated refactoring. Stay focused on what serves the current goal.

## After the Design

**Documentation:**

- Write the validated design (spec) to `$(ai-path specs)/YYYY-MM-DD-<topic>-design.md`
  - Do NOT add `.ai/` to `.gitignore` — the user decides whether to commit it.
  - (User preferences for spec location override this default)
- Before writing or revising the spec, find and read `$asd-ste100` if available. If unavailable, continue without it.
- Apply Strict mode to requirements and procedures. Apply STE-flavored mode to explanatory prose.
- Preserve facts, conditions, scope, certainty, technical names, and exact values. Keep code, commands, file paths, and verbatim quotations unchanged.

**Spec Self-Review:**
After writing the spec document, look at it with fresh eyes:

1. **Placeholder scan:** Any "TBD", "TODO", incomplete sections, or vague requirements? Fix them.
2. **Internal consistency:** Do any sections contradict each other? Does the architecture match the feature descriptions?
3. **Scope check:** Is this focused enough for a single implementation plan, or does it need decomposition?
4. **Ambiguity check:** Could any requirement be interpreted two different ways? If so, pick one and make it explicit.
5. **Self-contained naming:** Could a stranger understand every name with zero session context? Specs outlive the conversation — approach letters ("Option C", "C hook") are meaningless to anyone who wasn't in the brainstorm, and reusing the project's reserved vocabulary for sequencing ("Phase 2" in a repo where phases already mean something) actively misleads. Name things by what they are ("reserved editor hook for deferred `$EDITOR` support") and use neutral sequencing words (follow-up, deferred, stage) instead.

Fix any issues inline. No need to re-review — just fix and move on.

## Output Clarity: The Spec

The spec is the contract between you and your human partner. It must be readable by someone who was not in the brainstorming conversation.

- **Start with what we're building and why.** Two sentences. No preamble.
- **Narrative flow, not bullet-point soup.** Each section should read like you're explaining it to a new teammate over coffee.
- **One idea per paragraph.** If a paragraph has two ideas, split it.
- **Show, don't tell.** Instead of "the system handles errors gracefully," show what happens when an error occurs.
- **A stranger test:** Read the spec as if you've never seen this project. Could you build it from this document alone? If not, what's missing?

See `output-clarity.md` for the full contract.

**User Review Gate:**
After the spec review loop passes, ask the user to review the written spec before proceeding:

> **Q5 — Is the spec ready for the implementation plan?**
>
> **Why I am asking:** the plan gets written from this file, so a wrong section here costs a wrong plan.
>
> - A) approved, write the plan. Cost: nothing, unless a section is off.
> - B) changes — say which sections. Cost: one more round before planning starts.
>
> Default: A, because the self-review pass already ran and your review is the last check.

Wait for the user's response. An unclear reply resolves to the default, and you proceed, saying so. If they request changes, make them and re-run the spec review loop.

**Implementation:**

- Invoke the writing-plans skill to create a detailed implementation plan
- Do NOT invoke any other skill. writing-plans is the next step.

## Visual Companion

A browser-based companion for showing mockups, diagrams, and visual options during brainstorming. Available as a tool — not a mode. Accepting the companion means it's available for questions that benefit from visual treatment; it does NOT mean every question goes through the browser.

**Offering the companion (just-in-time):** Do NOT offer it upfront. Wait until a question would genuinely be clearer shown than told — a real mockup / layout / diagram question, not merely a UI *topic*. The first time that happens, offer it then, as its own message:
> **Q4 — Show this next part in the browser?**
>
> **Why I am asking:** you are choosing between two layouts, and a picture settles what a paragraph cannot.
>
> - A) yes, open the companion. Cost: it is token-intensive.
> - B) no, stay in the terminal. Cost: I have to describe the layouts in words.
>
> Default: A, because this part is genuinely easier shown than told.

**This offer MUST be its own message.** Only the offer — no clarifying question, summary, or other content. Wait for the user's response. If they accept, start the server with `--open` so their browser opens to the first screen automatically. If they decline, continue text-only and don't offer again unless they raise it.

**Per-question decision:** Even after the user accepts, decide FOR EACH QUESTION whether to use the browser or the terminal. The test: **would the user understand this better by seeing it than reading it?**

- **Use the browser** for content that IS visual — mockups, wireframes, layout comparisons, architecture diagrams, side-by-side visual designs
- **Use the terminal** for content that is text — requirements questions, conceptual choices, tradeoff lists, A/B/C/D text options, scope decisions

A question about a UI topic is not automatically a visual question. "What does personality mean in this context?" is a conceptual question — use the terminal. "Which wizard layout works better?" is a visual question — use the browser.

If they agree to the companion, read the detailed guide before proceeding:
`visual-companion.md`

## Red Flags

- A question with no "why I am asking", so the user cannot tell what their answer changes.
- A marked default that is not your actual guess, so the user has to work out what you expect.
- An option listed without its cost or without what changes once it is picked, or two options that end up meaning the same thing.
- A question whose answer depends on a fact the user would have to open the repo to find.
- A question that points at an earlier message — "option B", "as above", "Q2" — instead of restating the fact.
- Jargon, invented shorthand, or an abbreviation used before it is expanded.
- A field list squeezed onto one line, or a restate written as a wall of text.
- A lasting decision — an approach pick, a seam — asked as a one-line question with no body.
- Two questions in one message during clarifying, or a second question asked before the first was answered.
- Anything after the default line: a teaser for the next question, a recap, a "and also".
- A guess and a default that disagree, or a guess that names a letter the reader has not reached yet.
- Asking again after an unclear reply instead of taking the default and saying which one you took.
- A recorded decision that shows only the answer, with no question, so a reader cannot tell what was decided.
