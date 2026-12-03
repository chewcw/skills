---
pack: invoice-rework
title: Invoice rework for partner billing
status: ready
version: 1.0
date: 2026-11-25
requester: Dana Reyes
tech_lead: Sam Okafor
source_artifacts:
  - PRD v3 sections 2 and 5
questions_asked: 6
---

# Invoice rework for partner billing

**Summary (30 seconds):** Partners need invoices they can reconcile without emailing us. This delivers a line-item API, a payment client, and webhook receipts.

**This pack is:** the agreed boundary, the requirement set, the solution shape, and the work breakdown.
**This pack is not:** an execution plan, a schedule, or a cost baseline.

## Read this if you are

| Role | Read | You decide | You build or accept | You must not decide |
|---|---|---|---|---|
| Delivery lead | 01, 05, 06 | the estimate band, staffing, phase exit | phase sign-off | module layout (`D1`), provider choice |
| Architect | 01, 02, 03, 06 | internal structure and file layout (`D1`) | the component boundary | scope, provider, budget |
| Implementer | 02, 03, 04, 05 | implementation inside the `Spec` | each work package | anything in 01 §Out of scope |
| QA | 02, 04, 05 | test approach | acceptance evidence | scope, phase boundaries |

## Decisions

What a reader owns before they hand anything on. Anything not listed here is decided.

| # | Decision or acceptance | Who owns it | Default if unanswered | Where |
|---|---|---|---|---|
| 1 | the estimate band is the receiver's, not ours | delivery lead | ours stands, recorded in 06 | 05 |
| 2 | module and file layout | receiving architect | their house rule | D1 |
| 3 | provider supports idempotent keys | requester | local dedupe table, re-estimate WP-1.2.1 | A1 |

## Hand this to an agent

Paste as the first message of an implementer session:

```
Read docs/plan/2026-11-25-invoice-rework/v1.0/00-index.md, then 02, then WP-1.1.1 in 05.
Build only WP-1.1.1. Its spec is 04 §F1 and 03 §External contracts.
Done means: the acceptance cell in 05 passes and you show me the command output.
Do not touch 01 §Out of scope. Stop and ask if a fact you need is in neither 03 nor 04.
```

## Phases

| Phase | Outcome | Work packages |
|---|---|---|
| P1 | Partners can reconcile one month | WP-1.1.1, WP-1.2.1, WP-1.2.2 |
| P2 | Partners receive receipts automatically | WP-2.1.1 |

## Trace summary

- Requirements: 4 · covered: 4 · uncovered: 0
- Work packages: 4 · enablers: 1 · estimates: 12 dev-days total (band 10-14)
- Assumptions: 2 · Open questions: 1 · Delegated decisions: 1

## Start here

Read 01, then 05, then tell us the estimate band is yours and not ours.
