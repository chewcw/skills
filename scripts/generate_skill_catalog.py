#!/usr/bin/env python3
# scripts/generate_skill_catalog.py
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

START = "<!-- skill-catalog:start -->"
END = "<!-- skill-catalog:end -->"


def frontmatter(text):
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}
    out = {}
    i = 1
    while i < len(lines) and lines[i].strip() != "---":
        line = lines[i]
        match = re.match(r"^([A-Za-z0-9_-]+):\s?(.*)$", line)
        if not match:
            i += 1
            continue
        key, value = match.group(1), match.group(2).strip()
        parts = []
        if value in (">", "|", ">-", "|-", ">+", "|+"):
            i += 1
            while i < len(lines) and (lines[i].startswith(" ") or lines[i].startswith("\t")):
                parts.append(lines[i].strip())
                i += 1
            out[key] = " ".join(parts)
            continue
        if value:
            parts.append(value)
        i += 1
        while i < len(lines) and (lines[i].startswith(" ") or lines[i].startswith("\t")):
            parts.append(lines[i].strip())
            i += 1
        out[key] = " ".join(parts)
    return out


def clean(value):
    value = re.sub(r"\s+", " ", value).strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        value = value[1:-1].strip()
    return value


def first_sentence(value):
    value = clean(value).replace("|", "\\|")
    head = value.split(". ")[0]
    return head if head.endswith(".") else head + "."


def catalog_rows(root):
    rows = []
    for path in sorted(root.glob("skills/*/*/SKILL.md")):
        meta = frontmatter(path.read_text(encoding="utf-8"))
        name = clean(meta.get("name", path.parent.name))
        stage = path.relative_to(root).parts[1]
        rows.append((stage, name, first_sentence(meta.get("description", ""))))
    rows.sort(key=lambda row: (row[0], row[1]))
    lines = ["| Skill | Stage | Job |", "| --- | --- | --- |"]
    lines += [f"| `{name}` | {stage} | {job} |" for stage, name, job in rows]
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    parser.add_argument("root", nargs="?", type=Path)
    args = parser.parse_args(argv)
    root = args.root or Path(__file__).resolve().parents[1]
    readme = root / "README.md"
    text = readme.read_text(encoding="utf-8")
    if START not in text or END not in text:
        print(f"missing catalog markers in {readme}", file=sys.stderr)
        return 2
    before, rest = text.split(START, 1)
    _, after = rest.split(END, 1)
    generated = before + START + "\n" + catalog_rows(root) + "\n" + END + after
    if args.check:
        if generated != text:
            print(f"stale skill catalog in {readme}", file=sys.stderr)
            return 1
        return 0
    readme.write_text(generated, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
