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

| WP | Title | Traces | Owner | Estimate | Depends on | Phase | Acceptance |
|---|---|---|---|---|---|---|---|
| WP-1.1.1 | Line-item API and cursor | R1,R2,R20,R21 | backend dev | 4 | — | P1 | a month of lines returns with a stable cursor on 10k rows |
| WP-1.1.2 | Read-path test suite | R1,R2 | backend dev | 2 | WP-1.1.1 | P1 | fixture suite runs in CI under 60s |
| WP-1.2.1 | Payment provider client | R3 | backend dev | 4 | WP-1.1.1 | P1 | sandbox timeout retried twice then queued |
| WP-1.2.2 | Webhook receiver | R4 | backend dev | 2 | WP-1.2.1 | P1 | signature verified, replay rejected |
| WP-2.1.1 | Partner receipt notification | [ENABLER] for WP-1.2.2 | backend dev | 2 | WP-1.2.2 | P2 | one receipt email per successful charge |

## Sequence

- P1 exits before P2 starts.
- WP-1.2.1 waits on vendor sandbox access (O1).

## Estimate summary

| Phase | Work packages | Dev-days |
|---|---|---|
| P1 | 4 | 12 (10-14) |
| P2 | 1 | 2 |
