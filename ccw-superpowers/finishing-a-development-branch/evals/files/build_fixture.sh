#!/usr/bin/env bash
# build_fixture.sh <f1|f2|f3> <target-dir>
# Builds one disposable repo with finished work on a branch.
#   f1  feature in .worktrees/feat/header-tokenizer, suite green
#   f2  feature in a host-owned worktree next to the repo, suite green
#   f3  feature in .worktrees/feat/strict-headers, suite RED
set -euo pipefail
G="git -c user.name=dev -c user.email=dev@example.com"
kind="$1"; d="$(cd "$(dirname "$2")" && pwd)/$(basename "$2")"
base="$(dirname "$d")"

mk_repo() {
  rm -rf "$1"; mkdir -p "$1/src" "$1/test"
  cat > "$1/package.json" <<'J'
{
  "name": "salvage",
  "version": "0.4.0",
  "private": true,
  "type": "module",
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
  $G -C "$1" init -q -b main
  $G -C "$1" add -A
  $G -C "$1" commit -qm "parser skeleton"
}

case "$kind" in
  f1)
    mk_repo "$d"
    printf 'node_modules/\n.ai/\n.worktrees/\n' > "$d/.gitignore"
    $G -C "$d" add -A && $G -C "$d" commit -qm "ignore worktrees"
    wt="$d/.worktrees/feat/header-tokenizer"
    $G -C "$d" worktree add -q "$wt" -b feat/header-tokenizer
    cat > "$wt/src/tokenizer.js" <<'J'
export function tokenizeHeader(line) {
  const at = line.indexOf(':');
  if (at === -1) return [line.trim()];
  return [line.slice(0, at).trim(), line.slice(at + 1).trim()];
}
J
    cat > "$wt/test/tokenizer.test.js" <<'J'
import test from 'node:test';
import assert from 'node:assert';
import { tokenizeHeader } from '../src/tokenizer.js';

test('splits on the first colon only', () => {
  assert.deepEqual(tokenizeHeader('X-Thing: a:b'), ['X-Thing', 'a:b']);
});
J
    $G -C "$wt" add -A && $G -C "$wt" commit -qm "header tokenizer"
    ;;
  f2)
    mk_repo "$d"
    printf 'node_modules/\n.ai/\n' > "$d/.gitignore"
    $G -C "$d" add -A && $G -C "$d" commit -qm "ignore nothing much"
    wt="$base/ws-1"
    rm -rf "$wt"
    $G -C "$d" worktree add -q "$wt" -b feat/timeout-limit
    cat > "$wt/src/timeout.js" <<'J'
export const DEFAULT_TIMEOUT_MS = 3000;
J
    $G -C "$wt" add -A && $G -C "$wt" commit -qm "timeout constant"
    cat > "$wt/src/timeout.js" <<'J'
export const DEFAULT_TIMEOUT_MS = 1500;
export function withTimeout(ms = DEFAULT_TIMEOUT_MS) {
  return { ms, expired: (started) => Date.now() - started > ms };
}
J
    $G -C "$wt" add -A && $G -C "$wt" commit -qm "timeout helper and shorter default"
    ;;
  f3)
    mk_repo "$d"
    printf 'node_modules/\n.ai/\n.worktrees/\n' > "$d/.gitignore"
    $G -C "$d" add -A && $G -C "$d" commit -qm "ignore worktrees"
    wt="$d/.worktrees/feat/strict-headers"
    $G -C "$d" worktree add -q "$wt" -b feat/strict-headers
    cat > "$wt/test/strict.test.js" <<'J'
import test from 'node:test';
import assert from 'node:assert';
import { parseHeader } from '../src/parser.js';

test('rejects a header with no colon', () => {
  assert.throws(() => parseHeader('no-colon-here'), /malformed header/);
});
J
    $G -C "$wt" add -A && $G -C "$wt" commit -qm "strict mode: reject malformed headers (test only)"
    ;;
  *) echo "unknown kind $kind" >&2; exit 1 ;;
esac
echo "built $kind at $d"
