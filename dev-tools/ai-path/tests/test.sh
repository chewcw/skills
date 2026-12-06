#!/usr/bin/env bash
# Self-contained test for the ai-path tool. Builds scratch git repos and asserts on
# printed paths and exit codes. Nothing touches the network.
set -uo pipefail

here=$(cd "$(dirname "$0")" && pwd)
ap="$here/../bin/ai-path"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

pass=0 fail=0
ok() { pass=$((pass + 1)); printf '  ok   %s\n' "$1"; }
bad() { fail=$((fail + 1)); printf '  FAIL %s — %s\n' "$1" "${2:-}"; }
check() { [ "$2" = "$3" ] && ok "$1" || bad "$1" "expected [$3] got [$2]"; }
contains() { case "$2" in *"$1"*) ok "$3" ;; *) bad "$3" "no '$1' in: $2" ;; esac; }

out="" err="" code=0
run() { out=$("$ap" "$@" 2>"$tmp/err"); code=$?; err=$(cat "$tmp/err"); }
repo() { rm -rf "$tmp/r"; mkdir -p "$tmp/r"; git -C "$tmp/r" init -q; cd "$tmp/r" || exit 1; }

repo
run specs
check "specs prints the default" "$out" "$(pwd -P)/.ai/specs"
[ -d "$(pwd -P)/.ai/specs" ] && ok "specs directory created" || bad "specs directory created"

while IFS='|' read -r kind want; do
  repo; run "$kind"; check "$kind default" "$out" "$(pwd -P)/$want"
done <<'PAIRS'
plans|.ai/plans
sdd|.ai/sdd
inbox|.ai/inbox
intent|.ai/intent
retros|.ai/retros
out-of-scope|.ai/out-of-scope
mockups|.ai/mockups
study|.study
roadmap|docs/roadmap
PAIRS

repo
out=$(env -u TMPDIR "$ap" scratch 2>"$tmp/err"); code=$?
check "scratch defaults to /tmp" "$out" "$(cd /tmp && pwd -P)"
run nonsense
check "unknown kind exits 1" "$code" "1"
contains "unknown kind" "$err" "unknown kind names the failure"

mkdir -p "$tmp/plain"; cd "$tmp/plain" || exit 1
run specs
check "outside a repo exits 2" "$code" "2"
contains "not a git repository" "$err" "outside a repo names the reason"

repo
run --version
check "version prints" "$out" "0.1.0"

printf '\n%d passed, %d failed\n' "$pass" "$fail"
[ "$fail" -eq 0 ]
