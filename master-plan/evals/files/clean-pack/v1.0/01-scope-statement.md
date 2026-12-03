# Scope statement

## Problem

Partners receive a monthly PDF with no line-item detail, so reconciliation takes three days and two emails per partner.

## Outcome

A partner can pull their own line items and reconcile a month without contacting support.

## In scope

- Line-item read API for partners.
- Payment provider client for charges and refunds.
- Webhook receipt on successful charge.

## Out of scope

| Not doing | Reason |
|---|---|
| Self-serve refund UI | Not needed for the outcome; deferred until partners ask |
| Multi-currency | Phase 3 commercial decision, not built now |
| Historical PDF backfill | Existing archive is sufficient |

## Deferred

| Deferred | Revisit when |
|---|---|
| Partner-facing dashboard | When more than 20 partners use the API weekly |

## Constraints

Technical and contractual limits on the solution. A delivery date, a budget, or a team
headcount is not one: the receiving team plans its own delivery.

| Kind | Value | Hard or soft |
|---|---|---|
| Compliance | PCI scope avoided by using hosted fields | hard |
| Platform | existing billing store stays; no new datastore | hard |
| Vendor / licence | Acme Pay contract already signed | hard |
| Data residency | partner invoice data stays in the EU region | hard |

## Assumptions

| ID | Assumption | If wrong | Lands in |
|---|---|---|---|
| A1 | Provider supports idempotent charge keys | retry logic needs a local dedupe table | WP-1.2.1 |
| A2 | Partner volume stays under 50 rps | caching layer becomes required scope | WP-1.1.1 |

## Authority

| Role | Person | Power |
|---|---|---|
| Accepts delivery | Dana Reyes | signs off phases |
| Approves scope change | Dana Reyes | sole authority after seal |
