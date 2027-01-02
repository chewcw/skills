# The interview

The questions are the work. A roadmap built from an unasked question is a guess with headings,
and the user cannot see where the guess is because it is written in the same voice as the facts.

## Shape of one question outside discovery

Outside discovery, ask one question per message. Then wait. A second question in the same message gets the first one
answered badly.

```markdown
Q: <the question, in words the user would use>

**Why it changes the roadmap**
<one line: which release, capability or boundary moves>

**What I already know**
<the fact from the note, repo or an earlier answer, restated so it stands alone>

**My guess**
<your answer, and what it costs if it is wrong>

**Options**
A. <option> — gets you <x>, costs <y>
B. <option> — gets you <x>, costs <y>
```
Silence records `A-` for a guessable fact. Silence records `O-` for a fact that must be named. That includes authority. Status stays draft. Silence never approves.

Ask about a choice with a cost attached to each side. An option with an upside and no cost is
a pitch, and the user will pick it and later blame the plan.

Skip the body and ask the short form when the answer is a fact, not a decision: "How many
people use the current tool?" A decision gets the long form.

## The order

Discovery first, and it is five questions, not fifty.

Batch discovery questions by branch in one message.
Attach a guess and a cost to each question in the batch.
A vague or silent reply takes the defaults rule. Say the default taken and why in one line.

1. **Problem and today.** What is done today, by hand or in the old tool? Ask for the workflow,
   not for a feature list. The workflow tells you what a capability has to replace. The wish
   list only tells you what someone imagined.
2. **Users and decider.** Who uses it, and who says yes to the shape of it? A system with three
   user groups and one decider is a different plan from one with one user group and a committee.
3. **Success.** What can be observed when this works? Push for a number or an event, not a
   feeling. "The weekly meeting becomes a report" is observable. "Better visibility" is not.
4. **Failure.** What would make this a failure even if it worked? This is the question people
   skip and the one that produces the boundary.
5. **Binding constraint.** What actually limits this: hours per week, one developer, a platform,
   a regulator, a data owner, a contract? Record it as a fact. Never convert it into a
   schedule.

Then requirements, and only the ones the note did not answer:

- Which integrations exist, and who owns each data source?
- What volumes and rates must hold: records, events, users, peak?
- What latency, availability, retention and recovery are needed?
- What security, privacy or compliance obligations apply?
- What must keep working while this is built, and who operates it after?
- What reporting does someone already promise to someone else?

Then the capability pass:

- Group the answers. Read them back as "a user can X", one per line.
- Where two answers fight, ask which one wins.
- Where an answer implies a platform nobody has, that is a `D-`, not a question to settle now.

## Questions not to ask

- **What is already written down.** A question a document answers is a defect. Read first.
- **Anything that is the user's decision, phrased as yours.** "Should we use Postgres?" is a
  `D-` with an owner, not a question at this rung.
- **Effort, duration, or price.** "How long will this take?" gets a wrong number or a refusal.
  Ask for the constraint instead: "how many hours a week is realistic?"
- **Architecture.** Component, protocol, schema and vendor choices belong to `master-plan`,
  where they are pinned against one release and can be defended.
- **A long form.** Past about ten questions the interview is a survey. Unanswered facts take
  the defaults rule with an owner, and the roadmap proceeds as a draft.

## Reading the answer

- **"Whatever you think is best"** at the restate or a gate is not a yes and not an answer.
  Offer two concrete shapes and ask which one loses less. In discovery, silence records
  `A-` for a guessable fact and `O-` for a fact that must be named.
- **"Sounds good"** gets "anything you would change?" before anything is written.
- **A buzzword as a goal** ("scalable", "modern", "proper") is a should-want. Probe once:
  "if nobody had to be convinced, what would you actually want?" Then write down the concrete
  thing behind it or move it to `O-`.
- **A new capability mid-interview** is a requirement, not a promise. Record it, place it, or
  put it in out-of-scope with a reason. Never add it to a release without saying what leaves.

## The restate

Before the first artifact:

```markdown
**What it is** — <one paragraph>
**Who it is for** — <users, and what they do today>
**Success** — <observable>
**Boundary** — <in, out>
**Never** — <refusals>
**Binding limit** — <the constraint>

Plain yes and I write it down.
```

Only a plain yes passes. "OK", "sure", "sounds right" after a vague restate means the restate
was vague. Say it again concretely.

## The capacity question, exactly

Ask: "How many people work on this, and how many hours a week each?"

Then record it in `PROJECT.md` under constraints, and use it for one thing only: whether the
release order leaves any slack. It never becomes a phase length, a date, or a `REL-` deadline.
If the user volunteers a date ("the board in March"), record it as a constraint on `REL-1` and
cut that release until it fits. Then say what was cut.
