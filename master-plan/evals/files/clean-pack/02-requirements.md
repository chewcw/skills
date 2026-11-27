# Requirements

Priority: `M` must, `S` should, `C` could, `W` won't in this delivery.

| ID | Requirement | Priority | Acceptance criterion | Source |
|---|---|---|---|---|
| R1 | A partner can list invoice line items for a month | M | GET returns all lines for the month with a stable cursor | PRD 2.1 |
| R2 | A line item shows amount, tax, and description | M | response includes the three fields and they match the stored row | PRD 2.2 |
| R3 | A charge is retried twice on provider timeout | M | sandbox timeout produces two retries then a queued event | PRD 5.1 |
| R4 | A partner receives a webhook on successful charge | S | signature verified, replay rejected | PRD 5.3 |

## Non-functional targets

| ID | Kind | Target | Source |
|---|---|---|---|
| R20 | latency | p95 under 400 ms at 50 rps | call 2026-11-03, J. Wu |
| R21 | retention | line items kept 7 years | finance policy |

## Requirement notes

R20 is the number that decides whether a cache is in scope. It is not decoration.
