# The six questions

Six facts cannot be inferred from any artifact. Everything else is read from the material or drafted and marked.

**Cap: twelve questions for the whole run, all phases.** Question thirteen does not get asked, it becomes an `A#` with the impact written down. The cap is what stops a master plan from turning into a form the human abandons halfway.

**Order matters.** Boundary first, because a change of boundary invalidates every later answer. Constraints next, because they cap what is possible. Gates before phasing, because a gate with a four-week lead time reorders the phases. Calibration last, because it is the only question the human answers after seeing the rest of the plan.

## Shape of every question

```
Qn — <the decision, in plain words>

Why I am asking: <what changes in the pack depending on the answer>
My guess: <the agent's best read, stated before asking>

- A) <option> — gets you <x>. Cost: <what it locks in or loses>
- B) <option> — …
- C) <option> — …

If I am wrong: <the other plausible situation>
Default: <letter>, because <one line>.
```

Vague reply (`ok`, `yes`, `sure`) resolves to the default. Name the resolution in one line and continue. Never ask the same question twice.

## Q1 — Boundary

**Who answers:** the requester. Never the tech lead, never the agent.

```
Q1 — What must not be in this first delivery?

Why I am asking: this line decides the work packages, the estimate band, and what the receiving team
is entitled to refuse later. An empty out-of-scope list reads as "everything is possible".

My guess: <the 1-3 things the artifacts suggest they will expect, named>

- A) Nothing excluded, build everything described — Cost: the estimate band widens and the phase split
      becomes guesswork; every later addition is a change request.
- B) Same core, minus <feature named in the source> — Cost: <who loses that capability>.
- C) Only <the narrowest capability that still delivers the outcome> — Cost: <how long the rest waits>.

Default: <the option the artifacts support>.
```

Every answer here becomes a row in `01 § Out of scope` with a reason. A reason of "not now" is not a reason; ask, or write `A#`.

## Q2 — Constraints

**Who answers:** the person who controls the date or the budget.

```
Q2 — What is fixed: a date, a budget, a team?

Why I am asking: fixed constraints change the phase split. A hard date with a flexible scope is planned
differently from fixed scope with no date.

My guess: <date from the ticket, or "no hard date found">

- A) Hard date <YYYY-MM-DD>, scope flexible — Cost: cutting scope becomes normal, so the boundary in 01
      needs a "first to cut" order.
- B) Fixed scope, no hard date — Cost: the estimate becomes the headline number and gets negotiated.
- C) Both fixed — Cost: the pack states the risk plainly; either scope or date breaks, and 06 records which.
- D) Neither fixed — Cost: the receiving team sets the schedule; the pack gives the band only.

Default: <the reading that matches the artifacts>.
```

Also capture in this round: team size, skills present, capacity in dev-days per week, anyone unavailable.

## Q3 — Gates

**Who answers:** whoever has shipped through these before.

```
Q3 — Which external reviews must this pass, and how long does each take?

Why I am asking: a gate with a lead time reorders the phases. Security review before a payment
integration is a different plan from security review after.

My guess: <gates implied by the material: security, legal or DPA, procurement, store review, accessibility>

- A) Security and legal only — Cost: typically 1-3 weeks, schedule them before P2.
- B) Security, legal, and vendor procurement — Cost: procurement lead time can exceed the build; the phase
      split must wait on a contract, not on code.
- C) None in this delivery — Cost: if one turns up mid-build, the phase containing it stops.

Default: <A unless the material names a regulated or payment surface>.
```

Each gate goes into `01 § Constraints`, and its lead time becomes an `O#` if unknown.

## Q4 — Phasing

**Who answers:** the requester or the delivery lead.

```
Q4 — If only one thing shipped first, which?

Why I am asking: the phase split follows this answer. A phase that cannot be shown working on its own
is not a phase, it is a fragment.

My guess: <the capability that appears most often in the source>

- A) <capability 1> — Cost: <what stays unavailable until later>.
- B) <capability 2> — Cost: <what stays unavailable until later>.
- C) Everything at once in one phase — Cost: nothing is demonstrable until the end, and the estimate
      has one number with no early checkpoint.

Default: <the capability that delivers the stated outcome on its own>.
```

Phases are ordering, not dates. The pack states no calendar.

## Q5 — Authority

**Who answers:** the requester, unless a contract names someone.

```
Q5 — Who accepts delivery, and who can approve a change after it is sealed?

Why I am asking: the receiving team needs one name for each. Without a change authority, the seal becomes
a suggestion and every addition is absorbed silently into the estimate.

My guess: <the name on the requirement, or "not stated">

- A) One person accepts and approves changes — Cost: that person becomes a bottleneck; fast small changes wait.
- B) Acceptance by <role>, changes by <role> — Cost: two conversations to close one change.
- C) Nobody named yet — Cost: the pack cannot be sealed responsibly; 06 carries an O# that blocks handoff.

Default: <A>.
```

## Q6 — Calibration

**Who answers:** anyone who has shipped in this codebase or team.

```
Q6 — What have you shipped before that is most like this, and how long did it really take?

Why I am asking: this is the only outside anchor for the estimate bands. Without it every band is the agent's
opinion dressed as a number.

My guess: <a comparable from the material, or none found>

- A) <comparable>, took about <n> weeks with <team size> — Cost: if that project had a different stack,
      the anchor is weak and the band stays wide.
- B) Nothing comparable — Cost: estimates are marked `A#` and the bands stay wide on purpose.
- C) We know the slow parts but not the durations — Cost: the pack names the slow parts and leaves the
      numbers to the receiving team, which is honest and still useful.

Default: <B when nothing is known, because a narrow band with no anchor is a lie>.
```

## Technical questions (phase 4, separate person)

These are never asked as one of the six. They come after the draft, from whoever owns the technical shape, or they are delegated.

- Where does this data already live, and who owns it today?
- Which systems must this call, and is access already arranged?
- What breaks if this is unavailable for an hour?
- What must not change for existing users?
- Which part of this would you refuse to guess about?

If no technical owner is reachable: write `03` from the repo and the material, mark every claim with its source, and put the rest in `06` as `D#`. A delegated architecture is honest. A guessed one gets quoted.

## When there is no human

AFK runs do not use this skill. The `O#`-everything path exists only so a human can review a draft later: mark the six facts as `O#` with the requester as owner, produce the pack as `status: draft`, run the validator, and never seal it. A sealed pack with the boundary unknown is the worst artifact this skill can make.

## Question log

Record each question, the answer, and whether the answer was explicit or defaulted, in the `00-index.md` frontmatter counters. A defaulted answer is legitimate; a defaulted answer nobody notices is not.
