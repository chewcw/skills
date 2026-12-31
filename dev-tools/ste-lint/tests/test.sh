#!/usr/bin/env bash
# dev-tools/ste-lint/tests/test.sh
set -uo pipefail
here=$(cd "$(dirname "$0")" && pwd)
sl="$here/../bin/ste-lint"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
pass=0 fail=0
ok() { pass=$((pass + 1)); printf '  ok   %s\n' "$1"; }
bad() { fail=$((fail + 1)); printf '  FAIL %s — %s\n' "$1" "${2:-}"; }
check() { [ "$2" = "$3" ] && ok "$1" || bad "$1" "expected [$3] got [$2]"; }
contains() { case "$2" in *"$3"*) ok "$1" ;; *) bad "$1" "no '$3' in: $2" ;; esac; }
out="" err="" code=0
run() { out=$("$sl" "$@" 2>"$tmp/err"); code=$?; err=$(cat "$tmp/err"); }

run --version
check "version prints" "$out" "$(PYTHONPATH="$here/.." python3 -c 'from ste_lint import __version__; print(__version__)')"
want="$out"
out=$(PYTHONPATH="$here/.." python3 -m ste_lint --version 2>"$tmp/err"); code=$?
check "module version exits 0" "$code" "0"
check "module version matches console" "$out" "$want"
run --selftest
check "selftest exits 0" "$code" "0"
contains "selftest prints OK" "$out" "selftest OK"
cat > "$tmp/bad.md" <<'FIXTURE'
Check the config; verify the output.
This sentence has many words and it keeps going without a clear end point so the reader loses track of where the main clause started and where it should finish today.
The seamless panel fits.
FIXTURE
run "$tmp/bad.md"
check "hard fixture exits 1" "$code" "1"
for rule in semicolon long-sentence marketing-adjective synonym-rotation; do
  contains "fixture reports $rule" "$out" "$rule"
done
run --json "$tmp/bad.md"
check "json run exits 1" "$code" "1"
contains "json hard count is 4" "$out" '"hard_count": 4'
contains "json names semicolon" "$out" '"rule": "semicolon"'
run --baseline 4 "$tmp/bad.md"
check "baseline at count exits 0" "$code" "0"
run --baseline 3 "$tmp/bad.md"
check "baseline below count exits 1" "$code" "1"
run --disable semicolon --json "$tmp/bad.md"
contains "disable drops one hard finding" "$out" '"hard_count": 3'
check "disabled rule absent" "$(printf '%s' "$out" | grep -c '"rule": "semicolon"')" "0"
out=$(cat "$tmp/bad.md" | "$sl" --json 2>"$tmp/err"); code=$?
check "stdin hard fixture exits 1" "$code" "1"
contains "stdin hard count matches file" "$out" '"hard_count": 4'
out=$(printf 'The panel is removed. We have received the report.\n' | "$sl" 2>"$tmp/err"); code=$?
check "advisory only exits 0" "$code" "0"
contains "advisory reports passive voice" "$out" "passive-voice"
contains "advisory reports compound tense" "$out" "present-perfect"
run "$tmp/nope.md"
check "missing file exits 2" "$code" "2"
contains "missing file names the reason" "$err" "No such file or directory"
run --nonsense "$tmp/bad.md"
check "unknown flag exits 2" "$code" "2"
edge="$here/../../../skills/writing/asd-ste100/examples/linter-edge-cases.md"
run --json "$edge"
check "edge example exits 1" "$code" "1"
contains "edge example hard count is 2" "$out" '"hard_count": 2'
check "edge example reports two dangling items" "$(printf '%s' "$out" | grep -c 'dangling-conjunction')" "2"

printf '\n%d passed, %d failed\n' "$pass" "$fail"
[ "$fail" -eq 0 ]
