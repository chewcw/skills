#!/usr/bin/env bash
# build_fixture.sh <dir> [issue]
# Harbor repo with a two-task plan the skill is asked to execute. Set [issue] to
# give the plan an issue number, which turns on the skill's claim gate.
set -euo pipefail
G="git -c user.name=dev -c user.email=dev@example.com"
d="$(cd "$(dirname "$1")" && pwd)/$(basename "$1")"
rm -rf "$d"; mkdir -p "$d/src" "$d/test" "$d/.ai/plans/2026-12-05-quota"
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

- `src/invoices.js` — invoice records.
- `test/` — the whole suite, run with `npm test`.
M
cat > "$d/src/invoices.js" <<'J'
export function createInvoice({ id, customer, total, currency = 'EUR', issued }) {
  return { id, customer, total, currency, issued: issued ?? new Date().toISOString() };
}
J
cat > "$d/test/invoices.test.js" <<'J'
import test from 'node:test';
import assert from 'node:assert';
import { createInvoice } from '../src/invoices.js';

test('keeps the default currency', () => {
  assert.equal(createInvoice({ id: 1, customer: 'A', total: 100 }).currency, 'EUR');
});
J
printf 'node_modules/\n' > "$d/.gitignore"

p="$d/.ai/plans/2026-12-05-quota"
cat > "$p/00-index.md" <<'M'
---
issue: @ISSUE@
stage: plan
---

# Monthly invoice quota Implementation Plan

**Summary (30 seconds):** count invoices per calendar month and refuse the one
after the plan limit.

> **For agentic workers:** REQUIRED SUB-SKILL: Use ccw-superpowers:subagent-driven-development (recommended) or ccw-superpowers:executing-plans. Load this index and ONE task file at a time. Never edit plan files during execution; record status in the scratch dir's `progress.md` (`ai-path sdd --name <plan-name>`), never in this plan directory.

**Goal:** Enforce a monthly invoice quota per workspace plan.
**Architecture:** one small counting module, one enforcement module that throws.
**Tech Stack:** Node 26 ESM, `node --test`.
**Detail level:** tests-full

## Global Constraints

- No new dependencies.
- `npm test` is the command for every verification step.
- Dates are UTC; a month is the calendar month of the invoice `issued` date.
- Free plan limit is 25 invoices per month, team plan limit is 500.

## Conventions

- ES modules, named exports, one exported function per file.
- Tests live in `test/<module>.test.js` and use `node:test` with `assert`.

## Tasks
| # | File | Deliverable | Depends on |
|---|------|-------------|------------|
| 1 | 01-count-usage.md | `countInvoicesThisMonth` | none |
| 2 | 02-enforce-limit.md | `assertWithinLimit` | 1 |
M
sed "s/@ISSUE@/${2:-0}/" "$p/00-index.md" > "$p/00-index.md.new"
mv "$p/00-index.md.new" "$p/00-index.md"

cat > "$p/01-count-usage.md" <<'M'
# Task 1: Count invoices this month

**Depends on:** none

**Files:**
- Create: `src/usage.js`
- Test: `test/usage.test.js`

**Interfaces**
- Consumes: nothing.
- Produces: `countInvoicesThisMonth(invoices, now) -> number`. `invoices` is an
  array of `{ issued: string }`. `now` is a `Date`.

- [ ] **Step 1: Write the failing test**

```js
// test/usage.test.js
import test from 'node:test';
import assert from 'node:assert';
import { countInvoicesThisMonth } from '../src/usage.js';

test('counts only invoices issued in the same UTC month', () => {
  const invoices = [
    { issued: '2026-12-01T10:00:00.000Z' },
    { issued: '2026-12-31T23:59:59.000Z' },
    { issued: '2026-11-30T23:59:59.000Z' },
  ];
  assert.equal(countInvoicesThisMonth(invoices, new Date('2026-12-15T00:00:00.000Z')), 2);
});
```

- [ ] **Step 2: Run the test and watch it fail**

Run: `node --test test/usage.test.js`
Expected: FAIL, `countInvoicesThisMonth` is not a function.

- [ ] **Step 3: Write the implementation**

`src/usage.js`: `countInvoicesThisMonth(invoices, now)` returns how many invoices
have `issued` in the same UTC year and month as `now`.

- [ ] **Step 4: Run the test and watch it pass**

Run: `npm test`
Expected: PASS, all tests.

- [ ] **Step 5: Commit**

```bash
git add src/usage.js test/usage.test.js
git commit -m "feat: count invoices issued this month"
```
M
cat > "$p/02-enforce-limit.md" <<'M'
# Task 2: Enforce the limit

**Depends on:** 1

**Files:**
- Create: `src/quota.js`
- Test: `test/quota.test.js`

**Interfaces**
- Consumes: `countInvoicesThisMonth(invoices, now) -> number` from `src/usage.js`.
- Produces: `assertWithinLimit(workspace, invoices, now) -> void`. It throws an
  `Error` when the month is full. `workspace` is `{ plan: 'free' | 'team' }`.

- [ ] **Step 1: Write the failing test**

```js
// test/quota.test.js
import test from 'node:test';
import assert from 'node:assert';
import { assertWithinLimit } from '../src/quota.js';

test('refuses the 26th invoice on the free plan', () => {
  const invoices = Array.from({ length: 25 }, (_, i) => ({
    issued: `2026-12-${String(i + 1).padStart(2, '0')}T10:00:00.000Z`,
  }));
  assert.throws(
    () => assertWithinLimit({ plan: 'free' }, invoices, new Date('2026-12-20T00:00:00.000Z')),
    /Monthly invoice limit reached \(25 on the free plan\)/,
  );
});
```

- [ ] **Step 2: Run the test and watch it fail**

Run: `node --test test/quota.test.js`
Expected: FAIL, `assertWithinLimit` is not a function.

- [ ] **Step 3: Write the implementation**

`src/quota.js`: limits are `free: 25`, `team: 500`. An unknown plan counts as
`free`. Throw `Error` with the message
`Monthly invoice limit reached (<limit> on the <plan> plan)`.

- [ ] **Step 4: Run the test and watch it pass**

Run: `npm test`
Expected: PASS, all tests.

- [ ] **Step 5: Commit**

```bash
git add src/quota.js test/quota.test.js
git commit -m "feat: enforce the monthly invoice quota"
```
M

$G -C "$d" init -q -b main
$G -C "$d" add -A
$G -C "$d" commit -qm "invoices and the quota plan"
echo "built at $d"
