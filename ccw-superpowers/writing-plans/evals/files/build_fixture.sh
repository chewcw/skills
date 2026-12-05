#!/usr/bin/env bash
# build_fixture.sh <quota|split> <target-dir>
# Harbor repo plus a spec under .ai/specs/ that the plan is written from.
set -euo pipefail
G="git -c user.name=dev -c user.email=dev@example.com"
kind="$1"; d="$(cd "$(dirname "$2")" && pwd)/$(basename "$2")"
rm -rf "$d"; mkdir -p "$d/src" "$d/test" "$d/.ai/specs"
cat > "$d/package.json" <<'J'
{
  "name": "harbor",
  "version": "1.2.0",
  "private": true,
  "type": "module",
  "scripts": { "test": "node --test" }
}
J
cat > "$d/README.md" <<'M'
# Harbor

Invoice workspace for a small accounting team.

- `src/filters.js` — saved filter definitions used by the invoice list screen.
- `src/invoices.js` — invoice records and the list query.
- `test/` — the whole suite, run with `npm test`.
M
cat > "$d/src/filters.js" <<'J'
const filters = new Map();

export function saveFilter(id, definition) {
  filters.set(id, { ...definition });
  return filters.get(id);
}

export function getFilter(id) {
  return filters.get(id) ?? null;
}

export function listFilters() {
  return [...filters.entries()].map(([id, definition]) => ({ id, ...definition }));
}

export function deleteFilter(id) {
  return filters.delete(id);
}
J
cat > "$d/src/invoices.js" <<'J'
export function createInvoice({ id, customer, total, currency = 'EUR' }) {
  return { id, customer, total, currency, issued: new Date().toISOString() };
}

export function totalsByCurrency(invoices) {
  const totals = {};
  for (const invoice of invoices) {
    totals[invoice.currency] = (totals[invoice.currency] ?? 0) + invoice.total;
  }
  return totals;
}
J
cat > "$d/test/filters.test.js" <<'J'
import test from 'node:test';
import assert from 'node:assert';
import { saveFilter, getFilter, listFilters, deleteFilter } from '../src/filters.js';

test('saves and reads a filter', () => {
  saveFilter('open', { label: 'Open', status: 'open' });
  assert.deepEqual(getFilter('open'), { label: 'Open', status: 'open' });
});

test('lists and deletes filters', () => {
  assert.equal(listFilters().length, 1);
  assert.equal(deleteFilter('open'), true);
  assert.equal(getFilter('open'), null);
});
J
cat > "$d/test/invoices.test.js" <<'J'
import test from 'node:test';
import assert from 'node:assert';
import { createInvoice, totalsByCurrency } from '../src/invoices.js';

test('sums totals per currency', () => {
  const invoices = [
    createInvoice({ id: 1, customer: 'A', total: 100 }),
    createInvoice({ id: 2, customer: 'B', total: 50, currency: 'USD' }),
  ];
  assert.deepEqual(totalsByCurrency(invoices), { EUR: 100, USD: 50 });
});
J
printf 'node_modules/\n' > "$d/.gitignore"

cat > "$d/.ai/specs/2026-12-05-quota-design.md" <<'M'
# Usage quotas per workspace — design

Date: 2026-12-05
Status: approved

## What we are building

A monthly invoice quota per workspace. Each workspace has a plan (`free` or `team`)
that sets how many invoices it may create in a calendar month. Creating invoice
number N+1 in a month is refused with a clear error.

## Terms

- **Workspace**: one accounting team. It is the unit that owns invoices.
- **Quota**: invoices created in one calendar month, counted by the `issued` date.
- **Plan limits**: `free` allows 25 invoices per month, `team` allows 500.

## Requirements

R1. A workspace record holds `id`, `name` and `plan`.
R2. `createInvoice` refuses to create invoice 26 in a month for a `free` workspace.
R3. The refusal error message is `Monthly invoice limit reached (25 on the free plan)`.
R4. `team` workspaces are limited to 500 invoices per month.
R5. Counting uses the `issued` date of each invoice, in UTC.
R6. A workspace on an unknown plan is treated as `free`.
R7. The quota check runs inside `createInvoice`, before the record is added to any
    list the caller keeps.
R8. Monthly usage per workspace can be read without scanning all invoices.

## Non-goals

- Buying more quota, upgrades, or billing.
- Per-user limits.
- Emailing anyone about the limit.

## Open questions

None. The numbers above are final.
M

cat > "$d/.ai/specs/2026-12-05-billing-split-design.md" <<'M'
# Billing split — design

Date: 2026-12-05
Status: approved

## What we are building

Two independent subsystems that will ship separately.

### Part A — Invoice PDF export

Render one invoice as a PDF a customer can be sent. Must work with no network.

### Part B — Stripe subscription sync

Keep a local copy of each workspace's subscription state in step with Stripe
webhooks, including payment failures and cancellations.

## Requirements

A1. A function renders one invoice to a PDF buffer.
A2. The PDF shows customer, total and currency.
B1. A webhook handler accepts `invoice.paid` and `customer.subscription.deleted`.
B2. Subscription state is stored per workspace and survives restart.
B3. A failed payment marks the workspace `past_due`.

## Non-goals

- Dunning emails.
- Proration.
M

$G -C "$d" init -q -b main
$G -C "$d" add -A
$G -C "$d" commit -qm "saved filters, invoice totals, and two specs"
echo "built $kind at $d"
