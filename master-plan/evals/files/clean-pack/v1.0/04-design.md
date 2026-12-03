# Design

## Flows

### F1 - list line items

| Step | Actor | Action | System response | On failure |
|---|---|---|---|---|
| 1 | partner | GET lines for a month | validates month and scope, returns page | 422 with field error |

## States

| State | Entered when | Exits to | Visible to |
|---|---|---|---|
| issued | invoice finalised | paid, failed | partner |
| received | provider webhook verified | none | internal |

## Permissions

| Action | anonymous | partner | admin | service |
|---|---|---|---|---|
| read lines | no | own only | any | yes |

## Rules and limits

| Rule | Value | Source |
|---|---|---|
| page size | 100 default, 500 max | R1 |

## Failure and empty states

- Empty: a month with no invoice returns an empty list, not a 404.
- Partial: provider timeout queues the event and returns 202.
- Slow: past 400 ms p95 the partner sees a retry-after.

## Screens

[N/A - no UI surface]
