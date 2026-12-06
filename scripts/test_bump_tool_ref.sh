# scripts/test_bump_tool_ref.sh
#!/usr/bin/env bash
# Proves the bump script rewrites, detects drift, and catches a leftover git reference.
# Builds a throwaway tree; nothing touches the real repo or the network.
set -uo pipefail
here=$(cd "$(dirname "$0")" && pwd)
script="$here/bump_tool_ref.py"
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
pass=0 fail=0
ok() { pass=$((pass + 1)); printf '  ok   %s\n' "$1"; }
bad() { fail=$((fail + 1)); printf '  FAIL %s — %s\n' "$1" "${2:-}"; }
check() { [ "$2" = "$3" ] && ok "$1" || bad "$1" "expected [$3] got [$2]"; }

mkdir -p "$tmp/dev-tools/work-queue/work_queue" "$tmp/dev-tools/ai-path/ai_path" "$tmp/skills/a" "$tmp/skills/b"
printf '__version__ = "0.3.0"\n' > "$tmp/dev-tools/work-queue/work_queue/__init__.py"
printf '__version__ = "0.2.0"\n' > "$tmp/dev-tools/ai-path/ai_path/__init__.py"

cat > "$tmp/skills/a/SKILL.md" <<'MD'
---
name: a
description: uses one tool
---

    uv tool install "git+https://github.com/o/r.git@work-queue-v0.2.0#subdirectory=work-queue"
MD

cat > "$tmp/skills/b/SKILL.md" <<'MD'
---
name: b
description: uses both
compatibility: Requires an old thing
---

    uv tool install "git+https://github.com/o/r.git@work-queue-v0.2.0#subdirectory=work-queue"
    uv tool install "git+https://github.com/o/r.git@ai-path-v0.1.0#subdirectory=ai-path"

Run `uv tool install "git+https://github.com/o/r.git@ai-path-v0.1.0#subdirectory=ai-path"` once.

Or `uvx --from "git+https://github.com/o/r.git@work-queue-v0.2.0#subdirectory=work-queue" work-queue docs`.
MD

run() { out=$(python3 "$script" --root "$tmp" "$@" 2>&1); code=$?; }

run --check; check "check fails on drift" "$code" "1"
run;         check "rewrite exits 0" "$code" "0"
run --check; check "check passes after rewrite" "$code" "0"

check "indented line rewritten" \
  "$(grep -c '^    uv tool install chewcw-work-queue==0.3.0$' "$tmp/skills/a/SKILL.md")" "1"
check "inline reference rewritten" \
  "$(grep -v '^compatibility:' "$tmp/skills/b/SKILL.md" | grep -c 'chewcw-ai-path==0.2.0')" "2"
check "compatibility inserted" \
  "$(grep '^compatibility: ' "$tmp/skills/a/SKILL.md")" \
  "compatibility: Requires work-queue 0.3.x on PATH. Install with uv tool install chewcw-work-queue==0.3.0"
check "compatibility replaced for both" \
  "$(grep '^compatibility: ' "$tmp/skills/b/SKILL.md")" \
  "compatibility: Requires work-queue 0.3.x and ai-path 0.2.x on PATH. Install with uv tool install chewcw-work-queue==0.3.0 && uv tool install chewcw-ai-path==0.2.0"
check "uvx form rewritten" \
  "$(grep -c 'uvx --from chewcw-work-queue==0.3.0 work-queue docs' "$tmp/skills/b/SKILL.md")" "1"
check "frontmatter still closed" "$(grep -c '^---$' "$tmp/skills/a/SKILL.md")" "2"

run --audit; check "audit clean after rewrite" "$code" "0"
echo 'see git+https://github.com/x/y.git@z' >> "$tmp/skills/a/SKILL.md"
run --audit; check "audit catches a leftover git ref" "$code" "1"

rm -f "$tmp/skills/b/SKILL.md"
sed -i '/git+https/d' "$tmp/skills/a/SKILL.md"
run --audit; check "audit clean outside skills too" "$code" "0"
printf 'install it: uv tool install "git+ssh://git@example.com/x.git#subdirectory=y"\n' > "$tmp/README.md"
run --audit; check "audit reads a file outside skills" "$code" "1"

printf '\n%d passed, %d failed\n' "$pass" "$fail"
[ "$fail" -eq 0 ]
