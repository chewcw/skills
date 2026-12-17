#!/usr/bin/env bash
# build_fixture.sh <target-dir>
# Creates a git repo with a rev 2 spec and a sealed rev 1 plan.
set -euo pipefail
G="git -c user.name=dev -c user.email=dev@example.com"
d="$(cd "$(dirname "$1")" && pwd)/$(basename "$1")"
rm -rf "$d"
mkdir -p "$d/.ai/specs" "$d/.ai/plans/2026-12-05-outcome-tax-design"

# Initial commit to establish base SHA
$G -C "$d" init -q -b main
printf 'node_modules/\n' > "$d/.gitignore"
$G -C "$d" add .gitignore
$G -C "$d" commit -qm "init"
base_sha=$($G -C "$d" rev-parse --short HEAD)

# Spec at revision 2
cat > "$d/.ai/specs/2026-12-20-outcome-tax-design.md" <<M
---
topic: outcome-tax
status: ready
gate: passed
repo: chewcw/skills
issue: 14
revision: 2
base: $base_sha
touches: []
---

# Outcome Tax Design

## Problem Statement

Track tax outcomes per jurisdiction.

## Solution

Add a \`tax_outcomes\` table and a \`TaxOutcomeReader\` for queries.
M

# Sealed rev 1 plan directory
plan_dir="$d/.ai/plans/2026-12-05-outcome-tax-design"

cat > "$plan_dir/00-index.md" <<M
---
issue: 14
spec: .ai/specs/2026-12-20-outcome-tax-design.md@1
base: $base_sha
stage: plan
---

# Plan for Outcome Tax Design

| Task | File | Summary |
|------|------|---------|
| 1 | 01-add-tax-table.md | Add tax_outcomes table and TaxOutcomeReader |
M

cat > "$plan_dir/01-add-tax-table.md" <<M
# Task 1: Add tax_outcomes table and TaxOutcomeReader

- Create the table and reader.
M

# Create seal inside plan directory
( cd "$plan_dir" && sha256sum 00-index.md 01-add-tax-table.md > SEAL.sha256 )

# Commit everything
$G -C "$d" add -A
$G -C "$d" commit -qm "rev 2 spec and sealed rev 1 plan"
echo "built case 5 fixture at $d"
