#!/usr/bin/env bash
# dev-tools/skill-msg/tests/test.sh
set -uo pipefail
here=$(cd "$(dirname "$0")" && pwd)
sm="$here/../bin/skill-msg"
tpl="$here/../skill_msg/templates"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"; rm -f "$tpl/zz-test.md" "$tpl/zz-other.md"' EXIT
mkdir -p "$tpl"
pass=0 fail=0
ok() { pass=$((pass + 1)); printf '  ok   %s\n' "$1"; }
bad() { fail=$((fail + 1)); printf '  FAIL %s — %s\n' "$1" "${2:-}"; }
check() { [ "$2" = "$3" ] && ok "$1" || bad "$1" "expected [$3] got [$2]"; }
contains() { case "$2" in *"$3"*) ok "$1" ;; *) bad "$1" "no '$3' in: $2" ;; esac; }
out="" err="" code=0
run() { out=$("$sm" "$@" 2>"$tmp/err"); code=$?; err=$(cat "$tmp/err"); }

cat > "$tpl/zz-test.md" <<'TPL'
---
description: Test shape
values:
  title:
    description: Short title
  note:
    description: Optional note
    optional: true
  item:
    description: Repeated item
    list: true
  tag:
    description: Optional tag line
    optional: true
    list: true
---

## {{title}}
- note: {{note}}
{{item}}
{{tag}}
TPL

run --version
check "version prints" "$out" "0.1.1"

run render zz-test --value title=Hello --value note=a=b --value item=--x --value item=second
want=$(cat <<'BLOCK'
## Hello
- note: a=b
--x
second
(empty)
BLOCK
)
check "scalar and list render exactly" "$out" "$want"

run render zz-test --value title=T --value item=x
want=$(cat <<'BLOCK'
## T
- note: (empty)
x
(empty)
BLOCK
)
check "optional scalar renders (empty)" "$out" "$want"

run render zz-test --value title=Line --value note=$'first\nsecond {{title}} ={{' --value item=x
contains "multiline value keeps newline" "$out" $'first\nsecond {{title}} ={{'
contains "inserted braces are not rendered" "$out" "{{title}}"

run render zz-test --value note=x --value item=y
check "missing required exits 1" "$code" "1"
contains "missing required names description" "$err" "Short title"

run render zz-test --value title=x --value item=y --value nope=z
check "unknown value exits 1" "$code" "1"
contains "unknown value describes valid values" "$err" "Optional note"

run render nope
check "unknown type exits 1" "$code" "1"
contains "unknown type names type" "$err" "nope"

run render zz-test --value title=A --value title=B --value item=x
check "duplicate scalar exits 1" "$code" "1"
contains "duplicate scalar names description" "$err" "Short title"

run render zz-test --value title= --value item=x
check "empty value exits 1" "$code" "1"
contains "empty value names description" "$err" "Short title"

run render zz-test --value title
check "malformed value exits 1" "$code" "1"
contains "malformed value names syntax" "$err" "name=value"

run render
check "missing type exits 2" "$code" "2"
contains "missing type prints one error line" "$err" "error:"

run nonsense
check "unknown command exits 2" "$code" "2"

# A newline-ended value on the last body line must not create a second
# trailing newline. Command substitution strips trailing newlines, so capture
# to a file and recover the exact bytes with an "x" sentinel.
"$sm" render zz-test --value title=T --value item=i --value tag=$'x\n' >"$tmp/nl" 2>"$tmp/nl-err"
nl_code=$?
if [ "$nl_code" -eq 0 ]; then ok "trailing-newline render exits 0"; else bad "trailing-newline render exits 0" "code $nl_code: $(cat "$tmp/nl-err")"; fi
nl_captured=$(cat "$tmp/nl"; echo x)
nl_captured=${nl_captured%x}
nl_want=$'## T\n- note: (empty)\ni\nx\n'
check "newline-ended last value keeps one trailing newline" "$nl_captured" "$nl_want"

run render --help
check "render help exits 0" "$code" "0"
contains "render help prints usage" "$out" "usage: skill-msg render [-h] [--value NAME=VALUE] type"
contains "render help lists the header" "$out" "types:"
contains "render help lists a type" "$out" "  zz-test: Test shape"

cat > "$tpl/zz-other.md" <<'TPL'
---
description: Other shape
values: {}
---

Fixed.
TPL
run render --help
contains "render help discovers a new template" "$out" "  zz-other: Other shape"

run render zz-test --help
want=$(cat <<'BLOCK'
zz-test: Test shape

values:
  title  Short title  [required, scalar]
  note  Optional note  [optional, scalar]
  item  Repeated item  [required, list]
  tag  Optional tag line  [optional, list]
BLOCK
)
check "type help lists placeholders" "$out" "$want"

printf '\n%d passed, %d failed\n' "$pass" "$fail"
[ "$fail" -eq 0 ]
