# 06-delegated-and-open.md


```markdown
# Delegated decisions and open questions

## Delegated

<Decisions this pack deliberately does not make. Named owner, and the phase by which it must be decided.>

| ID | Decision | Decides | Why delegated | By phase | Impact if wrong | Status | Superseded by | Reopened by |
|---|---|---|---|---|---|---|---|---|
| D1 | module and file layout | builder architect | internal, cheap to change | P1 | contained in one phase | active | - | - |

## Open

| ID | Question | Owner | Needed by | Blocks | Status | Superseded by | Reopened by |
|---|---|---|---|---|---|---|---|
| O1 | is vendor rate limit 10 or 50 rps? | requester | 2026-12-01 | WP-1.2.1 throttle and retry policy | active | - | - |

## External dependencies

<Things to obtain that are neither an open question nor a work package: sandbox access, a signed
contract, a test account, DNS, a licence, a data extract. The difference from `O#` is that this is
known rather than unknown: someone has to hand it over, and the handover can be chased. Each names
an owner and the phase it must land by, because a dependency that arrives in the wrong phase is a
phase that cannot exit.>

| Dependency | Kind | Owner | Needed by phase | If late |
|---|---|---|---|---|
| <vendor sandbox account> | access | <name or role> | P1 | <the integration phase cannot start> |
| <signed data processing addendum> | legal | <name or role> | P2 | <production cutover is blocked, staging is not> |

## Risks

<Technical risks this pack carries, each with the phase whose work absorbs it. No probability score
and no severity maths: a number nobody measured is worse than a sentence. A trigger with no
mitigation is a worry and belongs in `O#` instead. A mitigation that is not phase-bound writes
`—` in `Phase`.>

| Risk | Trigger | What it breaks | Mitigation | Owner | Phase |
|---|---|---|---|---|---|
| <vendor sandbox is slower than production> | <the first end-to-end charge takes 6 s> | <the P1 exit check> | <measure once, then set the retry budget from it> | <name> | P1 |

## Change control

After the seal, this folder is read-only. A change is a new version folder: the numbered documents are copied forward, edited there, validated, approved, and sealed. The reason, the affected `R#` and `WP-`, and what each change does to the design go in `CHANGELOG.md` at the initiative root, beside the mechanical diff. No estimate delta: the pack never held a number to revise. Do not edit a sealed folder.

## Handoff acceptance

The builder confirms, in writing:

- every `R#` is understood, traceable to at least one `WP-`, and its `Verification` is agreed
- every `O#` blocking a phase they are starting has an answer or accepted risk
- the sizing is theirs, and the pack carries none — a disagreement about scope is recorded here, not silently absorbed

## Proof of handoff

<The exercises that turn "documents received" into "control accepted". The builder runs
them, the pack author observes but does not drive, each is proportionate to risk, and none of
them is the production step. Without these, nobody knows whether the pack describes the system
that was built. Required on a pack marked `ready` or `handed-off`.>

| ID | Exercise | Passes when | Owner |
|---|---|---|---|
| PROOF-1 | build from a clean checkout | <the documented command produces the image, with nothing uncommitted> | builder dev |
| PROOF-2 | deploy a harmless change through the flag | <the running revision shows it, and the flag reverses it> | builder dev |
| PROOF-3 | diagnose one failure from logs and the queue | <the builder names the id, the class, and the retry count from the log alone> | builder dev |
| PROOF-4 | run any backfill twice against a copy | <the second run changes no row> | builder dev |
| PROOF-5 | rotate one secret | <dependent callers keep working> | builder dev |
| PROOF-6 | answer one user question from the pack alone | <the answer cites a section, and nobody had to ask the requester> | builder support owner |
```

