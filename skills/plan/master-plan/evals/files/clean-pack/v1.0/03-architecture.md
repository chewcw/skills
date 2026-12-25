# Architecture

Scope: contracts and boundaries. Internal structure is delegated, see 06.

## Context

Something outside this delivery calls in, and everything inside stays behind one component.

- The partner client calls the invoices-api, and only a read request crosses with it.
- The invoices-api reads the billing store, and no write leaves the component on that path.
- The invoices-api calls the payment client, and the charge payload crosses with it.
- The payment client posts to Acme Pay, and the idempotency key crosses to the provider.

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
| Acme Pay | in | POST /v1/receipts {charge_id, signature} | webhook secret | replay rejected, job parks | 10 rps |
| Partner client | in | GET /invoices/{month}/lines {cursor, limit} | oauth token | 429 with retry-after | 50 rps |

## Data

| Entity | Owner | Key fields | Retention | Personal data | New or existing |
|---|---|---|---|---|---|
| Invoice | billing store | id, partner_id, month, status | 7 years | no | existing |
| LineItem | billing store | id, invoice_id, amount, tax, description | 7 years | no | existing |
| InvoiceLineArchive | billing store | id, invoice_id, amount | 7 years | no | existing |

## Auth

Partners authenticate with an oauth token scoped to their partner id, and the invoices-api checks
that scope on every read. No cross-partner read is possible even if a request reaches the api.

- The partner client authenticates against the Acme identity issuer and receives a token carrying
  the partner id and an `invoice:read` scope.
- The invoices-api checks the scope against the partner id from the path on every read, so a
  cross-partner read fails at the api rather than at the partner gateway.
- The queue worker is not reachable from outside, so it carries no token and trusts the job it was
  handed.

```mermaid
sequenceDiagram
  participant C as partner client
  participant I as identity issuer
  participant A as invoices-api
  C->>I: authenticate
  I-->>C: token with partner id and scope
  C->>A: GET with token
  A->>A: check scope against partner id
```

## NFR numbers

| Property | Target | Source |
|---|---|---|
| p95 latency | 400 ms | R20 |
| retention | 7 years | R21 |

## Runtime

One scenario, and it is the only call chain in this delivery that leaves the process.

**Charge created.** The partner posts a charge to the invoices api, which writes the charge row and enqueues the job, answering 202. The queue worker calls the payment client, the payment client posts to Acme Pay with the idempotency key from the charge row, and the receipt is written back to that row. An Acme Pay timeout is retried twice inside the client and then queued again, so the partner sees `pending` until a receipt lands.

```mermaid
sequenceDiagram
  participant P as Partner client
  participant A as invoices-api
  participant Q as queue
  participant C as payment client
  participant X as Acme Pay
  P->>A: POST /v1/charge
  A->>Q: enqueue charge
  Q->>C: charge
  C->>X: POST /v1/charge
  X-->>C: receipt
```

## Deployment

One region, one service, and the existing billing store is not redeployed.

- **staging.** The provider sandbox with synthetic rows, deployed by CI on every merge. The store is a restored copy, so a bad migration shows up here first.
- **prod.** EU region, the invoices-api autoscaled behind the existing partner gateway with a floor of two tasks, and the queue worker scaled on queue depth. Releases replace one task at a time and are reversed by putting the previous task definition back.

```mermaid
flowchart LR
  gateway[partner gateway] --> api[invoices-api]
  api --> store[(billing store)]
  api --> queue[(queue)]
```

## Alternatives considered

- **Offset pagination.** Rejected. R1 asks for a stable cursor across inserts, and offsets shift a page when a row lands mid-read. Accepted cost: the client has to carry an opaque token.
- **Webhooks raised directly from the read path.** Rejected. The read path would then depend on Acme Pay availability for a request that only reads. Accepted cost: one more process to operate, the queue worker.

## Pinned decisions

| Decision | Source |
|---|---|
| Hosted fields, no card data stored | PRD 5.1 |
| Provider is Acme Pay | contract signed 2026-10-14 |
| Cursor pagination, not offset | R1 |

## Cross-cutting concepts

- **Logging.** One JSON line per request with the request id propagated through the queue, and no partner data in the line.
- **Errors.** Four classes: validation, auth, dependency, internal. Each maps to one status code and one log level in the api error module.
- **Config and secrets.** Environment variables for config, the Acme Pay key from the parameter store, and nothing secret in the image or the repo.
- **Retry and timeout budget.** Two retries inside the payment client, 2 s each, then the job returns to the queue with a delay. Acme Pay's 10 rps limit is the reason the worker runs one job at a time per partner.
- **Migrations.** Forward only, applied before the new task starts. Each migration completes at one cutover. The cutover retires the old columns.
- **Audit trail.** Every charge state change writes actor, before, and after; the row keeps the request id.
- **Metrics and alerts.** Charge latency and queue depth on the partner dashboard, an alert when the dead-letter queue holds a job for more than an hour, and a page when p95 passes 800 ms. A delivery nobody measures fails in a caller's log.
- **Personal data.** [N/A - none]: the store holds partner ids and amounts, and no name, address, or card data crosses a boundary in this delivery.
- **Caching.** None in this delivery. Revisit when partner volume passes A2.
- **Time.** All timestamps come from the store clock, stored in UTC, rendered in the partner's zone.
- **i18n.** [N/A - single locale, copy lives in the string table]

## Known limitations

- **The billing store has no foreign key from LineItem to Invoice.** The application maintains the link, so a read path that joins on the raw column can return a line whose invoice has been deleted.
- **InvoiceLineArchive is written but never read.** Nothing verifies that it matches the live table, so it is not a backup and must not be treated as one.
- **The Acme Pay client has no circuit breaker.** A provider outage becomes a queue that grows until someone notices.

## Delegated

See 06-delegated-and-open.md.
