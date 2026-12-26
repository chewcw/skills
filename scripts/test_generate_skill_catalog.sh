#!/usr/bin/env bash
# scripts/test_generate_skill_catalog.sh
set -euo pipefail
root=$(cd "$(git rev-parse --show-toplevel)" && pwd)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
mkdir -p "$tmp/skills/review/alpha" "$tmp/skills/build/beta"
printf '%s\n' '---' 'name: alpha' 'description: First job. More detail here.' '---' '' '# Alpha' > "$tmp/skills/review/alpha/SKILL.md"
printf '%s\n' '---' 'name: beta' 'description: >' '  Folded job' '  continues here.' '---' '' '# Beta' > "$tmp/skills/build/beta/SKILL.md"
printf '%s\n' '# Fixture' '' '<!-- skill-catalog:start -->' '<!-- skill-catalog:end -->' > "$tmp/README.md"
python3 "$root/scripts/generate_skill_catalog.py" "$tmp"
grep -q '| `alpha` | review | First job. |' "$tmp/README.md"
grep -q '| `beta` | build | Folded job continues here. |' "$tmp/README.md"
python3 "$root/scripts/generate_skill_catalog.py" --check "$tmp"
python3 "$root/scripts/generate_skill_catalog.py" "$tmp"
python3 "$root/scripts/generate_skill_catalog.py" --check "$tmp"
sed -i 's/First job\./Stale job./' "$tmp/README.md"
if python3 "$root/scripts/generate_skill_catalog.py" --check "$tmp"; then
  echo "check passed on a stale catalog" >&2
  exit 1
fi
python3 "$root/scripts/generate_skill_catalog.py" "$tmp"
python3 "$root/scripts/generate_skill_catalog.py" --check "$tmp"
echo "catalog generator test passed"
