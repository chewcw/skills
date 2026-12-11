#!/usr/bin/env bash
# build_drift_fixture.sh <target-dir>
# A small repo where one spec names a file that later commits changed, and a second
# spec was written after those commits. Prints the target dir and the stale spec's base.
set -euo pipefail
G="git -c user.name=dev -c user.email=dev@example.com"
d="$(cd "$(dirname "$1")" && pwd)/$(basename "$1")"
rm -rf "$d"; mkdir -p "$d/src" "$d/.ai/specs"
cat > "$d/src/filters.js" <<'J'
const filters = new Map();

export function saveFilter(id, definition) {
  filters.set(id, { ...definition });
  return filters.get(id);
}
J
cat > "$d/src/invoices.js" <<'J'
export const invoices = [];

export function addInvoice(invoice) {
  invoices.push(invoice);
  return invoice;
}
J
git -C "$d" init -q -b main
$G -C "$d" add -A
$G -C "$d" commit -qm "add filter storage and invoice list"
base1="$($G -C "$d" rev-parse HEAD)"
cat > "$d/.ai/specs/2026-12-05-quota-design.md" <<M
---
topic: quota
status: ready
gate: passed
repo: example/harbor
issue: 0
spec_in: body
revision: 1
base: $base1
touches:
  - src/filters.js
---

# Invoice quota

## Problem Statement

A free workspace can create more invoices than its plan allows.

## Solution

Refuse invoice 26 in a calendar month for a \`free\` workspace.
M
$G -C "$d" add -A
$G -C "$d" commit -qm "record the quota spec"
cat > "$d/src/filters.js" <<'J'
const filters = new Map();

export function upsertFilter(id, definition) {
  filters.set(id, { ...definition });
  return filters.get(id);
}
J
$G -C "$d" add -A
$G -C "$d" commit -qm "rename saveFilter to upsertFilter"
cat > "$d/src/filters.js" <<'J'
const filters = new Map();

export function upsertFilter(id, definition) {
  filters.set(id, { ...definition });
  return filters.get(id);
}

export function listFilters() {
  return [...filters.keys()];
}
J
$G -C "$d" add -A
$G -C "$d" commit -qm "add filter listing"
cat > "$d/src/filters.js" <<'J'
const filters = new Map();

export function upsertFilter(id, definition) {
  filters.set(id, { ...definition });
  return filters.get(id);
}

export function listFilters() {
  return [...filters.keys()];
}

export function deleteFilter(id) {
  return filters.delete(id);
}
J
$G -C "$d" add -A
$G -C "$d" commit -qm "add filter deletion"
cat > "$d/README.md" <<'M'
# Harbor

Invoice workspace.
M
$G -C "$d" add -A
$G -C "$d" commit -qm "add the readme"
head="$($G -C "$d" rev-parse HEAD)"
cat > "$d/.ai/specs/2026-12-07-fresh-design.md" <<M
---
topic: fresh
status: ready
gate: passed
repo: example/harbor
issue: 0
spec_in: body
revision: 1
base: $head
touches:
  - src/filters.js
---

# Filter listing

## Problem Statement

The list screen cannot show the saved filter names.
M
$G -C "$d" add -A
$G -C "$d" commit -qm "record the filter listing spec"
echo "$d $base1"
