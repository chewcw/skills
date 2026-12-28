#!/usr/bin/env bash
# scripts/test_dispatch_hc.sh
# Proves the wrapper asserts settings, reads the task file, and writes receipts.
# A stub hc records argv and PATH. No real agent starts.
set -uo pipefail
here=$(cd "$(dirname "$0")" && pwd); wrapper="$here/dispatch_hc.sh"
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
pass=0 fail=0
ok() { pass=$((pass + 1)); printf '  ok   %s\n' "$1"; }
bad() { fail=$((fail + 1)); printf '  FAIL %s — %s\n' "$1" "${2:-}"; }
check() { [ "$2" = "$3" ] && ok "$1" || bad "$1" "expected [$3] got [$2]"; }
check_contains() { case "$2" in *"$3"*) ok "$1" ;; *) bad "$1" "missing [$3]: $2" ;; esac; }
bin="$tmp/bin"; mkdir -p "$bin" "$tmp/home"
cat > "$bin/hc" <<'STUB'
#!/usr/bin/env bash
printf '%s\n' "$@" > "$HC_STUB_LOG"
printf '%s' "$PATH" > "$HC_STUB_PATH"
printf 'stub hc dispatched\n'
exit "${HC_STUB_EXIT:-0}"
STUB
chmod +x "$bin/hc"
stub_log="$tmp/stub.argv"; stub_path="$tmp/stub.path"
task="$tmp/task.txt"; printf 'do the dogfood task\n' > "$task"
empty="$tmp/empty.txt"; : > "$empty"
dispatch() {
  local pp="$1" pm="$2" pt="$3" hx="$4"; shift 4
  env -i HOME="$tmp/home" PATH="$bin:/usr/bin:/bin" \
    HC_STUB_LOG="$stub_log" HC_STUB_PATH="$stub_path" HC_STUB_EXIT="$hx" \
    PI_PROVIDER="$pp" PI_MODEL="$pm" PI_REASONING_LEVEL="$pt" \
    "$wrapper" "$@"
}
field() { python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))[sys.argv[2]])' "$1" "$2" 2>/dev/null; }
argv_has() { grep -Fxq -- "$1" "$stub_log" 2>/dev/null; }
no_stub() { [ ! -e "$stub_log" ] && ok "$1" || bad "$1" "stub hc ran"; }
reject() { local name="$1"; shift; rm -f "$stub_log"; dispatch "$@" >/dev/null 2>&1; check "$name exits 2" "$?" 2; no_stub "$name never dispatches"; }

rm -f "$stub_log"; r="$tmp/r1.json"
dispatch provA modelA max 0 --task-file "$task" --receipt "$r" --keep --name dogfood374 >/dev/null 2>&1
check "happy path exits 0" "$?" 0
check "receipt status dispatched" "$(field "$r" status)" "dispatched"
check "receipt provider from env" "$(field "$r" provider)" "provA"
check "receipt model from env" "$(field "$r" model)" "modelA"
check "receipt thinking from env" "$(field "$r" thinking)" "max"
check "receipt keep true" "$(field "$r" keep)" "True"
check "receipt hc exit code 0" "$(field "$r" hc_exit_code)" "0"
check "receipt version 1" "$(field "$r" version)" "1"
check "receipt task_bytes 20" "$(field "$r" task_bytes)" "20"
check_contains "receipt started_at contains T" "$(field "$r" started_at)" "T"
for a in --keep --bg pi provA "do the dogfood task"; do argv_has "$a" && ok "stub argv has $a" || bad "stub argv has $a"; done
check_contains "stub PATH gains user bin" "$(cat "$stub_path")" "$tmp/home/.local/bin"
check_contains "stub PATH gains usr local bin" "$(cat "$stub_path")" "/usr/local/bin"

r="$tmp/r2.json"
reject "wrong provider" provA modelA max 0 --task-file "$task" --receipt "$r" --provider other
check "wrong provider receipt rejected" "$(field "$r" status)" "rejected"
check_contains "wrong provider error names PI_PROVIDER" "$(field "$r" error)" "PI_PROVIDER"
reject "wrong model" provA modelA max 0 --task-file "$task" --receipt "$tmp/r3.json" --model other
reject "wrong thinking" provA modelA max 0 --task-file "$task" --receipt "$tmp/r4.json" --thinking low
reject "missing task file" provA modelA max 0 --task-file "$tmp/nope.txt" --receipt "$tmp/r5.json"
reject "empty task file" provA modelA max 0 --task-file "$empty" --receipt "$tmp/r6.json"
reject "no settings source" "" "" "" 0 --task-file "$task" --receipt "$tmp/r7.json"
reject "unknown flag" provA modelA max 0 --task-file "$task" --receipt "$tmp/r12.json" --bogus

rm -f "$stub_log"; r="$tmp/r8.json"
dispatch "" "" "" 0 --task-file "$task" --receipt "$r" --provider provF --model modelF --thinking high >/dev/null 2>&1
check "flag only settings exit 0" "$?" 0
check "flag only provider recorded" "$(field "$r" provider)" "provF"

rm -f "$stub_log"; r="$tmp/r9.json"
dispatch provA modelA max 0 --task-file "$task" --receipt "$r" >/dev/null 2>&1
check "no keep exits 0" "$?" 0
check "receipt keep false" "$(field "$r" keep)" "False"
argv_has --keep && bad "stub argv lacks --keep" || ok "stub argv lacks --keep"

r="$tmp/r10.json"
dispatch provA modelA max 3 --task-file "$task" --receipt "$r" >/dev/null 2>&1
check "stub failure exits 1" "$?" 1
check "stub failure receipt failed" "$(field "$r" status)" "failed"
check "stub failure hc exit code 3" "$(field "$r" hc_exit_code)" "3"

task2="$tmp/task2.txt"; cp "$task" "$task2"
dispatch provA modelA max 0 --task-file "$task2" >/dev/null 2>&1
check "default receipt path exits 0" "$?" 0
[ -f "$task2.receipt.json" ] && ok "default receipt beside task file" || bad "default receipt beside task file"

r="$tmp/r13.json"
if [ -e /usr/local/bin/hc ]; then
  ok "missing hc case skipped, hc present in /usr/local/bin"
else
  env -i HOME="$tmp/home" PATH="/usr/bin:/bin" PI_PROVIDER=provA PI_MODEL=modelA PI_REASONING_LEVEL=max \
    "$wrapper" --task-file "$task" --receipt "$r" >/dev/null 2>&1
  check "missing hc exits 1" "$?" 1
  check "missing hc receipt failed" "$(field "$r" status)" "failed"
  check_contains "missing hc error names hc" "$(field "$r" error)" "hc"
fi

out=$(dispatch provA modelA max 0 --task-file "$task" --receipt "$task/r.json" 2>&1); rc=$?
check "receipt failure exits 1" "$rc" 1
check_contains "receipt failure reports dispatch_hc" "$out" "dispatch_hc:"

task3="$tmp/task3.txt"; printf 'line one\n\n' > "$task3"
rm -f "$stub_log"; r="$tmp/r14.json"
dispatch provA modelA max 0 --task-file "$task3" --receipt "$r" --keep >/dev/null 2>&1
check "trailing newlines exits 0" "$?" 0
python3 -c 'import sys; data=open(sys.argv[1],"rb").read(); sys.exit(0 if b"line one\n\n" in data else 1)' "$stub_log" && ok "stub argv preserves trailing blank line" || bad "stub argv preserves trailing blank line"

out=$(dispatch provA modelA max 0 --task-file "$task" --receipt "$task/r.json" --provider other 2>&1); rc=$?
check "rejected receipt failure exits 2" "$rc" 2
check_contains "rejected receipt failure reports failed write" "$out" "failed to write receipt"

printf '\n%d passed, %d failed\n' "$pass" "$fail"
[ "$fail" -eq 0 ]
