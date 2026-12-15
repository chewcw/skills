#!/usr/bin/env bash
# scripts/test_prompt_budget.sh
# Proves the prompt budget gate rejects growth, stale baselines and long descriptions.
# Builds throwaway skill trees under a temp directory. Nothing touches the net.
set -uo pipefail
here=$(cd "$(dirname "$0")" && pwd); gate="$here/prompt_budget.py"
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
pass=0 fail=0
ok() { pass=$((pass + 1)); printf '  ok   %s\n' "$1"; }
bad() { fail=$((fail + 1)); printf '  FAIL %s — %s\n' "$1" "${2:-}"; }
check() { [ "$2" = "$3" ] && ok "$1" || bad "$1" "expected [$3] got [$2]"; }
check_contains() { case "$2" in *"$3"*) ok "$1" ;; *) bad "$1" "missing [$3]: $2" ;; esac; }
# make_skill <root> <name> <body words> <description chars>
make_skill() {
  python3 - "$@" <<'PY'
import sys
from pathlib import Path
root, name, words, chars = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
skill = Path(root) / "skills" / name
skill.mkdir(parents=True, exist_ok=True)
(skill / "SKILL.md").write_text(
    f"---\nname: {name}\ndescription: {'d' * chars}\n---\n\n{' '.join(['w'] * words)}\n",
    encoding="utf-8")
PY
}
write_baseline() { mkdir -p "$1/scripts"; printf '%s\n' "$2" > "$1/scripts/prompt_baseline.json"; }
run_gate() { python3 "$gate" --root "$1" "${@:2}"; }
caps='"body_cap":1500,"description_cap":1024'
r="$tmp/clean"; make_skill "$r" good 1500 1024
write_baseline "$r" "{$caps,\"skills\":{}}"
run_gate "$r" >/dev/null 2>&1; check "body and description at cap pass" "$?" 0
r="$tmp/body"; make_skill "$r" big 1501 100
write_baseline "$r" "{$caps,\"skills\":{}}"
out=$(run_gate "$r" 2>&1); rc=$?
check "body over cap exits 1" "$rc" 1
check_contains "body finding names the file" "$out" "skills/big/SKILL.md"
check_contains "body finding names the count" "$out" "body 1501 words"
check_contains "body finding names the allowed value" "$out" "allowed 1500"
r="$tmp/desc"; make_skill "$r" big 100 1025
write_baseline "$r" "{$caps,\"skills\":{}}"
out=$(run_gate "$r" 2>&1); rc=$?
check "description over cap exits 1" "$rc" 1
check_contains "description finding names the count" "$out" "description 1025 chars"
check_contains "description finding names the allowed value" "$out" "allowed 1024"
r="$tmp/exact"; make_skill "$r" big 2000 100
write_baseline "$r" "{$caps,\"skills\":{\"skills/big/SKILL.md\":2000}}"
run_gate "$r" >/dev/null 2>&1; check "exact baseline passes" "$?" 0
r="$tmp/grow"; make_skill "$r" big 2001 100
write_baseline "$r" "{$caps,\"skills\":{\"skills/big/SKILL.md\":2000}}"
out=$(run_gate "$r" 2>&1); rc=$?
check "count above baseline exits 1" "$rc" 1
check_contains "growth finding names the baseline" "$out" "allowed 2000"
r="$tmp/stale"; make_skill "$r" big 1999 100
write_baseline "$r" "{$caps,\"skills\":{\"skills/big/SKILL.md\":2000}}"
out=$(run_gate "$r" 2>&1); rc=$?
check "count below baseline exits 1" "$rc" 1
check_contains "stale finding points at --update" "$out" "--update"
run_gate "$r" --update >/dev/null 2>&1; check "--update lowers a stale baseline" "$?" 0
got=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["skills"]["skills/big/SKILL.md"])' "$r/scripts/prompt_baseline.json")
check "baseline is now the lowered count" "$got" 1999
run_gate "$r" >/dev/null 2>&1; check "lowered baseline passes" "$?" 0
r="$tmp/remove"; make_skill "$r" big 1500 100
write_baseline "$r" "{$caps,\"skills\":{\"skills/big/SKILL.md\":2000}}"
run_gate "$r" --update >/dev/null 2>&1; check "--update accepts a shrink to the cap" "$?" 0
got=$(python3 -c 'import json,sys; print("skills/big/SKILL.md" in json.load(open(sys.argv[1]))["skills"])' "$r/scripts/prompt_baseline.json")
check "--update removes the entry at the cap" "$got" False
r="$tmp/refuse"; make_skill "$r" big 2001 100
write_baseline "$r" "{$caps,\"skills\":{\"skills/big/SKILL.md\":2000}}"
before=$(cat "$r/scripts/prompt_baseline.json")
run_gate "$r" --update >/dev/null 2>&1; rc=$?
check "--update refuses growth" "$rc" 1
check "refused update leaves the baseline unchanged" "$(cat "$r/scripts/prompt_baseline.json")" "$before"
r="$tmp/list"; make_skill "$r" big 2000 100
write_baseline "$r" "{$caps,\"skills\":{\"skills/big/SKILL.md\":2000}}"
out=$(run_gate "$r" --list 2>&1); rc=$?
check "--list exits 0" "$rc" 0
check_contains "--list prints the path, count and gap" "$out" "skills/big/SKILL.md: 2000 words, 500 over 1500"
python3 "$gate" --bogus >/dev/null 2>&1; check "an unknown flag exits 2" "$?" 2
r="$tmp/nobase"; make_skill "$r" good 100 100
run_gate "$r" >/dev/null 2>&1; check "a missing baseline exits 2" "$?" 2
printf '\n%d passed, %d failed\n' "$pass" "$fail"
[ "$fail" -eq 0 ]
