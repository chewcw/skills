#!/usr/bin/env bash
# build_stale_plan_fixture.sh <target-dir>
# A repo with a sealed plan whose recorded base predates a rename in the file the plan changes.
set -euo pipefail
G="git -c user.name=dev -c user.email=dev@example.com"
d="$(cd "$(dirname "$1")" && pwd)/$(basename "$1")"
plan="$d/.ai/plans/2026-12-01-120000-quota"
rm -rf "$d"; mkdir -p "$d/src" "$d/.ai/specs" "$plan"
cat > "$d/src/quota.js" <<'J'
export function allowed(plan, count) {
  return plan !== 'free' || count < 25;
}
J
git -C "$d" init -q -b main
$G -C "$d" add -A
$G -C "$d" commit -qm "add the quota check"
base="$($G -C "$d" rev-parse HEAD)"
cat > "$d/.ai/specs/2026-12-05-quota-design.md" <<M
---
topic: quota
status: ready
gate: passed
repo: example/harbor
issue: 0
spec_in: body
revision: 1
base: $base
touches:
  - src/quota.js
---

# Invoice quota

## Problem Statement

A free workspace can create more invoices than its plan allows.

## Solution

Refuse invoice 26 in a calendar month for a free workspace.
M
cat > "$plan/00-index.md" <<M
---
issue: 0
stage: plan
spec: .ai/specs/2026-12-05-quota-design.md@1
base: $base
---

# Quota Implementation Plan

**Goal:** name the free plan limit instead of a bare number.

## Global Constraints

- Node ESM. No dependencies.

## Conventions

- Tests run with node --test.

## Tasks

| # | File | Deliverable | Depends on |
|---|------|-------------|------------|
| 1 | 01-quota.md | the free limit has a name | none |
M
cat > "$plan/01-quota.md" <<'M'
# Task 1: Name the free limit

**Depends on:** none

**Files:**
- Modify: `src/quota.js`

- [ ] **Step 1: Add the constant**

```javascript
// src/quota.js
export const FREE_LIMIT = 25;
```

- [ ] **Step 2: Use it**

Replace the bare 25 inside the exported check with `FREE_LIMIT`.

Run: `node --input-type=module -e "import('./src/quota.js').then(m => console.log(m.FREE_LIMIT))"`
Expected: `25`.
M
( cd "$plan" && sha256sum [0-9][0-9]-*.md > SEAL.sha256 )
$G -C "$d" add -A
$G -C "$d" commit -qm "record the quota spec and the sealed plan"
cat > "$d/src/quota.js" <<'J'
export function isAllowed(plan, count) {
  return plan !== 'free' || count < 25;
}
J
$G -C "$d" add -A
$G -C "$d" commit -qm "rename allowed to isAllowed"
echo "$d $base"
