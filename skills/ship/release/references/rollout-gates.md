# Rollout gates

How long to watch, what to watch, and when to stop. The numbers are starting
points a team edits. The structure is what matters.

## Window length by blast radius

| Blast radius | First window | Then |
|---|---|---|
| Internal only, no customer data | 10 minutes | straight to 100% |
| Small slice, read-only path, reversible | 30 minutes | 25%, then 100% |
| Normal user-facing change | 1 hour | 25%, then 100% |
| Money, auth, data deletion, or a migration | 4 hours, or one full traffic cycle if longer | 10%, 50%, then 100% |
| Irreversible or roll-forward-only | not applicable — the backup is the gate | see below |

A traffic cycle beats a clock: if the system's peak is a daily batch at 02:00,
a 30-minute window at 15:00 observed nothing. State which cycle the window
covers.

## Choosing the metric

Watch **the metric the change would move**, not a generic dashboard. If nothing
would move, the release is either not observable or not risky, and either answer
is worth writing down.

| Change shape | Metric |
|---|---|
| Latency work | p50 and p99 on the changed path |
| Query or index | Query latency, connection pool saturation, slow-query count |
| Auth or session | Login success rate, 401 and 403 rates, session creation errors |
| Money or quota path | Assertion failures, mismatched totals, retry rate |
| New endpoint | Error rate and request rate on that route alone |
| Dependency upgrade | Error rate, plus any new exception class it can throw |
| Migration | Row counts against expectation, replication lag, null rate |

Two metrics minimum for a risky change: one that would rise if it is wrong, and a
volume metric that proves traffic actually reached it. A zero error rate on zero
traffic is not a green signal.

## Abort conditions

Roll back when any of these holds. Decide the list before the rollout, not while
watching it.

- The watched metric is outside its pre-release baseline by more than the stated
  tolerance, sustained past one window.
- A new alert fires, even if it self-resolves.
- An error class appears that did not exist before this release.
- A user-facing 5xx rate clears whatever the team's normal is.
- The change cannot be verified as reaching traffic at the expected volume.

"The numbers look fine" is not an observation. Each of these is a comparison to a
number taken **before** the rollout, which is why the baseline is recorded first.

## Taking a baseline

Before step 5 of the main file, record one line per metric:

```
<metric>: <value> over <window> at <commit/tag before the deploy>
```

Without it, every later reading is an opinion. With it, the abort question has an
answer.

## If there is no observability

Some projects have none. That is a finding, and it changes the release, not the
gate:

- Release during a period when a human is actively watching and available.
- Prefer the smallest slice and the longest window the system can give.
- Have the single human-facing smoke test named and run by hand at each stage.
- File the missing observability as a ticket, not as a note in the release.

Never treat "we have no metrics" as "no risk", and never skip the rollout stages
because there is nothing to watch. A canary with a manual check is still a canary.

## Roll-forward-only releases

An irreversible migration, a destructive schema change, or a one-way data
transform has no rollback. Before the deploy:

- **Backup verified, in this session.** A restore test is better. A backup that was
taken and hoped for is not verified.
- **Forward fix named.** What you would run if this is wrong, written down.
- **Blast radius stated.** Which rows, which tenants, which period.
- **A human available for the whole window**, because the recovery path is manual.

State all four in the release record. "Roll-forward only" without them is a plan
to improvise during an incident.
