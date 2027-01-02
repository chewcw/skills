# The five questions

Five facts cannot be inferred from any artifact. Everything else is read from the material or drafted and marked.

**Cap: twelve questions for the whole run, all phases.** Keep `questions_asked` at twelve or fewer. Question thirteen is not asked. It takes the defaults rule below instead. The cap stops a master plan becoming a form the human abandons halfway.

**There is no question about effort.** Not a delivery date, not a budget, not a headcount, not "how long did something like this take". Those answers belong to the people who will do the work. Asking for them would put a number in the pack that the person who owns it did not produce. When the requester volunteers one, do not record it in the pack. Say plainly that sizing belongs to later planning, and put the technical facts the builder needs in `01`, `03`, `04`, and `05` instead. If they insist on a boundary date, that is a scope conversation. Narrow the scope, not the number.

**Order matters.** Boundary first, because a change of boundary invalidates every later answer. Constraints next, because a fixed platform or contract removes options before the design exists. Gates before phasing, because a review that rejects the shape moves the phases. Authority last, because it is the only answer that decides whether the pack can be sealed at all.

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
Every question carries its Default line. A question without one is not ready to send.

Silence records `A#` for a guessable fact.
Silence records `O#` for a fact that must be named.
That includes authority.
Require an explicit authority, or record an `O#` when no name exists.
Name the resolution in one line and continue.
Never ask the same question twice.
Status stays `draft`.
Silence never seals.

## Q1 — Boundary

**Who answers:** the requester. Never the tech lead, never the agent.

```
Q1 — What must not be in this first delivery?

Why I am asking: this line decides the work packages and what the builder is
entitled to refuse later. An empty out-of-scope list reads as "everything is possible".

My guess: <the 1-3 things the artifacts suggest they will expect, named>

- A) Nothing excluded, build everything described — Cost: the boundary is a wish, the phase split
      becomes guesswork, and every later addition is a change to a sealed pack.
- B) Same core, minus <feature named in the source> — Cost: <who loses that capability>.
- C) Only <the narrowest capability that still delivers the outcome> — Cost: <what stays unavailable until later>.

Default: <the option the artifacts support>.
```

Every answer here becomes a row in `01 § Out of scope` with a reason. A reason of "not now" is not a reason. Ask, or write `A#`.

## Q2 — Constraints

**Who answers:** the person who knows what the organisation has already committed to.

```
Q2 — What is fixed and cannot be changed by the build?

Why I am asking: this decides what the design may choose and what it must work around.
A fixed platform or a signed contract removes options before the architecture exists.

My guess: <constraints already visible in the material: an existing store, a signed vendor, a standard>

- A) An existing system and its data model stay — Cost: the design works around them, and a bad
      fit becomes a permanent tax on the code.
- B) A signed contract or licence fixes the provider — Cost: someone else's API decides the
      integration shape and its failure modes.
- C) A compliance standard applies (PCI, GDPR, a sector rule) — Cost: some designs are off the
      table, and a review can reject the shape after it is built.
- D) Nothing is fixed — Cost: the builder chooses everything, and the pack pins no
      technical fact.

Default: <the reading that matches the artifacts>.
```

Each answer becomes a row in `01 § Constraints`, with `hard` or `soft`. Constraints describe the solution: a platform, a standard, a signed contract, a data-residency rule. A delivery date, a budget, or a team headcount is not a constraint on the design. Do not ask for one, and do not record one.

## Q3 — Gates

**Who answers:** whoever has shipped through these before.

```
Q3 — Which external reviews must this pass, and what will each one reject?

Why I am asking: a review that rejects a design detail changes the architecture, not the
calendar. Security review before a payment integration is a different shape from security
review after it.

My guess: <gates implied by the material: security, legal or DPA, procurement, store review, accessibility>

- A) Security and legal — Cost: the data model and the auth model must satisfy them before the
      design is settled.
- B) Security, legal, and vendor procurement — Cost: the provider may not be chosen before the
      design needs it, so that choice stays a `D#` and the pack pins nothing about it.
- C) None in this delivery — Cost: if one turns up later, the design it rejects has to be redone.

Default: <A unless the material names a regulated or payment surface>.
```

Each gate goes into `01 § Constraints` as a hard row — `Compliance` when a standard or auditor imposes
it, `Vendor / licence` when procurement does — and the part of the design it can reject is named in `03`. How long a review takes is not asked: the builder plans its own delivery.

## Q4 — Phasing

**Who answers:** the requester or the technical owner.

```
Q4 — If only one thing shipped first, which?

Why I am asking: the phase split follows this answer. A phase that cannot be shown working on its own
is not a phase, it is a fragment.

My guess: <the capability that appears most often in the source>

- A) <capability 1> — Cost: <what stays unavailable until later>.
- B) <capability 2> — Cost: <what stays unavailable until later>.
- C) Everything at once in one phase — Cost: nothing is demonstrable until the end, and a defect
      found then is found late.

Default: <the capability that delivers the stated outcome on its own>.
```

Phases are ordering, not dates. The pack states no calendar.

## Q5 — Authority

**Who answers:** the requester, unless a contract names someone.

```
Q5 — Who accepts delivery, and who can approve a change after it is sealed?

Why I am asking: the builder needs one name for each. Without a change authority, the seal becomes
a suggestion and every addition arrives as unplanned work.

My guess: <the name on the requirement, or "not stated">

- A) One person accepts and approves changes — Cost: that person becomes a bottleneck; fast small changes wait.
- B) Acceptance by <role>, changes by <role> — Cost: two conversations to close one change.
- C) Nobody named yet — Cost: the pack cannot be sealed responsibly; 06 carries an O# that blocks handoff.

Default: <A>.
```

## Technical questions (phase 4, separate person)

These are never asked as one of the five. They come after the draft, from whoever owns the technical shape, or they are delegated.

- Where does this data already live, and who owns it today?
- Which systems must this call, and is access already arranged?
- What breaks if this is unavailable for an hour?
- What must not change for existing users?
- Which part of this would you refuse to guess about?
- Which part of the work would you split before you would start it?

The last one is the honest way to ask about size. The answer is a split — into two deliverables, two acceptance checks, two owners — never a number of days.

If no technical owner is reachable: write `03` from the repo and the material. Mark every claim with its source, and put the rest in `06` as `D#`. A delegated architecture is honest. A guessed one gets built.

## When there is no human

Apply the defaults rule to each unanswered fact.
Guessable facts become `A#` with the impact written down.
Facts that must be named become `O#` with an owner.
Authority with no name becomes `O#`.
Produce the pack as `status: draft`.
Run the validator.
Never seal it.
A sealed pack with the boundary unknown is the worst artifact this skill can make.

## Question log

Record each question, the answer, and whether the answer was explicit or defaulted, in the `00-index.md` frontmatter counters. A defaulted answer is legitimate. A defaulted answer nobody notices is not.
