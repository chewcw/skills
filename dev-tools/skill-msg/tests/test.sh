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
check "version prints" "$out" "0.3.0"
want="$out"
out=$(PYTHONPATH="$here/.." python3 -m skill_msg --version 2>"$tmp/err"); code=$?
check "module version exits 0" "$code" "0"
check "module version matches console" "$out" "$want"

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

run render pr-body --value what='Adds render.' --value why='Fixes #207.' --value closes='#207' --value closes='#218' --value how='- One renderer.' --value tests='suite green' --value review='clean'
want=$(cat <<'BLOCK'
## What
Adds render.

## Why
Fixes #207.

## Closes
Closes #207
Closes #218

## How
- One renderer.

## Tests
suite green

## Review
clean

## Evidence
(empty)
BLOCK
)
check "pr-body renders exact sections" "$out" "$want"

run render finish-branch-summary --value branch=feat/x --value head=abc123 --value base=main --value choice=keep --value strategy='(empty)' --value result=kept --value pr='(empty)' --value issue='#12 https://github.com/owner/repo/issues/12' --value tests=green --value evidence='(empty)' --value worktree=.worktrees/feat/x --value branch_cleanup=kept --value queue='parked on PR' --value retrospective_path=.ai/retros/2026-12-20-x.md --value retrospective_proposal='Add a check' --value retrospective_proposal='Write a test' --value next=none
want=$(cat <<'BLOCK'
## Finish branch

- branch: feat/x
- head: abc123
- base: main
- choice: keep
- strategy: (empty)
- result: kept
- pr: (empty)
- issue: #12 https://github.com/owner/repo/issues/12
- tests: green
- evidence: (empty)
- worktree: .worktrees/feat/x
- branch cleanup: kept
- queue: parked on PR
- retrospective:
  - path: .ai/retros/2026-12-20-x.md
  - proposals:
    - Add a check
    - Write a test
- next: none
BLOCK
)
check "finish-branch-summary renders exact block" "$out" "$want"

shipped=$(ls "$tpl"/*.md | grep -v '/zz-' | wc -l)
check "inventory has 42 templates" "$shipped" "42"
names="executing-plans-isolation executing-plans-isolation-protected writing-plans-execution-handoff finish-branch-q4a finish-branch-q4 finish-branch-q4-detached demo-evidence-surface test-driven-development-entry-gate grill-to-spec-spec-gate grill-to-spec-design-question intent-to-scopes-design-question capture-issue-body triage-brief triage-issue-body triage-question-body triage-needs-info triage-marker-comment triage-close-comment pr-body arena-close architect-close spec-to-issue-report spec-from-issue-report triage-report finish-branch-keep finish-branch-tests-failing finish-branch-discard finish-branch-summary git-worktrees-workspace-on-branch git-worktrees-workspace-detached verify-completion-report demo-evidence-report executing-plans-isolated-line test-driven-development-gate-receipt code-review-finding security-review-threat-model security-review-finding dual-blind-review-judge-report dual-blind-review-verdict grill-to-spec-design-closed intent-to-scopes-slice-set intent-to-scopes-publish-report"
run render --help
for name in $names; do contains "render help lists $name" "$out" "$name"; done
for path in "$tpl"/*.md; do case "$(basename "$path")" in zz-*) continue ;; esac
  name=$(basename "$path" .md)
  run render "$name" --help
  check "$name help exits 0" "$code" "0"
done

printf '\n%d passed, %d failed\n' "$pass" "$fail"
[ "$fail" -eq 0 ]

# dev-tools/skill-msg/tests/test.sh
run render finish-branch-q4 --value base_branch=main
want=$(cat <<'BLOCK'
## Q4: Integration choice

Implementation complete. What would you like to do?

- **A:** Merge back to main locally
- **B:** Push and create a Pull Request
- **C:** Keep the branch as-is (I'll handle it later) [default]

Reply with the question id and a letter, for example `Q4 C`. Silence takes the default.
BLOCK
)
check "finish-branch-q4 renders standard shape" "$out" "$want"

run render finish-branch-q4-detached
want=$(cat <<'BLOCK'
## Q4: Integration choice

Implementation complete. You're on a detached HEAD (externally managed workspace).

- **A:** Push as new branch and create a Pull Request
- **B:** Keep as-is (I'll handle it later) [default]

Reply with the question id and a letter, for example `Q4 B`. Silence takes the default.
BLOCK
)
check "finish-branch-q4-detached renders standard shape" "$out" "$want"

run render finish-branch-q4a
want=$(cat <<'BLOCK'
## Q4a: Capture a demo of this branch for the PR?

Tests are green. Before the integration menu:

- **A:** Yes — run demo-evidence now (it will ask which surface)
- **B:** No — skip, no evidence in the PR [default]
- **C:** Decide later — I will not capture; you can ask any time before the PR opens

Reply with the question id and a letter, for example `Q4a C`. Silence takes the default.
BLOCK
)
check "finish-branch-q4a renders standard shape" "$out" "$want"
