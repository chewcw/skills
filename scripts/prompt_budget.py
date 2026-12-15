#!/usr/bin/env python3
"""Prompt budget gate: caps skill SKILL.md body words and description chars."""

import argparse
import json
import os
import re
import sys
from pathlib import Path

BODY_CAP = 1500
DESCRIPTION_CAP = 1024

SKIP_DIRS = {".git", ".ai", ".pi", ".venv", "node_modules", "__pycache__", ".worktrees"}

FRONTMATTER_RE = re.compile(
    r"^---[ \t]*\n(.*?)\n---[ \t]*(?:\n|$)(.*)$", re.DOTALL
)


def parse_args(argv):
    parser = argparse.ArgumentParser(prog="prompt_budget.py")
    parser.add_argument("--root", default=None)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--update", action="store_true")
    group.add_argument("--list", action="store_true")
    return parser.parse_args(argv)


def find_skills(root):
    """Return [(abs_path, rel_posix_path)] for every SKILL.md under root.

    Skip blacklisted directories. Stop descending once a skill directory
    (one that holds SKILL.md) is reached.
    """
    root = Path(root)
    results = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        if "SKILL.md" in filenames:
            rel_dir = Path(dirpath).relative_to(root)
            rel = "SKILL.md" if str(rel_dir) == "." else rel_dir.as_posix() + "/SKILL.md"
            results.append((Path(dirpath) / "SKILL.md", rel))
            dirnames[:] = []  # stop descending at a skill directory
    return results


def description_length(frontmatter):
    """Read the description from flat frontmatter, return its char count.

    Handles a plain value, a double-quoted value (json.loads), a single-quoted
    value, and `>` or `|` block scalars. A missing description counts 0.
    """
    lines = frontmatter.split("\n")
    for i, line in enumerate(lines):
        if not line.strip().startswith("description:"):
            continue
        value = line[len("description:"):].lstrip()
        if value == "":
            return 0
        if value.startswith('"'):
            try:
                return len(json.loads(value))
            except json.JSONDecodeError:
                return len(value.strip('"'))
        if value.startswith("'"):
            if len(value) >= 2 and value.endswith("'"):
                return len(value[1:-1])
            return len(value.strip("'"))
        if value in (">", "|"):
            return block_length(lines, i + 1, value)
        return len(value)
    return 0


def block_length(lines, start, style):
    """Measure a `>` (folded) or `|` (literal) block scalar."""
    indent = None
    content = []
    for j in range(start, len(lines)):
        line = lines[j]
        if line.strip() == "":
            if indent is not None:
                content.append(line)
            continue
        cur_indent = len(line) - len(line.lstrip(" "))
        if indent is None:
            indent = cur_indent
        if cur_indent < indent:
            break
        content.append(line[indent:])
    if style == ">":
        non_blank = [c for c in content if c.strip() != ""]
        text = " ".join(non_blank)
    else:
        text = "\n".join(content)
    return len(text)


def read_skill(path):
    """Return (body_word_count, description_char_count) for a SKILL.md file."""
    text = path.read_text(encoding="utf-8")
    m = FRONTMATTER_RE.match(text)
    if not m:
        return len(text.split()), 0
    body = m.group(2)
    return len(body.split()), description_length(m.group(1))


def load_baseline(baseline_path, require_parse):
    """Return the baseline dict. Exit 2 on missing/unparseable when required."""
    if not baseline_path.exists():
        if require_parse:
            print(f"prompt_budget: missing baseline {baseline_path}", file=sys.stderr)
            sys.exit(2)
        return {}
    try:
        return json.loads(baseline_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, ValueError):
        print(f"prompt_budget: unparseable baseline {baseline_path}", file=sys.stderr)
        sys.exit(2)


def check_mode(root, baseline):
    body_cap = baseline.get("body_cap", BODY_CAP)
    description_cap = baseline.get("description_cap", DESCRIPTION_CAP)
    skills = baseline.get("skills", {}) or {}
    findings = []
    for skill_path, rel in find_skills(root):
        body_words, desc_chars = read_skill(skill_path)
        if rel in skills:
            allowed = skills[rel]
            if body_words > allowed:
                findings.append(
                    f"FAIL {rel}: body {body_words} words, allowed {allowed}"
                )
            elif body_words < allowed:
                findings.append(
                    f"FAIL {rel}: body {body_words} words below baseline {allowed} (run --update)"
                )
        else:
            if body_words > body_cap:
                findings.append(
                    f"FAIL {rel}: body {body_words} words, allowed {body_cap}"
                )
        if desc_chars > description_cap:
            findings.append(
                f"FAIL {rel}: description {desc_chars} chars, allowed {description_cap}"
            )
    for finding in findings:
        print(finding)
    return 1 if findings else 0


def update_mode(root, baseline_path):
    measurements = {}
    for skill_path, rel in find_skills(root):
        body_words, _ = read_skill(skill_path)
        measurements[rel] = body_words

    baseline = load_baseline(baseline_path, require_parse=False)
    baseline_skills = baseline.get("skills", {}) or {}

    # Refuse growth: any body count above its existing baseline entry.
    for rel, body_words in measurements.items():
        if rel in baseline_skills and body_words > baseline_skills[rel]:
            print(
                f"prompt_budget: {rel} grew from {baseline_skills[rel]} to {body_words}; refusing --update",
                file=sys.stderr,
            )
            sys.exit(1)

    new_skills = {}
    for rel, body_words in measurements.items():
        if body_words > BODY_CAP:
            new_skills[rel] = body_words

    data = {
        "body_cap": BODY_CAP,
        "description_cap": DESCRIPTION_CAP,
        "skills": dict(sorted(new_skills.items())),
    }
    baseline_path.parent.mkdir(parents=True, exist_ok=True)
    baseline_path.write_text(
        json.dumps(data, indent=2) + "\n", encoding="utf-8"
    )
    return 0


def list_mode(root, baseline):
    body_cap = baseline.get("body_cap", BODY_CAP)
    skills = baseline.get("skills", {}) or {}
    measurements = {}
    for skill_path, rel in find_skills(root):
        body_words, _ = read_skill(skill_path)
        measurements[rel] = body_words
    for rel in sorted(skills):
        if rel in measurements:
            current = measurements[rel]
            print(f"{rel}: {current} words, {current - body_cap} over {body_cap}")
    return 0


def main(argv=None):
    args = parse_args(argv if argv is not None else sys.argv[1:])
    root = Path(args.root) if args.root else Path(__file__).resolve().parent.parent
    baseline_path = root / "scripts" / "prompt_baseline.json"

    if args.update:
        return update_mode(root, baseline_path)

    baseline = load_baseline(baseline_path, require_parse=True)
    if args.list:
        return list_mode(root, baseline)
    return check_mode(root, baseline)


if __name__ == "__main__":
    sys.exit(main())
