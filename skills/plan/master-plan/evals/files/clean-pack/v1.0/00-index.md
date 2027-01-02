---
pack: invoice-rework
title: Invoice rework for partner billing
status: ready
version: 1.0
date: 2026-11-25
requester: Dana Reyes
tech_lead: Sam Okafor
roadmap: payload
release: REL-1
roadmap_revision: 1
rules_version: 1
source_artifacts:
  - path: source-prd.md
    sha256: 727cc9e707c7fc34b94bae1edffa8307d19ff78a3c189dc4a110b0016285345b
    kind: prd
id_map:
  - source: RQ-01
    target: R1
  - source: RQ-02
    target: R2
  - source: RQ-03
    target: R3
  - source: RQ-04
    target: R4
  - source: RQ-05
    target: R5
  - source: RQ-06
    target: R20
  - source: RQ-07
    target: R21
  - source: RQ-08
    target: R22
questions_asked: 6
---

# Invoice rework for partner billing

**Summary (30 seconds):** Partners need invoices they can reconcile without emailing us. This delivers a line-item API, a payment client, and webhook receipts.

**This pack is:** the agreed boundary, the requirement set, the solution shape, and the work breakdown.
**This pack is not:** an execution plan, a schedule, or a cost baseline.

## Read this if you are

| Role | Read | You decide | You build or accept | You must not decide |
|---|---|---|---|---|
| Requester | 01, 02, 06 | the boundary, and any change after the seal | the outcome | module layout (`D1`), provider choice |
| Architect | 01, 02, 03, 06 | internal structure and file layout (`D1`) | the component boundary | scope, provider choice |
| Implementer | 02, 03, 04, 05 | implementation inside the `Spec`, and how long each package takes | each work package | anything in 01 §Out of scope |
| QA | 02, 04, 05 | test approach | acceptance evidence | scope, phase boundaries |

## Decisions

What a reader owns before they hand anything on. Anything not listed here is decided.

| # | Decision or acceptance | Who owns it | Default if unanswered | Where |
|---|---|---|---|---|
| 1 | how long the work takes is the builder's judgement, not ours | builder | the pack carries no number and the builder sizes it | 05 |
| 2 | module and file layout | builder architect | their house rule | D1 |
| 3 | provider supports idempotent keys | requester | local dedupe table, retry policy is rewritten | A1 |

## Load-bearing assumptions

- `A1` — the provider supports idempotent charge keys. If wrong: the retry logic needs a local dedupe table, and WP-1.2.1 changes shape rather than growing.

## Vocabulary

| Term | Here it means |
|---|---|
| invoice | the monthly statement, not the line item: one invoice holds many lines |
| line item | one charge on an invoice, and the unit the API returns |
| partner | an external billing customer, never an internal team |
| charge | the request to Acme Pay for one invoice total |

## Where things live

The seven documents describe the system; this is where to find it.

- Repository: `git@internal:billing/invoices-api.git`, and the queue worker ships in the same image
- Tracker: the `invoice-rework` board in the work tracker
- Dashboards and logs: the partner-gateway dashboard, and the dead-letter queue for parked charges
- Staging: `https://staging.invoices.example`, access on request from Sam Okafor

## Changed since the last seal

[none - first seal]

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
- Work packages: 4 · enablers: 1
- Assumptions: 2 · Open questions: 1 · Delegated decisions: 1

## Excluded boundary

This pack excludes a self-serve refund UI, multi-currency, and historical PDF backfill.
Those lines are the binding out-of-scope rows in 01.

## First work package

WP-1.1.1 comes first.
Its proof is a month of lines returning with a stable cursor on 10k rows.

## Start here

Read 01, then 05, then own the sizing: this pack carries no estimate.

## What you owe back

Your own sizing, your spec, the exercises in 06 § Proof of handoff, and a written answer on
anything in 06 § Handoff acceptance you disagree with before you start.
