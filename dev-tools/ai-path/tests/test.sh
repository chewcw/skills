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

run_env() { local name=$1 value=$2; shift 2; out=$(env "$name=$value" "$ap" "$@" 2>"$tmp/err"); code=$?; err=$(cat "$tmp/err"); }

repo
printf 'specs = docs/ai/specs\n' > .ai-paths
run specs
check "file overrides the default" "$out" "$(pwd -P)/docs/ai/specs"
[ -d "$(pwd -P)/docs/ai/specs" ] && ok "overridden directory created" || bad "overridden directory created"

repo
printf 'specs = docs/ai/specs\n' > .ai-paths
run_env QUEUE_SPECS_DIR from-env specs
check "environment beats the file" "$out" "$(pwd -P)/from-env"

repo
printf 'specs =\n# specs = docs/ai/specs\n' > .ai-paths
run specs
check "a blank value is not a value" "$out" "$(pwd -P)/.ai/specs"

repo
printf 'specs = other-file-dir\n' > "$tmp/elsewhere"
run_env AI_PATHS_FILE "$tmp/elsewhere" specs
check "AI_PATHS_FILE names the config" "$out" "$(pwd -P)/other-file-dir"

repo
run_env TMPDIR "$tmp/tmpdir" scratch
check "scratch follows TMPDIR" "$out" "$tmp/tmpdir"

repo
run --help
check "help exits 0" "$code" "0"
contains "specs" "$out" "help lists a kind"
run docs
check "docs exits 0" "$code" "0"
contains "out-of-scope" "$out" "docs lists out-of-scope"
contains "plan-pack" "$out" "docs lists a human-read kind"
contains "writing-plans" "$out" "docs names a writer"

repo
run env
check "env exits 0" "$code" "0"
contains "QUEUE_SPECS_DIR=$(pwd -P)/.ai/specs" "$out" "env prints specs"
contains "QUEUE_PLAN_INDEX=00-index.md" "$out" "env prints the plan index name"
contains "AI_INTENT_DIR=$(pwd -P)/.ai/intent" "$out" "env prints the intent directory"

repo
run specs --name 2026-12-06-ai-path
check "name appends one segment" "$out" "$(pwd -P)/.ai/specs/2026-12-06-ai-path"
[ -d "$(pwd -P)/.ai/specs/2026-12-06-ai-path" ] && ok "named directory created" || bad "named directory created"

repo
run specs --name ../escape
check "an escaping name exits 1" "$code" "1"
contains "one path segment" "$err" "an escaping name names the reason"
[ -d "$tmp/escape" ] && bad "escaping name created nothing" "$tmp/escape exists" || ok "escaping name created nothing"

repo
run specs --name /absolute
check "an absolute name exits 1" "$code" "1"

repo
mkdir -p "$tmp/other"
run specs --root "$tmp/other"
check "--root selects the checkout" "$out" "$tmp/other/.ai/specs"

repo
git -c user.email=t@example.com -c user.name=t commit --allow-empty -q -m init
git worktree add "$tmp/wt" -q
cd "$tmp/wt" || exit 1
run specs
check "a worktree shares the main .ai" "$out" "$tmp/r/.ai/specs"

printf 'shared = false\n' > .ai-paths
run specs
check "shared = false stays local" "$out" "$(pwd -P)/.ai/specs"

cd "$tmp/r" || exit 1
git worktree remove "$tmp/wt" --force

repo
git -c user.email=t@example.com -c user.name=t commit --allow-empty -q -m init
git worktree add "$tmp/wt2" -q
cd "$tmp/wt2" || exit 1
printf 'specs = docs/ai/specs\n' > .ai-paths
run specs
check "a docs path is never shared" "$out" "$(pwd -P)/docs/ai/specs"

cd "$tmp/r" || exit 1
git worktree remove "$tmp/wt2" --force

printf '\n%d passed, %d failed\n' "$pass" "$fail"
[ "$fail" -eq 0 ]
