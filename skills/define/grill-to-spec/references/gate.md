# The readiness gate
<!-- This copy belongs to grill-to-spec, which parks a missed run and never publishes. The spec-from-issue copy of this file keeps its own publish step. The gate lines above the outcomes stay identical in both copies. -->

The claim the label makes:

> An agent with zero context can start a plan from this issue alone, without asking anyone anything.

Every line must hold before the issue is published for approval.

- [ ] Gate A passed with an explicit yes. Not "sounds good", not "ok".
- [ ] Nothing contradicts the linked intent: no refusal broken, no non-negotiable traded, no out-of-scope work pulled in. If the intent had to change, it changed first and the user saw it.
- [ ] The spec records the intent revision it was written against, and that revision was current at the start of the run.
- [ ] The spec records the base commit it was validated against, and `touches` is empty only when the work is greenfield.
- [ ] `uvx --from chewcw-artefact@latest artefact format --kind spec --check <spec-file>` passes with no table-order finding. Run the format write first when this run added a revision row.
- [ ] No open question survives in the spec.
- [ ] Every expensive-to-reverse decision in the spec has an Accepted ADR, or a ticket citation that settles it.
- [ ] Every user story is testable. No "and it should feel nice".
- [ ] Every user story names how it is tested, and that test runs before the merge.
- [ ] Every functional claim carries a Success Criteria bullet with a stable SC ID and a Proof field.
- [ ] Every item bullet in User Stories, Implementation Decisions, Seams, Testing Decisions, and Out of Scope carries its section ID.
- [ ] The Solution names the outcome, including how it is known to have worked.
- [ ] Seams agreed and named.
- [ ] No TBD, no "to be decided later", no placeholder in any section.
- [ ] Scope fits one plan. More than about 12 tasks means split it, per `writing-plans`.
- [ ] Self-review ran and its findings were fixed.
- [ ] `uvx --from chewcw-work-queue@latest work-queue record-out-of-scope --spec <spec-file>` ran for every `never:` bullet.
- [ ] Each `later:` bullet went through the `capture` skill, when installed. When the `capture` skill is not installed, file it with `work-queue create` and park it at `human:triage`. The captured issue number or inbox file name is back in the bullet before the gate passes.

## Two ways to run it

| | `grill-to-spec` (human present) | `spec-from-issue` (AFK) |
|---|---|---|
| How a line is answered | the interview answered it | **cite the line** of the ticket, intent file, or triage comment that answers it |
| When a line cannot be answered | ask the human | `park --to human:triage --reason "gate unanswered: <line>"` and stop |
| Never | move on with a line that failed | infer an answer from plausibility |
| Where the verdict lives | the file's `status:` and `gate:` frontmatter | the same fields, plus the parked issue's `--reason` |
| What a later run reads first | the file's `gate:` line | the file's `gate:` line and the triage comment that returned it |

Default: a line with no citation is a park, never a guess.

The AFK rule is the whole safety of the left-hand column disappearing: a citation or a park, never a guess. A ticket cannot be argued with, and a guessed answer is a spec that fails later, after it has cost a plan.

## Outcomes

- **All pass** → `gate: passed`, `status: ready`, `revision: 1` (or the next number after a direction change) and `base: $(git rev-parse HEAD)` in the frontmatter, written together. The file is ready to file, and `spec-to-issue` files it. Filing lands the issue at human:approve for a human yes.
- **Any miss** → `gate: failed — <line>: <what is missing>` and `status: needs-triage` in the frontmatter, then name the failing line to the user in one sentence. A ticket claimed for this run is parked with `move --to human:triage --reason "gate failed: <line>"`.

A spec still being questioned in the last round is a legitimate output. A green label on one is not.

The verdict goes in the file, not only in the label. The label says where the issue is. The file says why it is there. Without the second, a later run sees a spec that exists. It cannot tell a failed draft from a finished one. So it either redoes work that is settled, or it trusts work that was refused.

## The common real miss

A good interview can still produce something too big for one plan. That is a scope signal, not a defect: split it and spec one part. It is the miss an AFK run cannot see for itself, because nothing in the ticket says the work is too large. When a criterion is a judgement about size rather than a fact in the material, park it.
