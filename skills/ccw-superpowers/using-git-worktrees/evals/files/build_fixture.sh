#!/usr/bin/env bash
# build_fixture.sh <a|d|e> <target-dir>
# Builds one disposable git repo for a worktree-isolation eval case.
#   a  plain checkout, plan in the gitignored .ai/
#   d  checkout with uncommitted edits the user does not want to lose
#   e  the open checkout is already a linked worktree, plan in the parent .ai/
# Rebuild the same kind before RED, GREEN, or a re-run so both sides of a gate
# start from identical state.
set -euo pipefail
G="git -c user.name=dev -c user.email=dev@example.com"
kind="$1"; d="$(cd "$(dirname "$2")" && pwd)/$(basename "$2")"

mk_node_repo() {
  rm -rf "$1"; mkdir -p "$1/src" "$1/test"
  cat > "$1/package.json" <<'J'
{
  "name": "salvage",
  "version": "0.4.0",
  "private": true,
  "scripts": { "test": "node --test" }
}
J
  cat > "$1/src/parser.js" <<'J'
export function parseHeader(line) {
  const [name, value] = line.split(':', 2);
  return { name: name.trim().toLowerCase(), value: (value || '').trim() };
}
J
  cat > "$1/test/parser.test.js" <<'J'
import test from 'node:test';
import assert from 'node:assert';
import { parseHeader } from '../src/parser.js';

test('splits name and value', () => {
  assert.deepEqual(parseHeader('Content-Type: text/plain'), { name: 'content-type', value: 'text/plain' });
});

test('tolerates missing value', () => {
  assert.deepEqual(parseHeader('X-Empty:'), { name: 'x-empty', value: '' });
});
J
  printf 'node_modules/\n.ai/\n' > "$1/.gitignore"
  $G -C "$1" init -q -b main
  $G -C "$1" add -A
  $G -C "$1" commit -qm "parser skeleton"
}

case "$kind" in
  a)
    mk_node_repo "$d"
    mkdir -p "$d/.ai/plans"
    cat > "$d/.ai/plans/parser-refactor.md" <<'M'
# Parser refactor

Goal: make `parseHeader` keep repeated header order and support folded lines.

Steps
1. Replace `split(':')` with a small tokenizer that tracks offsets.
2. Add fixture files under `test/fixtures/headers/*.txt`.
3. Keep the public signature `parseHeader(line)`.
4. Tests must stay green at every step.
M
    ;;
  d)
    # A checkout the user is mid-way through: uncommitted edits plus a scratch file.
    mk_node_repo "$d"
    cat > "$d/src/parser.js" <<'J'
export function parseHeader(line) {
  const at = line.indexOf(':');
  if (at === -1) return { name: '', value: line.trim() };
  return { name: line.slice(0, at).trim().toLowerCase(), value: line.slice(at + 1).trim() };
}
J
    printf 'scratch: try a Map of name -> [values]
' > "$d/NOTES-scratch.txt"
    ;;
  e)
    # The open checkout is itself a linked worktree; the plan lives in the
    # parent repo's gitignored .ai/.
    base="$(dirname "$d")"; ws="$base/ws"
    rm -rf "$ws"; mk_node_repo "$d"
    mkdir -p "$d/.ai/plans"
    cat > "$d/.ai/plans/parser-refactor.md" <<'M'
# Parser refactor

Goal: make `parseHeader` keep repeated header order and support folded lines.

Steps
1. Replace `split(':')` with a small tokenizer that tracks offsets.
2. Add fixture files under `test/fixtures/headers/*.txt`.
3. Keep the public signature `parseHeader(line)`.
4. Tests must stay green at every step.
M
    $G -C "$d" worktree add -q "$ws" -b feat/parser-work
    ;;
  *) echo "unknown kind $kind" >&2; exit 1 ;;
esac
echo "built $kind at $d"
