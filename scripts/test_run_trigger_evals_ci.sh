#!/usr/bin/env bash
# scripts/test_run_trigger_evals_ci.sh
# Proves the scheduled trigger wrapper skips without a model or key and
# forwards --dry-run. Nothing here touches the network.
set -uo pipefail
here=$(cd "$(dirname "$0")" && pwd); wrapper="$here/run_trigger_evals_ci.sh"
pass=0 fail=0
ok() { pass=$((pass + 1)); printf '  ok   %s\n' "$1"; }
bad() { fail=$((fail + 1)); printf '  FAIL %s — %s\n' "$1" "${2:-}"; }
check() { [ "$2" = "$3" ] && ok "$1" || bad "$1" "expected [$3] got [$2]"; }
check_contains() { case "$2" in *"$3"*) ok "$1" ;; *) bad "$1" "missing [$3]: $2" ;; esac; }
out=$(env -u TRIGGER_MODEL -u OPENAI_API_KEY bash "$wrapper" 2>&1); rc=$?
check "no model and no key exits 0" "$rc" 0
check_contains "no model and no key prints the skip notice" "$out" "skip:"
out=$(env -u TRIGGER_MODEL OPENAI_API_KEY=test bash "$wrapper" 2>&1); rc=$?
check "no model exits 0 with a key set" "$rc" 0
check_contains "no model prints the skip notice" "$out" "skip:"
out=$(env -u OPENAI_API_KEY TRIGGER_MODEL=gpt-x bash "$wrapper" 2>&1); rc=$?
check "no key exits 0 with a model set" "$rc" 0
out=$(env -u TRIGGER_MODEL -u OPENAI_API_KEY bash "$wrapper" --dry-run 2>&1); rc=$?
check "--dry-run exits 0 without a model or key" "$rc" 0
check_contains "--dry-run prints the roster" "$out" "roster:"
check_contains "--dry-run prints the human-invoked list" "$out" "human-invoked"
printf '\n%d passed, %d failed\n' "$pass" "$fail"
[ "$fail" -eq 0 ]