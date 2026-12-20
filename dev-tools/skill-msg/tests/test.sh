#!/usr/bin/env bash
# dev-tools/skill-msg/tests/test.sh
set -uo pipefail
here=$(cd "$(dirname "$0")" && pwd)
sm="$here/../bin/skill-msg"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
pass=0 fail=0
ok() { pass=$((pass + 1)); printf '  ok   %s\n' "$1"; }
bad() { fail=$((fail + 1)); printf '  FAIL %s — %s\n' "$1" "${2:-}"; }
check() { [ "$2" = "$3" ] && ok "$1" || bad "$1" "expected [$3] got [$2]"; }
contains() { case "$2" in *"$3"*) ok "$1" ;; *) bad "$1" "no '$3' in: $2" ;; esac; }
out="" err="" code=0
run() { out=$("$sm" "$@" 2>"$tmp/err"); code=$?; err=$(cat "$tmp/err"); }

run --version
check "version prints" "$out" "0.1.1"

run question --id Q4 --title "Integration choice" \
  --option "Merge locally" --option "Push and create a PR" --option "Keep as-is" --default C
want=$(cat <<'BLOCK'
❓ **Q4** — Integration choice

- **A.** Merge locally
- **B.** Push and create a PR
- **C.** Keep as-is [default]

Reply with the question id and a letter, for example `Q4 C`. Silence takes the default.
BLOCK
)
check "question block is exact" "$out" "$want"
run question --id Q4a --title "Capture a demo?" --lead "Tests are green." \
  --option "Yes" --option "No" --default B
check "lead is the first line" "$(printf '%s\n' "$out" | head -1)" "Tests are green."
contains "default marker on B" "$out" "- **B.** No [default]"
contains "reply hint uses id and default" "$out" '`Q4a B`'
run report --title "Done" --line "Spec path: x" --line "Route: agent:plan"
want=$(printf '## Done\n- Spec path: x\n- Route: agent:plan')
check "report block is exact" "$out" "$want"
run report --title "Done"
check "report with no lines exits 1" "$code" "1"
contains "report refusal names the line" "$err" "at least one line"
run question --id Q1 --title "One option?" --option "Only" --default A
check "one option exits 1" "$code" "1"
contains "option refusal names two options" "$err" "two options"
run question --id Q1 --title "Ten options" \
  --option 1 --option 2 --option 3 --option 4 --option 5 \
  --option 6 --option 7 --option 8 --option 9 --option 10 --default A
check "ten options exits 1" "$code" "1"
contains "option refusal names nine options" "$err" "nine options"

run question --id Q1 --title "Bad default" --option "One" --option "Two" --default D
check "unknown default exits 1" "$code" "1"
contains "default refusal names the letter" "$err" "D"

run question --id Q1 --title "Two defaults" --option "One" --option "Two" --default A --default B
check "two defaults exit 1" "$code" "1"
contains "two defaults name the count" "$err" "exactly one default"

run question --title "No id" --option "One" --option "Two" --default A
check "missing id exits 2" "$code" "2"

run question --id Q1 --title "No default" --option "One" --option "Two"
check "missing default exits 2" "$code" "2"

run nonsense
check "unknown command exits 2" "$code" "2"

printf '\n%d passed, %d failed\n' "$pass" "$fail"
[ "$fail" -eq 0 ]
