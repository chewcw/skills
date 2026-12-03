# Architecture

Scope: contracts and boundaries. Internal structure is delegated, see 06.

## Context

Partner client calls the invoices API, which reads the billing store and calls the payment provider.

```mermaid
flowchart LR
  partner[Partner client] -->|GET lines| api[invoices-api]
  api -->|read| store[(billing store)]
  api -->|charge| pay[payment client]
  pay -->|POST /v1/charge| acme[Acme Pay]
```

## Components

| Component | Responsibility | Owns data | New or existing |
|---|---|---|---|
| invoices-api | serve line-item reads | no | new |
| billing store | invoice and line-item rows | Invoice, LineItem | existing |
| payment client | charge and refund calls | no | new |

## External contracts

| System | Direction | Operation and payload shape | Auth | Failure mode | Limits |
|---|---|---|---|---|---|
| Acme Pay | out | POST /v1/charge {amount, currency, idempotency_key} | api key | retry twice, then queue | 10 rps |
| Partner client | in | GET /invoices/{month}/lines {cursor, limit} | oauth token | 429 with retry-after | 50 rps |

## Data

| Entity | Owner | Key fields | Retention | Personal data |
|---|---|---|---|---|
| Invoice | billing store | id, partner_id, month, status | 7 years | no |
| LineItem | billing store | id, invoice_id, amount, tax, description | 7 years | no |

## Auth

Partners authenticate with an oauth token scoped to their partner id. The API checks the scope on every read; no cross-partner reads are possible.

## NFR numbers

| Property | Target | Source |
|---|---|---|
| p95 latency | 400 ms | R20 |
| retention | 7 years | R21 |

## Environments

| Environment | Purpose | Data | Who deploys |
|---|---|---|---|
| staging | provider sandbox | synthetic | CI |

## Pinned decisions

| Decision | Source |
|---|---|
| Hosted fields, no card data stored | PRD 5.1 |
| Provider is Acme Pay | contract signed 2026-10-14 |
| Cursor pagination, not offset | R1 |

## Delegated

See 06-delegated-and-open.md.
