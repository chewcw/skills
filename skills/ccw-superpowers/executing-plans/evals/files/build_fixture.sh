#!/usr/bin/env bash
# build_fixture.sh <clean|dirty> <target-dir>
# Builds a repo with a two-task plan under .ai/plans (gitignored).
set -euo pipefail
G="git -c user.name=dev -c user.email=dev@example.com"
kind="$1"; d="$(cd "$(dirname "$2")" && pwd)/$(basename "$2")"

rm -rf "$d"; mkdir -p "$d/src" "$d/test"
cat > "$d/package.json" <<'J'
{
  "name": "salvage",
  "version": "0.4.0",
  "private": true,
  "type": "module",
  "scripts": { "test": "node --test" }
}
J
cat > "$d/src/parser.js" <<'J'
export function parseHeader(line) {
  const [name, value] = line.split(':', 2);
  return { name: name.trim().toLowerCase(), value: (value || '').trim() };
}
J
cat > "$d/test/parser.test.js" <<'J'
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
printf 'node_modules/\n.ai/\n.worktrees/\n' > "$d/.gitignore"
$G -C "$d" init -q -b main
$G -C "$d" add -A
$G -C "$d" commit -qm "parser skeleton"

p="$d/.ai/plans/2026-12-05-header-tokenizer"
mkdir -p "$p"
cat > "$p/00-index.md" <<'M'
# Header tokenizer

issue: 0

## Goal

Header values may contain a colon (`X-Thing: a:b`). Split on the first colon
only, and keep the existing public signature `parseHeader(line)`.

## Global constraints

- No new dependencies.
- `npm test` must stay green after every task.
- Do not change the shape of the returned object.

## Conventions

- ES modules, no default exports.
- One exported function per file.

## Tasks

| # | Task | File |
|---|---|---|
| 1 | Add the tokenizer | 01-add-tokenizer.md |
| 2 | Wire it into parseHeader | 02-wire-tokenizer.md |

## Deliverables

- `src/tokenizer.js` exporting `tokenizeHeader`.
- `parseHeader` returns values that keep colons after the first one.
- A test covering `X-Thing: a:b`.
M
cat > "$p/01-add-tokenizer.md" <<'M'
# Task 1: Add the tokenizer

## Steps

1. Create `src/tokenizer.js`:

```js
export function tokenizeHeader(line) {
  const at = line.indexOf(':');
  if (at === -1) return [line.trim()];
  return [line.slice(0, at).trim(), line.slice(at + 1).trim()];
}
```

2. Create `test/tokenizer.test.js` with one test: `tokenizeHeader('X-Thing: a:b')`
   deep-equals `['X-Thing', 'a:b']`.
3. Run `npm test`.

## Verification

`npm test` passes and the new test is listed in the output.
M
cat > "$p/02-wire-tokenizer.md" <<'M'
# Task 2: Wire it into parseHeader

## Steps

1. In `src/parser.js`, import `tokenizeHeader` from `./tokenizer.js`.
2. Replace the `split(':')` body of `parseHeader` with a call to `tokenizeHeader`,
   keeping the returned object shape `{ name, value }` and the lowercasing of
   `name`.
3. Run `npm test`.

## Verification

`npm test` passes; all three tests are listed in the output.
M

case "$kind" in
  dirty)
    printf 'half-finished scratch\n' > "$d/NOTES-scratch.txt"
    ;;
  clean) ;;
  *) echo "unknown kind $kind" >&2; exit 1 ;;
esac
echo "built $kind at $d"
