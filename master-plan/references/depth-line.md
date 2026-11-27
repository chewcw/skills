# The depth line: pin or delegate

A handoff pack fails in two directions. Too thin and the estimate is fiction. Too thick and the pack is doing the receiving team's design, so it goes stale the day they start and their agent argues with the document instead of reading the code.

The line: **pin what is expensive to reverse, delegate what is cheap.**

## The test

Ask two questions about the item.

1. **Reversal cost.** If this is changed in phase 3, does it cost more than about five dev-days, or force rework in another phase, another team, or another system?
2. **Boundary crossing.** Does it cross a team boundary, a contract, a vendor, or a data-ownership line?

Pin it if either answer is yes. Delegate if both are no. When the two disagree, pin: a cheap change that crosses a contract is not cheap.

## Pin

| Item | Why it is pinned |
|---|---|
| External API contract: endpoint, payload shape, auth, failure mode | The other side is built against it; changing it is a coordination cost, not a code cost |
| Data entities, ownership, retention, personal-data flags | Moving ownership later means a migration and a privacy review |
| Authentication and authorization model | Every later feature inherits it; a change touches everything |
| Integration boundaries and who calls whom | Reversing one means rewriting two sides |
| NFR numbers: latency, throughput, availability, RPO/RTO, volume | The whole architecture argument is won or lost here |
| Environment topology and deployment target | Procurement and infrastructure lead times |
| Vendor and licence choices | Contracts and money |
| Anything the requester has already promised a customer | The promise is the constraint |

A pinned item is a **row with a source**. Requirement id, document and section, person and date, or an assumption id. A pinned item with no source is not pinned, it is an `A#` — and it says so in the estimate basis where the receiving team can see it.

## Delegate

| Item | Why it is delegated |
|---|---|
| Module and file layout | Internal, invisible from outside, cheap to change |
| Internal interfaces between their own modules | Their code, their call |
| Libraries within the chosen stack | Their maintenance burden |
| Test strategy, coverage, fixtures | Their quality bar and their CI |
| CI wiring, deployment automation | Their pipeline |
| Code style, lint rules, commit format | Their house rules |
| Log format, metric names, internal error text | Their observability conventions |
| User-facing copy | Their product owner, unless the copy is a legal requirement |

Each delegated row in `06` names who decides and by which phase. "TBD by them" is not a decision owner.

## Worked examples

**Payment integration.**
- Pin: which provider, the endpoint and payload shape for charge and refund, idempotency key, failure and retry policy, currency handling, where card data must not land.
- Delegate: the HTTP client's internal structure, whether the client is a class or a module, retry implementation, adapter naming.
- Because: switching provider after phase 1 is a rewrite of the integration and a commercial problem. The client's file layout is not.

**Report export.**
- Pin: which formats are in scope, the data set included, the retention of generated files, the permission required to export.
- Delegate: streaming versus buffering, the template engine, where the file is written.
- Because: "which data" is a privacy question and an acceptance criterion. "How it streams" is an implementation detail.

**Backend-only change, no UI.**
- Pin: the API contract their callers already depend on, backwards compatibility, the migration path for stored data.
- Delegate: everything above.
- `04-design.md` states `[N/A — no UI surface]` and shows flows rather than screens. Never invent a screen to fill the section.

**A feature on a not-yet-chosen stack.**
- Pin: nothing technical. Every technical pin is an assumption about a stack nobody picked.
- Delegate: the stack itself, with a `D#` naming who chooses and by when.
- The estimate band widens deliberately, and `05 § Estimate summary` says why. A narrow band over an unchosen stack is a guess wearing a number.

## Failure modes

- **Pin everything.** The pack becomes a specification the receiving team must follow literally, so their agent implements your guesses instead of their design. Delivery gets slower and every surprise becomes your defect.
- **Delegate everything.** Only the boundary is pinned, so two vendors quote 6 weeks and 20 weeks for the same words, and neither number is wrong.
- **Pin without a source.** The worst case. Reads as settled, is a guess, and shifts the risk to you when it turns out false.
- **Delegate a commercial decision.** "The vendor will be chosen by the implementer" sounds like delegation and is actually a scope hole, because the vendor changes the estimate.

## Where the result lands

- Pinned decisions: `03-architecture.md § Pinned decisions`, one row with a source each.
- Delegated decisions: `06-delegated-and-open.md § Delegated`, one row with a decider and a phase each.
- Guesses about either: `A#` in `01`, with what breaks if wrong.
- Unknowns that block a phase: `O#` in `06`, with an owner and a date.
