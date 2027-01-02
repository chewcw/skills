# CHANGELOG.md


One file at the root, rewritten at each version transition so it always describes the newest one. Not sealed, not parsed by the validator, written for a human approver. Its `Files` and delta columns are checked against `CHANGELOG.diff` by the reader, which is why the diff is mandatory.

```markdown
# Changelog — audit log export

**From:** v1.0 (sealed 2026-12-03) · **To:** v1.1
**Reason:** <one paragraph>
**Finding or revision link:** <finding id, pack link, or roadmap revision>
**Roadmap revision:** <roadmap slug and revision, or none>
**Approved by:** <name, authority from 01 § Authority>

| ID | Change | Rationale | Impact |
|---|---|---|---|
| R99 | added — audit log export, 90-day window | compliance request 2026-12-09 | new contract row in 03, new package WP-3.1 |
| R4 | withdrawn — webhook deferred | partner dropped webhooks from the contract | WP-1.2.2 removed, P2 exits on receipts only |
| WP-2.1.1 | withdrawn — served R4 | no R4, no builder | P2 narrows to WP-2.1.2 |
| WP-3.1 | split into WP-3.1.1, WP-3.1.2 | two deliverables in one package | 03 §Data gains an export row |

**Phases affected:** P2 gains WP-3.1.1. **Files touched:** 00, 02, 03, 05.
```

A withdrawn requirement keeps its `R#` and keeps its row, with priority set to `W`. The next reader then sees that it was considered and dropped, rather than never asked for. A withdrawn work package is deleted from the dictionary and named in the changelog.
