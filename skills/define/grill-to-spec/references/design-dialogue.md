<!-- Vendored from the `brainstorming` skill (ccw-superpowers), which this repo no
     longer ships as a standalone skill. Grill-to-spec's Phase A and Phase B
     supersede it where they disagree: brainstorming has no readiness gate, no
     issue, and no queue rung, and grill-to-spec does.
     Keep both in sync when either changes. -->

# Design dialogue

The path for a design conversation with no pipeline destination. Grill-to-spec
assumes a GitHub issue and a queue rung. When the user wants to think through a
design and write a file, and there is no ticket, that is this file.

Same interview method as Phase A, same refusal to skip the questions. What
differs is the exit: a dated design file in the specs directory, no issue, no
label.

## The hard gate

Do not write code, scaffold a project, invoke an implementation skill, or take
any implementation action until you have presented a design and the user has
approved it. This holds for every project, including the ones that look trivial.

**"This is too simple to need a design."** Every project goes through this
process. A todo list, a one-function utility, a config change. Simple projects
are where unexamined assumptions cost the most. The design can be four sentences
for a truly small project, but it is presented and approved.

## Checklist

1. **Explore project context** — files, docs, recent commits.
2. **Offer the visual companion just in time** — not upfront. See below.
3. **Ask clarifying questions** — one per message, in the shape Phase A uses:
   why it is being asked, options that carry costs, one marked default carrying
   your guess.
4. **Propose two or three approaches** — with trade-offs and your
   recommendation, asked as a numbered question whose default is your pick.
5. **Present the design** — sections scaled to their complexity, approval after
   each.
6. **Write the design doc** — resolve the directory with `uvx --from chewcw-ai-path@latest ai-path specs`, save
   `YYYY-MM-DD-HHMMSS-<topic>-design.md`.
7. **Self-review the file** — placeholders, contradictions, ambiguity, scope.
8. **User reviews the written file** — before anything downstream.
9. **Stop, or hand off.** A design with no issue is a local file, and that is a
   legitimate end. Two exits:
   - **No ticket wanted.** Write `issue: none` into the frontmatter. Otherwise the
     file keeps `issue: 0`, which says "not published yet", and `uvx --from chewcw-work-queue@latest work-queue verify`
     reports it as an unpublished spec forever.
   - **A ticket wanted.** Hand the confirmed design to `spec-to-issue`, which
     publishes it, records the number in the file, and moves the issue to
     `human:approve`. If that skill is not installed, run
     `uvx --from chewcw-work-queue@latest work-queue publish-spec --spec <file> --new --kind <kind> --priority priority:<value>`.
     The command publishes, records the issue number, posts the triage marker, moves the issue to `human:approve`, and appends the close-out line.

## Assessing scope first

Before detailed questions, judge the size. If the request describes several
independent subsystems ("a platform with chat, storage, billing, and analytics"),
say so immediately. Do not spend questions refining details of a project that
needs decomposing.

Too large for one spec means decompose: what are the independent pieces, how do
they relate, what order. Then take the first piece through the normal flow.
That routing belongs to `intent-to-scopes`.

## Presenting the design

- Scale each section to its complexity: a few sentences when straightforward, up
  to 200 or 300 words when nuanced.
- After each section, ask a numbered approval question with its default.
  Approve, or name the change. Say what changes if the section is wrong. A short
  "ok" resolves to the default. Name the resolution and move on.
  A vague reply on a section approval takes the stated default for that section.
  Name the default taken in one line. Gate approvals stay explicit.
- Cover architecture, components, data flow, error handling, testing.
- Be willing to go back and clarify.

## Design for isolation

- Break the system into units with one clear purpose, communicating through
  well-defined interfaces, testable on their own.
- For each unit you should be able to say what it does, how it is used, what it
  depends on.
- Can someone understand a unit without reading its internals? Can you change
  the internals without breaking consumers? If not, the boundaries need work.
- Smaller bounded units are easier to reason about, and edits are more reliable
  when files are focused. A file that keeps growing is often doing too much.

## Working in an existing codebase

- Read the current structure before proposing changes. Follow existing patterns.
- Where existing code has problems that affect this work (a file that has grown
  too large, unclear boundaries, tangled responsibility), include targeted
  improvements as part of the design. That is what a good developer does in code
  they are already touching.
- Do not propose unrelated refactoring. Stay on the current goal.

## The design file

The file is a contract with someone who was not in the conversation.

- **Open with what is being built and why.** Two sentences. No preamble.
- **Narrative flow, not bullet soup.** Each section should read like an
  explanation to a new teammate.
- **One idea per paragraph.**
- **Show, do not tell.** Instead of "handles errors gracefully", show what
  happens when an error occurs.
- **Stranger test.** Read it as someone who has never seen this project. Could
  you build it from the file alone? If not, what is missing?

`references/output-clarity.md` carries the full contract.

For the frontmatter and section template, use `references/spec-format.md`. Both
paths write the same file shape, so `uvx --from chewcw-work-queue@latest work-queue verify` reads either.

## Self-review before the user sees it

1. **Placeholders.** Any TBD, TODO, unfinished section, vague requirement? Fix.
2. **Consistency.** Does any section contradict another? Does the architecture
   match the feature description?
3. **Scope.** Focused enough for one plan, or does it need splitting?
4. **Ambiguity.** Could a requirement be read two ways? Pick one and say so. Default: the agent picks and records it.
5. **Self-contained names.** Could a stranger understand every name with no
   session context? Approach letters ("Option C") mean nothing to anyone who was
   not in the room. Name things by what they are, and use neutral sequencing
   words (follow-up, deferred, stage) instead of reusing the repo's reserved
   vocabulary for your own ordering.

Fix inline and move on. No second review pass.

## Visual companion

A browser companion for showing mockups, diagrams, and layout options. A tool,
not a mode. Accepting it does not mean every question goes through the browser.

**Offer it just in time.** Do not offer upfront. Wait until a question would
genuinely be clearer shown than told: a layout choice, a mockup, a diagram. The
first time that happens, offer it as its own message, in the Phase A question
shape, with a cost named on both options ("token-intensive" versus "I have to
describe it in words").

That offer is its own message. Only the offer, nothing else, then wait. If
accepted, start the server with `--open`. If declined, continue text-only and do
not offer again unless the user raises it.

**Per-question decision.** Even after acceptance, decide for each question.
Would the user understand this better by seeing it?

- **Browser** for content that is visual: mockups, wireframes, layout
  comparisons, architecture diagrams, side-by-side designs.
- **Terminal** for content that is text: requirements, conceptual choices,
  trade-off lists, scope decisions.

A question about a UI topic is not automatically visual. "What does personality
mean here?" is conceptual. "Which wizard layout works better?" is visual.

The guide, including the server commands and the state probes that prove it is
alive, is `references/visual-companion.md`. Read it before the first use in a
session.

## Red flags

- A question with no reason attached, so the user cannot tell what their answer
  changes.
- A marked default that is not your real guess.
- An option with no cost, or two options that mean the same thing.
- A question whose answer needs a fact the user would have to open the repo for.
- A question that points at an earlier message ("option B", "Q2") instead of
  restating the fact.
- Two questions in one message.
- Anything after the default line: a teaser, a recap, an "and also".
- Asking again after an unclear reply instead of taking the default and naming
  which one you took.
- A recorded decision with no question next to it.
- Writing code before the design is approved.
