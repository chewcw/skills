#!/usr/bin/env bash
set -euo pipefail
root="$(git rev-parse --show-toplevel)"
tmp="$(mktemp -d)"
trap 'if [ -z "${KEEP_REVIEW_TMP:-}" ]; then rm -rf "$tmp"; fi' EXIT
plan="$tmp/.ai/plans/2026-12-20-120000-plan-review-page"
mkdir -p "$plan"
cat > "$plan/00-index.md" <<'M'
---
issue: 0
stage: plan
---

# Review Page Implementation Plan

**Summary (30 seconds):** Adds an interactive review page.
**Goal:** Show the plan to a human.

## Review
- **Decision points:** Confirm the page stays offline.
- **Risks:** Notes may fail to persist.

## Tasks
| # | File | Deliverable | Depends on |
|---|------|-------------|------------|
| 1 | 01-add-builder.md | Build the page | none |
| 2 | 02-wire-flow.md | Wire the flow | 1 |
M
cat > "$plan/01-add-builder.md" <<'M'
# Task 1: Add the builder

**Depends on:** none

**Files:**
- Create: `scripts/build_plan_review.py`

**Interfaces**
- Produces: `review.html`.

- [ ] **Step 1: Write the builder**

```python
# src/example.py
value = "<script>alert(1)</script>"
```

**Non-goals:** No network request.
M
cat > "$plan/02-wire-flow.md" <<'M'
# Task 2: Wire the flow

**Depends on:** 1

**Files:**
- Modify: `skills/plan/writing-plans/SKILL.md`

**Interfaces**
- Consumes: `review.html`.

- [ ] **Step 1: Read the page**

Open `review.html`.
M
python3 "$root/skills/plan/writing-plans/scripts/build_plan_review.py" "$plan"
out="$plan/review.html"
grep -q 'id="summary"' "$out"
grep -q 'Review points' "$out"
grep -q 'Decision points' "$out"
grep -q 'Risks' "$out"
grep -q 'id="files"' "$out"
grep -q 'scripts/build_plan_review.py' "$out"
grep -q '<details id="task-1" class="task-card"' "$out"
grep -q '<details id="task-2" class="task-card"' "$out"
grep -q '&lt;script&gt;alert(1)&lt;/script&gt;' "$out"
if grep -q '<script>alert(1)</script>' "$out"; then echo "raw script leaked"; exit 1; fi
if grep -Eq '<(script|img|link)[^>]+(src|href)=' "$out"; then echo "external resource"; exit 1; fi
grep -q 'data-plan-name="2026-12-20-120000-plan-review-page"' "$out"
grep -Eq 'data-source-hash="[0-9a-f]{64}"' "$out"
printf '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><rect width="10" height="10"/></svg>' > "$plan/review-diagram.svg"
python3 "$root/skills/plan/writing-plans/scripts/build_plan_review.py" "$plan" >/dev/null
grep -q 'class="task-graph"' "$out"
grep -q 'data-task-link="1"' "$out"
grep -q 'href="#task-1"' "$out"
grep -q 'data-task-link="2"' "$out"
grep -q 'data-edge="1-2"' "$out"
grep -q 'class="change-diagram"' "$out"
grep -q '<rect width="10" height="10"' "$out"
for bad in '<svg><script>x</script></svg>' '<svg onclick="x"></svg>' '<svg><foreignObject></foreignObject></svg>' '<svg><a href="https://example.test/x"></a></svg>' '<!DOCTYPE svg><svg></svg>' '<svg><style>@import "https://example.test/a.css";</style></svg>' '<svg><style>rect{fill:url(https://example.test/x)}</style></svg>' '<svg><text>javascript:alert(1)</text></svg>'; do
  printf '%s' "$bad" > "$plan/review-diagram.svg"
  if python3 "$root/skills/plan/writing-plans/scripts/build_plan_review.py" "$plan" 2>"$tmp/err"; then
    echo "bad diagram should fail"; exit 1
  fi
  grep -q 'review-diagram.svg' "$tmp/err"
done
rm "$plan/review-diagram.svg"
grep -q 'id="selection-menu"' "$out"
grep -q 'id="note-dialog"' "$out"
grep -q 'id="notes-panel"' "$out"
grep -q 'id="copy-feedback"' "$out"
grep -q 'id="download-notes"' "$out"
grep -q 'Copy question' "$out"
grep -q 'Ask a question' "$out"
grep -q 'review-notes:' "$out"
grep -q 'navigator.clipboard' "$out"
grep -q 'formatFeedback' "$out"
grep -q 'formatQuestion' "$out"
bad="$tmp/bad-plan"; mkdir -p "$bad"
printf '# Bad Plan\n' > "$bad/00-index.md"
if python3 "$root/skills/plan/writing-plans/scripts/build_plan_review.py" "$bad" 2>"$tmp/err"; then
  echo "missing Review should fail"; exit 1
fi
grep -q '00-index.md: missing ## Review section' "$tmp/err"
if [ -n "${KEEP_REVIEW_TMP:-}" ]; then echo "kept $plan/review.html"; fi
echo "review builder core checks passed"
