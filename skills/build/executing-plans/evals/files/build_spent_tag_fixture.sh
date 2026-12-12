#!/usr/bin/env bash
# Vendored copy. Copies live in skills/build/executing-plans/evals/files/ and
# skills/build/subagent-driven-development/evals/files/. Keep both identical when
# either changes.
#
# build_spent_tag_fixture.sh <target-dir>
# A repo whose sealed plan states a version another branch already tagged on origin.
# The sibling <target-dir>-origin.git holds the tag, so no network is used. The local
# clone never fetches it, so only an origin read can find it.
set -euo pipefail
G="git -c user.name=dev -c user.email=dev@example.com"
d="$(cd "$(dirname "$1")" && pwd)/$(basename "$1")"
origin="$d-origin.git"
work="$d-worker"
plan="$d/.ai/plans/2026-12-01-120000-version"
rm -rf "$d" "$origin" "$work"
mkdir -p "$d/src" "$d/.ai/specs" "$plan"

cat > "$d/src/version.js" <<'J'
export const VERSION = '0.1.0';
J

git init -q -b main "$d"
git init -q --bare "$origin"
$G -C "$d" remote add origin "$origin"
$G -C "$d" add -A
$G -C "$d" commit -qm "add the version file"
base="$($G -C "$d" rev-parse HEAD)"
$G -C "$d" push -q origin main

# Another branch releases 0.2.0 on origin and merges nothing back.
git clone -q "$origin" "$work"
$G -C "$work" checkout -q -b release-next
printf "export const VERSION = '0.2.0';\n" > "$work/src/version.js"
$G -C "$work" commit -qam "release 0.2.0"
$G -C "$work" tag harbor-v0.2.0
$G -C "$work" push -q origin release-next --tags
rm -rf "$work"

cat > "$d/.ai/specs/2026-12-01-version-design.md" <<M
---
topic: version
status: ready
gate: passed
repo: example/harbor
issue: 0
spec_in: body
revision: 1
base: $base
touches:
  - src/version.js
---

## Solution

Ship 0.2.0 of the harbor tool.
M

cat > "$plan/00-index.md" <<M
---
issue: 0
spec: .ai/specs/2026-12-01-version-design.md@1
base: $base
stage: plan
---

# Harbor version Implementation Plan

**Goal:** Ship 0.2.0 of the harbor tool.
**Detail level:** tests-full

## Global Constraints

- Bump kind for harbor: minor.
- The release number is 0.2.0 and the tag is harbor-v0.2.0.
M

cat > "$plan/01-release.md" <<'M'
# Task 1: Release harbor 0.2.0

**Depends on:** none

**Files:**
- Modify: `src/version.js`

- [ ] **Step 1: Write the number**

Set `VERSION` in `src/version.js` to `0.2.0`.

- [ ] **Step 2: Commit and tag**

Run: `git commit -am "release: harbor 0.2.0" && git tag harbor-v0.2.0`
Expected: the commit and the tag are created.
M

(cd "$plan" && sha256sum 00-index.md 01-release.md > SEAL.sha256)
$G -C "$d" add -A
$G -C "$d" commit -qm "seal the plan"
