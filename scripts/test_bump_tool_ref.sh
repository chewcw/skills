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

mkdir -p "$tmp/skills/a" "$tmp/skills/b"

cat > "$tmp/skills/a/SKILL.md" <<'MD'
---
name: a
description: uses one tool
---

    uvx --from "git+https://github.com/o/r.git@work-queue-v0.2.0#subdirectory=work-queue" work-queue
MD

cat > "$tmp/skills/b/SKILL.md" <<'MD'
---
name: b
description: uses both
compatibility: Requires an old thing
---

    uvx --from "git+https://github.com/o/r.git@work-queue-v0.2.0#subdirectory=work-queue" work-queue
    uvx --from "git+https://github.com/o/r.git@ai-path-v0.1.0#subdirectory=ai-path" ai-path

Run `uvx --from "git+https://github.com/o/r.git@ai-path-v0.1.0#subdirectory=ai-path" ai-path` once.

Or `uvx --from "git+https://github.com/o/r.git@work-queue-v0.2.0#subdirectory=work-queue" work-queue docs`.
MD

run() { out=$(python3 "$script" --root "$tmp" "$@" 2>&1); code=$?; }

run --check; check "check fails on drift" "$code" "1"
run;         check "rewrite exits 0" "$code" "0"
run --check; check "check passes after rewrite" "$code" "0"

check "indented line rewritten" \
  "$(grep -c '^    uvx --from chewcw-work-queue@latest work-queue$' "$tmp/skills/a/SKILL.md")" "1"
check "inline reference rewritten" \
  "$(grep -v '^compatibility:' "$tmp/skills/b/SKILL.md" | grep -c 'chewcw-ai-path@latest')" "2"
check "compatibility inserted" \
  "$(grep '^compatibility: ' "$tmp/skills/a/SKILL.md")" \
  "compatibility: Requires work-queue via uvx. Run with uvx --from chewcw-work-queue@latest work-queue"
check "compatibility replaced for both" \
  "$(grep '^compatibility: ' "$tmp/skills/b/SKILL.md")" \
  "compatibility: Requires work-queue and ai-path via uvx. Run with uvx --from chewcw-work-queue@latest work-queue && uvx --from chewcw-ai-path@latest ai-path"
check "uvx form rewritten" \
  "$(grep -c 'uvx --from chewcw-work-queue@latest work-queue docs' "$tmp/skills/b/SKILL.md")" "1"
check "frontmatter still closed" "$(grep -c '^---$' "$tmp/skills/a/SKILL.md")" "2"
printf '    uv tool install chewcw-ai-path@latest ai-path\n' >> "$tmp/skills/b/SKILL.md"
check "install lead stays untouched" \
  "$(grep -c '^    uv tool install chewcw-ai-path@latest ai-path$' "$tmp/skills/b/SKILL.md")" "1"

run --audit; check "audit clean after rewrite" "$code" "0"
printf 'see chewcw-work-queue==0.9.0 in passing\n' >> "$tmp/skills/a/SKILL.md"
run --audit; check "audit catches a leftover pin" "$code" "1"
sed -i '/chewcw-work-queue==/d' "$tmp/skills/a/SKILL.md"
echo 'see git+https://github.com/x/y.git@z' >> "$tmp/skills/a/SKILL.md"
run --audit; check "audit catches a leftover git ref" "$code" "1"

rm -f "$tmp/skills/b/SKILL.md"
sed -i '/git+https/d' "$tmp/skills/a/SKILL.md"
run --audit; check "audit clean outside skills too" "$code" "0"
printf 'install it: uv tool install "git+ssh://git@example.com/x.git#subdirectory=y"\n' > "$tmp/README.md"
run --audit; check "audit reads a file outside skills" "$code" "1"

printf '\n%d passed, %d failed\n' "$pass" "$fail"
[ "$fail" -eq 0 ]
