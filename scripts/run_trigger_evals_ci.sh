#!/usr/bin/env bash
# scripts/run_trigger_evals_ci.sh
# Runs the trigger evals when a model and a key are configured.
# Prints a skip notice and exits 0 when either one is absent.
set -u
here=$(cd "$(dirname "$0")" && pwd); root=$(cd "$here/.." && pwd)
cd "$root" || exit 1
if [ "${1:-}" = "--dry-run" ]; then
  python3 skills/meta/author-skill/scripts/run_trigger_evals.py --dry-run
  exit $?
fi
model=${TRIGGER_MODEL:-}
key=${OPENAI_API_KEY:-}
if [ -z "$model" ] || [ -z "$key" ]; then
  echo "skip: TRIGGER_MODEL or OPENAI_API_KEY is not set"
  exit 0
fi
python3 skills/meta/author-skill/scripts/run_trigger_evals.py --model "$model"