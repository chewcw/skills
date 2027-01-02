# Delegated decisions and open questions

## Delegated

| ID | Decision | Decides | Why delegated | By phase | Impact if wrong | Status | Superseded by | Reopened by |
|---|---|---|---|---|---|
| D1 | module and file layout | builder architect | internal, cheap to change | P1 | contained in one phase | active | - | - |
| D2 | test strategy, fixtures, and coverage floor | builder QA lead | their quality bar and their CI | P1 | contained in one phase | active | - | - |

## Open

| ID | Question | Owner | Needed by | Blocks | Status | Superseded by | Reopened by |
|---|---|---|---|---|
| O1 | is the sandbox rate limit 10 or 50 rps? | Dana Reyes | 2026-12-01 | WP-1.2.1 throttle and retry policy | active | - | - |

## External dependencies

| Dependency | Kind | Owner | Needed by phase | If late |
|---|---|---|---|---|
| Acme Pay sandbox account and key | access | Sam Okafor | P1 | WP-1.2.1 cannot start, and P1 has no exit |
| Signed data processing addendum for the EU region | legal | Dana Reyes | P2 | production cutover is blocked, staging is not |
| Twelve months of archived invoices for the backfill rehearsal | data | Sam Okafor | P1 | the backfill is validated on synthetic rows only |

## Risks

Technical risks this pack carries, with the phase whose work absorbs them. A trigger with no
mitigation is a worry rather than a risk, and it belongs in `O#` instead.

| Risk | Trigger | What it breaks | Mitigation | Owner | Phase |
|---|---|---|---|---|---|
| Vendor sandbox is slower than production | the first end-to-end charge in staging takes over 6 s | the P1 exit check, because the retry budget is spent before a receipt lands | measure once against the sandbox, then set the retry budget from the measurement | Sam Okafor | P1 |
| Archive rows with no matching invoice | the backfill leaves rows that no LineItem claims | the reconciliation total in P1 | the 4k orphan rows stay in place and are counted, not migrated | Sam Okafor | P1 |
| Rate limit is 10 rps, not 50 | O1 comes back saying 10 | the partner volume in A2, so the throttle has to move into the client | one claim per request and no batching until O1 is answered | Dana Reyes | P1 |

## Change control

After the seal this folder is read-only. A change is a new version folder: the numbered documents
are copied forward, edited there, validated, approved, and sealed. The reason, the affected `R#`
and `WP-`, and what each change does to the design go in `CHANGELOG.md` at the initiative root,
beside the mechanical diff. No estimate delta: the pack never held a number to revise. Do not edit
a sealed folder.

## Handoff acceptance

The builder confirms, in writing:

- every `R#` is understood, traceable to at least one `WP-`, and its `Verification` is agreed
- every `O#` blocking a phase they are starting has an answer or accepted risk
- the sizing is theirs, and the pack carries none.

## Proof of handoff

The exercises that turn "documents received" into "control accepted". One row each, run by the
builder while the outgoing side observes but does not drive. Each is proportionate to risk,
and none of them is the production step.

| ID | Exercise | Passes when | Owner |
|---|---|---|---|
| PROOF-1 | build the service from a clean checkout | the documented command produces the staging image with no uncommitted file | builder backend dev |
| PROOF-2 | deploy a harmless change to staging through the flag | the running revision shows the change, and the flag turns it back off | builder backend dev |
| PROOF-3 | diagnose a queued charge from the dead-letter queue | the builder names the charge id, the failure class, and the retry count from the log line alone | builder backend dev |
| PROOF-4 | run the backfill twice against the staging copy | the second run changes no row and the reconciliation total matches the first | builder backend dev |
| PROOF-5 | rotate the partner oauth secret | readers keep working and no request fails on a stale token | builder backend dev |
| PROOF-6 | answer one partner question from the pack alone | the answer cites a section of `02` or `04`, and no one had to ask the requester | builder support owner |
