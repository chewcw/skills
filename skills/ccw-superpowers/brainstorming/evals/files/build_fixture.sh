#!/usr/bin/env bash
# build_fixture.sh <dir>
# A small working app: saved filters behind a tiny service API, with tests.
set -euo pipefail
G="git -c user.name=dev -c user.email=dev@example.com"
d="$(cd "$(dirname "$1")" && pwd)/$(basename "$1")"
rm -rf "$d"; mkdir -p "$d/src" "$d/test"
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
$G -C "$d" init -q -b main
$G -C "$d" add -A
$G -C "$d" commit -qm "saved filters and invoice totals"
echo "built at $d"
