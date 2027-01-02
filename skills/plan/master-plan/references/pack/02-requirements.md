# 02-requirements.md


```markdown
# Requirements

Priority: `M` must, `S` should, `C` could, `W` won't (this delivery).

| ID | Requirement | Priority | Acceptance criterion | Source | Verification |
|---|---|---|---|---|---|
| R1 | <the system does X for Y> | M | <observable check a tester can run> | PRD §2.1 | test |

## Non-functional targets

| ID | Kind | Target | Source |
|---|---|---|---|
| R20 | latency | p95 < 400 ms at 50 rps | ticket comment, 2026-11-02 |
| R21 | availability | 99.5% monthly | assumption A3 |

Non-functional requirements carry `R#` ids too. They are requirements, not decoration.

## Requirement notes

<Only where a requirement needs a paragraph. Keep it short; the acceptance criterion is the contract.>
```

