# Scope statement

## Problem

Partners receive a monthly PDF with no line-item detail, so reconciliation takes three days and two emails per partner.

## Outcome

A partner can pull their own line items and reconcile a month without contacting support. The
measure is the partner question count in the support inbox, read monthly by the support owner;
it falls as partners move over.

## Current state

- **Who uses it now.** Forty-two partners reconcile from a monthly PDF, and two staff answer the email questions that follow.
- **What exists now.** The billing store already holds every invoice and line item; the PDF generator and the manual reconciliation sit on top of raw queries.
- **What must keep working.** The PDF must keep going out on the first working day of the month until partners have moved over, and the existing read replica must not be repointed.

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
headcount is not one: the builder plans its own delivery.

| Kind | Value | Hard or soft |
|---|---|---|
| Compliance | PCI scope avoided by using hosted fields | hard |
| Platform | existing billing store stays; no new datastore | hard |
| Vendor / licence | Acme Pay contract already signed | hard |
| Data residency | partner invoice data stays in the EU region | hard |

## Assumptions

| ID | Assumption | If wrong | Lands in | Status | Superseded by | Reopened by |
|---|---|---|---|
| A1 | Provider supports idempotent charge keys | retry logic needs a local dedupe table | WP-1.2.1 | active | - | - |
| A2 | Partner volume stays under 50 rps | caching layer becomes required scope | WP-1.1.1 | active | - | - |

## Authority

| Role | Person | Power |
|---|---|---|
| Accepts delivery | Dana Reyes | signs off phases |
| Approves scope change | Dana Reyes | sole authority after seal |
