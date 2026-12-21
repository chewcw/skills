#!/usr/bin/env bash
# Behaviour tests for sdd-workspace, run against throwaway repositories.
#
#   bash scripts/test_sdd_workspace.sh
#
# Prints one line per check and exits 1 if any check failed. No network, no
# dependency on the working tree's own git state.
set -euo pipefail

here=$(cd "$(dirname "$0")" && pwd)
sdd_workspace="$here/sdd-workspace"
failures=0
checks=0

check() {
  checks=$((checks + 1))
  if [ "$1" = "0" ]; then
    printf '  ok   %s\n' "$2"
  else
    printf '  FAIL %s\n' "$2"
    [ -n "${3:-}" ] && printf '%s\n' "$3" | sed 's/^/       /'
    failures=$((failures + 1))
  fi
}

# A repo with one plan, and a PATH with the coreutils this script uses but
# no uvx, so the missing-uvx check needs no tool.
root=$(mktemp -d)
trap 'rm -rf "$root"' EXIT
repo="$root/repo"
mkdir -p "$repo/.ai/plans/2026-11-09-auth-refresh"
printf 'offline = true\n' > "$repo/.ai-paths"
printf '# index\n' > "$repo/.ai/plans/2026-11-09-auth-refresh/00-index.md"
printf '# task 1\n' > "$repo/.ai/plans/2026-11-09-auth-refresh/01-task.md"
printf '.ai/\n' > "$repo/.gitignore"
git -C "$repo" init -q -b main
git -C "$repo" -c user.name=t -c user.email=t@e commit -q --allow-empty -m init

bindir="$root/bin"
mkdir -p "$bindir"
for tool in bash basename git mkdir mv date dirname sed cat rm chmod ln grep; do
  ln -s "$(command -v "$tool")" "$bindir/$tool"
done
export PATH="$bindir"

plan="$repo/.ai/plans/2026-11-09-auth-refresh"
out=$(cd "$repo" && bash "$sdd_workspace" "$plan" 2>&1 >/dev/null) && status=0 || status=$?
check "$([ "$status" = 1 ] && echo 0 || echo 1)" "no uvx exits 1" "$out"
check "$([ "$(printf '%s' "$out" | grep -c 'uvx is required')" = 1 ] && echo 0 || echo 1)" "stderr names uvx" "$out"

printf '#!/usr/bin/env bash\necho "%s/.ai/sdd/${@: -1}"\n' "$repo" > "$bindir/uvx"
chmod +x "$bindir/uvx"

out=$(cd "$repo" && bash "$sdd_workspace" "$plan" 2>/dev/null)
check "$([ "$out" = "$repo/.ai/sdd/2026-11-09-auth-refresh" ] && echo 0 || echo 1)" \
  "resolves the scratch dir" "$out"

mkdir -p "$out"
ledger='plan: 2026-11-09-auth-refresh
task 1: complete'
printf '%s\n' "$ledger" > "$out/progress.md"

out=$(cd "$repo" && bash "$sdd_workspace" --archive "$plan" 2>/dev/null)
archived="$repo/.ai/sdd/_done/2026-11-09-auth-refresh"
check "$([ "$out" = "$archived" ] && echo 0 || echo 1)" \
  "archive prints the plan-named path" "$out"
check "$([ -f "$archived/progress.md" ] && echo 0 || echo 1)" \
  "the ledger moved with the directory"
check "$([ ! -d "$repo/.ai/sdd/2026-11-09-auth-refresh" ] && echo 0 || echo 1)" \
  "the source directory is gone"

# A second archive of the same plan must not land on top of the first.
mkdir -p "$repo/.ai/sdd/2026-11-09-auth-refresh"
printf 'second run\n' > "$repo/.ai/sdd/2026-11-09-auth-refresh/progress.md"
out=$(cd "$repo" && bash "$sdd_workspace" --archive "$plan" 2>/dev/null)
check "$([ "$out" = "$archived-2" ] && echo 0 || echo 1)" \
  "a second archive gets its own directory" "$out"
check "$([ "$(cat "$archived/progress.md")" = "$ledger" ] && echo 0 || echo 1)" \
  "the first archive was not overwritten"

# Nothing to archive is a no-op, not an error.
out=$(cd "$repo" && bash "$sdd_workspace" --archive "$plan" 2>/dev/null) \
  && status=0 || status=$?
check "$status" "archiving a missing scratch dir exits 0"
check "$([ -z "$out" ] && echo 0 || echo 1)" "and prints no path" "$out"

plain_plan="$repo/.ai/plans/plain"
mkdir -p "$plain_plan" "$repo/.ai/sdd/plain"
printf '# index\n' > "$plain_plan/00-index.md"
out=$(cd "$repo" && bash "$sdd_workspace" --archive "$plain_plan" 2>/dev/null)
plain_archived="$repo/.ai/sdd/_done/$(date +%Y-%m-%d-%H%M%S)-plain"
check "$([ "$out" = "$plain_archived" ] && echo 0 || echo 1)" \
  "a plan without a date still gets a dated archive" "$out"

# Usage errors.
(cd "$repo" && bash "$sdd_workspace" >/dev/null 2>&1) && status=0 || status=$?
check "$([ "$status" = 2 ] && echo 0 || echo 1)" "no argument exits 2"

# A linked worktree prints paths through itself, even when the resolver
# answers with the main checkout path.
wt="$root/wt"
git -C "$repo" worktree add -q "$wt" HEAD
ln -s "$repo/.ai" "$wt/.ai"
stubbin="$root/stubbin"
mkdir -p "$stubbin"
for tool in bash basename git mkdir mv date dirname sed cat rm chmod; do
  ln -sf "$(command -v "$tool")" "$stubbin/$tool"
done
printf '#!/usr/bin/env bash\necho "%s/.ai/sdd/${@: -1}"\n' "$repo" > "$stubbin/uvx"
chmod +x "$stubbin/uvx"
out=$(cd "$wt" && PATH="$stubbin" bash "$sdd_workspace" "$wt/.ai/plans/2026-11-09-auth-refresh" 2>/dev/null)
check "$([ "$out" = "$wt/.ai/sdd/2026-11-09-auth-refresh" ] && echo 0 || echo 1)" \
  "worktree prints paths through itself" "$out"
out=$(cd "$repo" && PATH="$stubbin" bash "$sdd_workspace" "$plan" 2>/dev/null)
check "$([ "$out" = "$repo/.ai/sdd/2026-11-09-auth-refresh" ] && echo 0 || echo 1)" \
  "main checkout path is unchanged" "$out"

echo
if [ "$failures" -ne 0 ]; then
  echo "$failures of $checks checks failed"
  exit 1
fi
echo "$checks checks passed"
