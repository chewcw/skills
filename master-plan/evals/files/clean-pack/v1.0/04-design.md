# Design

## Flows

### F1 - list line items

```mermaid
flowchart LR
  partner[partner] -->|month| api[api]
  api -->|lines| partner
  partner -->|cursor| api
```

| Step | Actor | Action | System response | On failure |
|---|---|---|---|---|
| 1 | partner | GET lines for a month | validates month and scope, returns page | 422 with field error |
| 2 | partner | sends the cursor | returns the next page, empty list at the end | 429 with retry-after |

## States

Two states, so the shape is drawn; the table carries the detail.

```mermaid
stateDiagram-v2
  [*] --> issued
  issued --> paid
  issued --> failed
  received --> [*]
```

| ID | State | Entered when | Exits to | Visible to |
|---|---|---|---|---|
| ST1 | issued | invoice finalised | paid, failed | partner |
| ST2 | received | provider webhook verified | none | internal |

## Permissions

| Action | anonymous | partner | admin | service |
|---|---|---|---|---|
| read lines | no | own only | any | yes |

## Rules and limits

| Rule | Value | Source |
|---|---|---|
| page size | 100 default, 500 max | R1 |
| charge attempts | two retries, then queued | R3 |

## Interfaces

The partner client calls one read endpoint, and the api validates the month and the scope
before it pages by cursor.

| Method and path | Request | Response | Errors |
|---|---|---|---|
| `GET /invoices/{month}/lines` | `month`, `cursor`, `limit` | line items with `next_cursor` | 422 bad month, 429 rate, 403 scope |

## Data shapes

LineItem is the entity the read path implements against, and the three columns the backfill
copies into it are what the shape settles.

| Entity | Field | Type | Null | Unique / index | Notes |
|---|---|---|---|---|---|
| LineItem | amount | decimal(12,2) | no | index on (invoice_id) | reconciles to the cent with the archive row |
| LineItem | tax | decimal(12,2) | no | — | carried from the archive row |
| LineItem | description | varchar(500) | no | — | truncated, never wrapped |

A payload schema or a seed fixture the receiver loads is text, not a picture: it lives here as a fenced `json` block, so the seal covers it and the changelog diff shows it.

```json
{
  "type": "object",
  "required": ["line_id", "amount"],
  "properties": {
    "line_id": { "type": "string", "pattern": "^lin_[a-z0-9_-]{1,80}$" },
    "amount": { "type": "number" }
  }
}
```

Binary test media are receiver-owned: the pack states the caps, `06 § Proof of handoff` verifies them, and the repository carries no media files.

## Failure and empty states

- Empty: a month with no invoice returns an empty list, not a 404.
- Partial: provider timeout queues the event and returns 202.
- Slow: past 400 ms p95 the partner sees a retry-after.

## Migration

The read path reads the archive table as well as the live one, so three columns move and
nothing else does.

- **What moves.** InvoiceLineArchive.amount is copied into LineItem.amount for rows the read path still returns, and the archive table stays as it is.
- **Volume.** 2.1M archive rows, of which roughly 4k have no matching LineItem and are left in place.
- **Backfill.** Batches of 5k by primary key, idempotent, safe to run twice.
- **Validation.** Row counts per month match on both sides, and a sample of 500 rows per month reconciles to the cent before the read path switches over.
- **Cutover.** The read path points at LineItem only when the counts and the sample both pass, Sam Okafor calls go, and the flag turns on for the api first. The archive table keeps taking writes until then, so nothing is pending between the last batch and the switch.
- **Rollback.** The read path falls back to the archive table when the flag is off, so an abandoned backfill leaves no half-migrated state to repair.
- **Rollback trigger.** A month whose counts disagree after the switch, or any read that returns a partial month, turns the flag back off; the on-call engineer calls it, and the archive table is still the readable source.

## Release and rollback

Release path: the new read path behind a flag, api first, then the queue worker. Reversed by turning the flag off. No step in this delivery is irreversible, because the archive table is never dropped.

- **Rollback trigger.** A partner-facing p95 above 800 ms for ten minutes, or a failed smoke check on the read endpoint, reverses the release; the on-call engineer calls it.
- **First deploy check.** One staging charge and one read: the log line with the request id, the receipt row it wrote, and a month of lines that pages by cursor without gaps.
- **`GET /invoices/{month}/lines` gains cursor paging.** Additive for partners already sending a limit, breaking only for a caller that relied on offset ordering, and no partner does today (A2).
- **`POST /v1/charge` response gains `receipt_id`.** Additive, no version bump, no caller change required.

## Edge cases

- **E1 — Duplicate submit.** The second charge with the same idempotency key returns the first receipt and calls Acme Pay once.
- **E2 — Zero line items.** A month with no invoice returns an empty list, not a 404.
- **E3 — Charge at the rate limit.** A partner over 50 rps gets the partner client's 429 with retry-after, and nothing is queued for them.
- **E4 — Clock skew between api and worker.** Every timestamp comes from the store clock, so the two processes cannot disagree about which charge came first.
- **E5 — Refund larger than the settled amount.** Acme Pay rejects it, the client surfaces a dependency error, and the retry loop does not run.
- **E6 — Two writes racing on one charge row.** The receipt write and the retry write land on the same row; the store's row lock orders them, and both write the same receipt, so the row ends identical either way.

## Screens

[N/A - no UI surface]
