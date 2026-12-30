# Phases and work breakdown

## Phases

| Phase | Outcome | Exit criteria | Includes |
|---|---|---|---|
| P1 | Partner reconciles one month | one staging partner pulls a month of lines and matches totals | WP-1.1.1, WP-1.2.1, WP-1.2.2 |
| P2 | Receipts arrive automatically | a sandbox charge fires a verified webhook | WP-2.1.1 |

## WBS

```
1 Invoice rework
  1.1 Line-item read path
    WP-1.1.1 Line-item API and cursor
    WP-1.1.2 Read-path test suite
  1.2 Payment path
    WP-1.2.1 Payment provider client
    WP-1.2.2 Webhook receiver
  2.1 Receipts
    WP-2.1.1 Partner receipt notification
```

## WBS dictionary

| WP | Title | Traces | Owner | Depends on | Phase | Acceptance | Spec | Consumes | Produces |
|---|---|---|---|---|---|---|---|---|---|
| WP-1.1.1 | Line-item API and cursor | R1,R2,R20,R21,R22 | backend dev | — | P1 | a month of lines returns with a stable cursor on 10k rows; a partner filters the month by tax status | 04 §F1, 03 §External contracts | the billing store rows as they are | the line-item read endpoint and its cursor format |
| WP-1.1.2 | Read-path test suite | R1,R2,R5 | backend dev | WP-1.1.1 | P1 | fixture suite runs in CI under 60s, and a PAN in the fixture is rejected | 04 §F1, 03 §Auth | the line-item endpoint | the CI check the other packages are accepted on |
| WP-1.2.1 | Payment provider client | R3 | backend dev | WP-1.1.1 | P1 | sandbox timeout retried twice then queued | 03 §Runtime, 04 §Failure and empty states | the Acme Pay sandbox account, the charge row shape | the charge call and its retry rule |
| WP-1.2.2 | Webhook receiver | R4 | backend dev | WP-1.2.1 | P1 | signature verified, replay rejected | 04 §States | the charge call, the Acme Pay webhook signature | the verified receipt event |
| WP-2.1.1 | Partner receipt notification | [ENABLER] for WP-1.2.2 | backend dev | WP-1.2.2 | P2 | one receipt email per successful charge | 04 §Screens | the verified receipt event, the partner id on the invoice | one receipt email per charge |

There is no estimate column and never one. How long a package takes is the builder's
judgement; the scope, the acceptance check, and the `Spec` column are what they
have to go on.

## Sequence

```mermaid
flowchart LR
  A["WP-1.1.1"] --> B["WP-1.1.2"]
  A --> C["WP-1.2.1"]
  C --> D["WP-1.2.2"]
  D --> E["WP-2.1.1"]
```

- P1 exits before P2 starts.
- WP-1.2.1 waits on vendor sandbox access (O1).

