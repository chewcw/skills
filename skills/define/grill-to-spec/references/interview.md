<!-- Vendored from the `interview-me` skill (addyosmani), which this repo no longer
     ships as a standalone skill. Its Phase A in `SKILL.md` supersedes this file
     where the two disagree. This file is the full reasoning behind the method.
     Source of truth for the gates is `SKILL.md` Phase A and `references/gate.md`.
     Keep both in sync when either changes. -->

# The intent interview

Phase A of this skill is this method, compressed. Read this file when the
compressed form is not enough: the user is talking in convention or buzzwords,
the ask keeps moving, or a reply keeps failing to close a question.

Grill-to-spec owns the gates. Nothing here may loosen one.

## Why the interview exists

What people ask for and what they actually want are different things. They ask
for "a dashboard" because that is what one asks for, not because a dashboard
solves their problem. They say "make it faster" without a number to hit.

The cheapest moment to find this gap is before any plan, spec, or code exists.
Once building starts, switching costs are real, and the user will rationalize
the wrong thing into a good enough thing. The misfit gets locked in.

## The method

### 1. Hypothesize, with a confidence number

Before asking anything, write your best read of what the user wants in one
sentence, plus an honest number:

```
HYPOTHESIS: You want a way to answer "how are we doing?" in standup, and
"dashboard" was the convention that came to mind.
CONFIDENCE: ~30% — missing: who it is for, what "metrics" means here, and what
success looks like
```

Default: the hypothesis, at the stated confidence.

The number forces honesty. If you wrote a high number but cannot predict the
user's reaction to the next three questions, the number is wrong.

### 2. One question at a time, with a guess attached

Phase A in `SKILL.md` gives the four-line shape. The reasoning behind it:

**Why one at a time.** The user cannot react to a hypothesis buried in a list.
Batches encourage skim-reading and surface answers. The third question often
depends on the first, so asking all three locks in the wrong framing. The user's
patience for careful thinking is finite. Spend it one question at a time.

**Why attach a guess.** The user reacts to a wrong guess faster than they
generate an answer from nothing. It commits you to something you can be visibly
wrong about, which keeps you honest. It surfaces your assumptions, which is the
whole point of the interview.

The risk is a polite user agreeing with the guess to keep the peace. Mitigate by
being visibly willing to be wrong, and occasionally guess where you expect push
back.

### 3. A reply is not an answer

The question stays open until the user states a position on that question.

| What came back | What it is | What you do |
|---|---|---|
| States a position, even roughly | an answer | fold it in, update the number, ask the next |
| A question back ("what do you mean by fast?") | not an answer | answer theirs in full, then re-ask the same question with the guess revised |
| Restates or repeats your question | not an answer, your question was unclear | rewrite the question, not the guess |
| Moves to another part of the ask | an answer to a different question | follow it if it is live, then re-ask the original |
| "ok", "sure", "sounds good", "go on" | not an answer | name the guess you would otherwise assume, ask for a yes or a correction |
| Corrects the premise ("the real issue is not X") | a better answer than the one you asked for | take it, drop the question, reframe |

**No question closes because the user replied.** It closes when the user answers
it. If their message ends in a question mark, you owe them an answer to that
question plus the same question asked again. Treating a reply as agreement is
how the interview quietly drifts onto assumptions the user never made.

**Keep one line per question.** An internal ledger, `Q3 | answered: "…"` or
`Q3 | open`. Only the user's words move a line from open to answered.

### 4. Listen for want versus should-want

The most dangerous answers sound like what a thoughtful person would say rather
than what the user wants:

- best-practice talk with no specifics ("scalable", "clean architecture")
- deference to convention ("the way most apps do it")
- "I should probably…", "I think I am supposed to…"
- buzzwords standing in for an outcome, such as "modern" or "enterprise-grade"

Ask this:

> "If you did not have to justify this to anyone, what would you actually want?"

That one question often does more work than the previous five.

### 5. Restate, then gate

Phase A step 4 gives the six-line restate and Gate A. The restate is not
decoration: it is the artifact Phase B builds on. "Out of scope" is not optional,
because half of misalignment is silent disagreement about non-goals.

### 6. The stop condition

You are done when you can answer yes to this:

> Can I predict the user's reaction to the next three questions I would ask?

It is a checkable test, not a vibe, and it has a floor. Several rounds with no
rising confidence is information about the ask, not a reason to keep grinding.
Say so: "I have asked X questions and still cannot predict your reactions.
Something foundational is missing. Do we step back?"

## Example

```
User: build me a dashboard for our metrics

Agent:
HYPOTHESIS: You want to answer "how are we doing?" in standup, and "dashboard"
is the conventional answer.
CONFIDENCE: ~30% — missing: who it is for, what "metrics" are, what success is

Q:     When you say "how are we doing?", who is asking — you, the team in
       standup, or up the chain?
GUESS: the team in standup, because "we" usually scopes that way. If it is for
execs, the metrics and framing change a lot.

User: It is actually for me. I keep losing track of which experiments are
      running and what their early signal looks like.

Agent:
Updated read: not a team dashboard, a personal experiment tracker.
Confidence: ~60% — missing: what "early signal" means, what done looks like.

Q:     Is the gap that you do not know which experiments exist, or that you
       cannot see their results in one place?
GUESS: the second. You have a list somewhere, but results live in five tools.
```

Two questions in, the real ask is not a dashboard. It is a register. Different
artifact, different scope, different work.

## Rationalizations to refuse

| Rationalization | Reality |
|---|---|
| "The ask is clear enough" | If you cannot write the outcome in one sentence now, it is not clear. |
| "Asking wastes their time" | Six targeted questions are cheap. Building the wrong thing is not, and the user pays. |
| "I will figure it out as I build" | Switching cost after code exists is many times higher. |
| "They said whatever you think" | That is delegation, not a decision. Re-ask with two concrete options. |
| "Give them options to pick from" | Options suit a user who knows what they want. Here they do not. Questions narrow, options widen. |
| "Attaching a guess leads them" | Leading is the point. Reacting beats generating. The risk is sycophancy, not leading. |
| "We have talked enough" | Test it: predict the next three reactions. If you cannot, you are not done. |
| "They replied, so we move on" | Count answers, not turns. |
| "They asked a follow-up, so the guess was close" | A question back is a request for information, not a verdict. |
| "They said yes, so we are done" | A yes after a vague restate is hollow. Restate concretely and confirm again. |

## Red flags

- Three or more questions in one message: batching, not interviewing.
- A question with no guess attached: surveying, not committing.
- Moving on when the last reply ended in a question mark or carried no position.
- Counting "ok" or "go on" as agreement.
- A question you closed in your own head.
- "Whatever you think is best" accepted as terminal.
- A spec, plan, or task list produced before an explicit yes on the restate.
- "What would be best practice?" asked instead of "what do you actually want?"
- A sophistication-signaling answer accepted without a probe.
- Three rounds with no rising confidence.
- A number under 70% with no reason attached.
- The restate missing its "Out of scope" line.

## Verification

- [ ] A hypothesis with a confidence number opened the interview.
- [ ] Every number under ~70% carried a one-line reason.
- [ ] One question at a time, each with a guess.
- [ ] Every reply sorted into answer, question-back, acknowledgement, or
      correction, and no question closed without the user's position on it.
- [ ] Every question-back was answered, then the question re-asked.
- [ ] At least one "what would you actually want" probe ran on a
      convention-signaling answer.
- [ ] The six-line restate was written, "Out of scope" included.
- [ ] The user confirmed with an explicit yes.
- [ ] At the stop point, the next three reactions were predictable.
- [ ] Downstream handoff used the confirmed intent, not the original ask.
