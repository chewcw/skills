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

| Kind | Value | Hard or soft |
|---|---|---|
| Deadline | none | soft |
| Budget | not set | soft |
| Team | 2 backend devs, 1 part-time QA | hard |
| Compliance | PCI scope avoided by using hosted fields | hard |
| Vendor / licence | payment provider contract already signed | hard |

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
