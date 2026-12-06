#!/usr/bin/env bash
# check_push_status.sh
#
# Lists commits in the current branch, tagging each as PUSHED or
# UNPUSHED relative to its upstream tracking branch.
#
# Usage:
#   ./check_push_status.sh [number-of-commits]
#
# Defaults to the last 20 commits if no count is given.
# Must be run from inside a git repository.

set -euo pipefail

COUNT="${1:-20}"

if ! git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    echo "Error: not inside a git repository." >&2
    exit 1
fi

UPSTREAM="$(git rev-parse --abbrev-ref --symbolic-full-name @{u} 2>/dev/null || true)"

if [ -z "$UPSTREAM" ]; then
    echo "No upstream tracking branch configured for the current branch."
    echo "Treating ALL commits as UNPUSHED (nothing to compare against)."
    echo "---"
    git log -n "$COUNT" --format='UNPUSHED %H %s'
    exit 0
fi

echo "Upstream: $UPSTREAM"
echo "---"

# Commits reachable from HEAD but not from upstream = unpushed
UNPUSHED_HASHES="$(git log "${UPSTREAM}..HEAD" --format='%H')"

git log -n "$COUNT" --format='%H %s' | while read -r hash subject; do
    if echo "$UNPUSHED_HASHES" | grep -q "^${hash}$"; then
        echo "UNPUSHED ${hash} ${subject}"
    else
        echo "PUSHED   ${hash} ${subject}"
    fi
done
