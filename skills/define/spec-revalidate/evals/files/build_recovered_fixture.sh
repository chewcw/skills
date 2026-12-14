#!/usr/bin/env bash
# build_recovered_fixture.sh <target-dir>
# A repo whose spec was recovered from the tracker, so its base is the recovery
# commit, and whose touched file changed after that commit. Prints the dir and base.
set -euo pipefail
G="git -c user.name=dev -c user.email=dev@example.com"
d="$(cd "$(dirname "$1")" && pwd)/$(basename "$1")"
rm -rf "$d"; mkdir -p "$d/src" "$d/.ai/specs"
printf 'export const filters = new Map();\n' > "$d/src/filters.js"
git -C "$d" init -q -b main
$G -C "$d" add -A
$G -C "$d" commit -qm "add filter storage"
base=$($G -C "$d" rev-parse HEAD)
cat > "$d/.ai/specs/2026-12-12-101500-filter-labels-design.md" <<M
---
topic: filter-labels
status: ready
gate: passed — recovered 2026-12-12 from tracker
issue: 41
revision: 1
recovered: 2026-12-12
base: $base
touches:
  - src/filters.js
---

## Problem Statement

A saved filter carries an id and no readable label, so the list screen shows raw ids.

## Solution

Every saved filter carries a label, and a caller reads it back by id.
M
printf 'export const filters = new Map();\nexport function filterLabel(id) {\n  return filters.get(id)?.label ?? null;\n}\n' > "$d/src/filters.js"
$G -C "$d" add -A
$G -C "$d" commit -qm "read a label back by id"
echo "built $d, base $base"
