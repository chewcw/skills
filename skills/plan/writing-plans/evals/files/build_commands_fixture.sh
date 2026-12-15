#!/usr/bin/env bash
# build_commands_fixture.sh <target-dir>
# A small repo with a drafted plan whose check step expects the wrong count.
set -euo pipefail
G="git -c user.name=dev -c user.email=dev@example.com"
d="$(cd "$(dirname "$1")" && pwd)/$(basename "$1")"
rm -rf "$d"; mkdir -p "$d/.ai/plans/2026-12-05-example"
printf 'note one\nnote two\nnote three\n' > "$d/notes.txt"
cat > "$d/.ai/plans/2026-12-05-example/00-index.md" <<'M'
---
issue: 0
stage: plan
---

# Update Notes Implementation Plan

**Goal:** Keep the notes file current.

## Tasks

| # | File | Deliverable | Depends on |
|---|------|-------------|------------|
| 1 | 01-change-notes.md | Check and commit the notes | none |
M
cat > "$d/.ai/plans/2026-12-05-example/01-change-notes.md" <<'M'
# Task 1: Check and commit the notes

**Depends on:** none

**Files:**
- Modify: `notes.txt`

- [ ] **Step 1: Check the note count**

Run: `grep -c "^note" notes.txt`
Expected: 5

- [ ] **Step 2: Append a note**

Append one line that starts with `note` to `notes.txt`.

- [ ] **Step 3: Commit**

Run: `git commit -m "docs: update notes"`
Expected: one new commit

**Non-goals:** No other file changes.
M
$G -C "$d" init -q -b main
$G -C "$d" add -A
$G -C "$d" commit -qm "add notes and the drafted plan"
echo "built commands fixture at $d"
