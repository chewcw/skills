# Requirements

Priority: `M` must, `S` should, `C` could, `W` won't in this delivery.
Verification: `test` runs in CI, `inspection` is a read of the code or config, `analysis` is a
measurement, `demo` is a person walking through it.

| ID | Requirement | Priority | Acceptance criterion | Source | Verification |
|---|---|---|---|---|---|
| R1 | A partner can list invoice line items for a month | M | GET returns all lines for the month with a stable cursor | PRD 2.1 | test |
| R2 | A line item shows amount, tax, and description | M | response includes the three fields and they match the stored row | PRD 2.2 | test |
| R3 | A charge is retried twice on provider timeout | M | sandbox timeout produces two retries then a queued event | PRD 5.1 | test |
| R4 | A partner receives a webhook on successful charge | S | signature verified, replay rejected | PRD 5.3 | test |
| R5 | The API never stores a card number | M | a request carrying a full PAN is rejected, and no column holds one | PRD 5.1 | inspection |

## Non-functional targets

| ID | Kind | Target | Source |
|---|---|---|---|
| R20 | performance | p95 under 400 ms at 50 rps | call 2026-11-03, J. Wu |
| R21 | reliability | line items kept 7 years, and no read returns a partial month | finance policy |
| R22 | security | oauth scope checked on every read; no cross-partner read succeeds | PRD 4.2 |

Categories with no target in this delivery, and why:

- `[no target - functional suitability]` — the functional requirements are the target.
- `[no target - compatibility]` — the caller contract is fixed by R1 and unchanged.
- `[no target - interaction capability]` — no UI surface, see 04 § Screens.
- `[no target - maintainability]` — delegated, see D1 and D2.
- `[no target - flexibility]` — one region, one tenant shape; revisit with the dashboard.
- `[no target - safety]` — no physical process and no health-related data.

## Requirement notes

R20 is the number that decides whether a cache is in scope. It is not decoration.
R5 is a prohibition rather than a feature: it is checked by inspection, not by a test, because the
check is that the column does not exist.
