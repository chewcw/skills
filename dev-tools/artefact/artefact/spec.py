from __future__ import annotations
import re
import sys
from pathlib import Path
from . import paths


_REQUIRED_FIELDS = ("topic", "status", "gate", "repo", "issue", "revision", "base", "touches")
_REQUIRED_SECTIONS = ("Problem Statement", "Solution", "User Stories", "Implementation Decisions",
                     "Seams", "Testing Decisions", "Out of Scope", "Further Notes", "Revisions")
_PLACEHOLDER_RE = re.compile(r"(?<![A-Za-z0-9_])(TBD|TODO|FIXME)(?![A-Za-z0-9_])|\?\?\?")


def parse_frontmatter(text: str) -> tuple[dict, int]:
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, 0
    end = None
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            end = i
            break
    if end is None:
        return {}, 0
    data: dict = {}
    i = 1
    while i < end:
        line = lines[i]
        if ":" in line:
            key, value = line.split(":", 1)
            key = key.strip()
            value = value.strip()
            if key == "touches":
                if value == "[]":
                    data[key] = []
                    i += 1
                    continue
                if value == "":
                    collected: list[str] = []
                    i += 1
                    while i < end and lines[i].strip().startswith("- "):
                        item = lines[i].strip()[2:].strip()
                        if item.startswith(("'", '"')) and item.endswith(("'", '"')) and len(item) >= 2:
                            item = item[1:-1]
                        collected.append(item)
                        i += 1
                    data[key] = collected
                    continue
                data[key] = value
            else:
                data[key] = value
        i += 1
    body_start = end + 2
    return data, body_start


def _field_line(lines: list[str], name: str) -> int:
    for i, line in enumerate(lines, 1):
        stripped = line.lstrip()
        if stripped.startswith(f"{name}:"):
            return i
    return 1


def cmd_spec_check(args) -> int:
    path_str = args.file
    p = Path(path_str)
    if not p.is_file():
        print(f"error: spec file not found: {path_str}", file=sys.stderr)
        return 2
    text = p.read_text()
    lines = text.splitlines()
    fm, _ = parse_frontmatter(text)
    display = path_str
    findings: list[str] = []

    specs_dir = paths.specs_dir().resolve()
    try:
        resolved = p.resolve()
        inside = resolved == specs_dir or resolved.is_relative_to(specs_dir)
    except (ValueError, AttributeError):
        inside = str(resolved).startswith(str(specs_dir) + "/") or resolved == specs_dir
    if not inside and not getattr(args, "outside_reason", ""):
        findings.append(f"{display}:1: OUTSIDE-SPECS file sits outside the specs directory; add --outside-reason TEXT")

    for name in _REQUIRED_FIELDS:
        if name not in fm:
            findings.append(f"{display}:1: FIELD-MISSING {name}")

    # values
    if "status" in fm:
        if fm["status"] not in {"draft", "ready", "needs-triage", "local-only"}:
            findings.append(f"{display}:{_field_line(lines, 'status')}: FIELD-BAD status must be one of draft, ready, needs-triage, local-only")
    if "revision" in fm:
        val = fm["revision"]
        if not (isinstance(val, str) and re.fullmatch(r"[1-9][0-9]*", val)):
            findings.append(f"{display}:{_field_line(lines, 'revision')}: FIELD-BAD revision must be a positive integer")
    if "touches" in fm:
        if not isinstance(fm["touches"], list):
            findings.append(f"{display}:{_field_line(lines, 'touches')}: FIELD-BAD touches must be a list")
    if "base" in fm:
        val = fm["base"]
        if not (isinstance(val, str) and re.fullmatch(r"[0-9a-fA-F]{7,40}", val)):
            findings.append(f"{display}:{_field_line(lines, 'base')}: FIELD-BAD base must be a hex string of 7 to 40 characters")
    if "issue" in fm:
        val = fm["issue"]
        ok_issue = val == "0" or val == "none"
        if not ok_issue:
            if not (isinstance(val, str) and re.fullmatch(r"[1-9][0-9]*", val)):
                ok_issue = False
            else:
                ok_issue = True
        if not ok_issue:
            findings.append(f"{display}:{_field_line(lines, 'issue')}: FIELD-BAD issue must be 0, none, or a positive integer")

    # gate pair
    status = fm.get("status")
    gate = fm.get("gate")
    gate_line = _field_line(lines, "gate") if "gate" in fm else 1
    status_line = _field_line(lines, "status") if "status" in fm else 1
    if status == "ready" and isinstance(gate, str) and not gate.startswith("passed"):
        findings.append(f"{display}:{gate_line}: GATE-PAIR status ready requires gate starting with passed")
    if isinstance(gate, str) and gate.startswith("failed") and status != "needs-triage":
        findings.append(f"{display}:{status_line}: GATE-PAIR gate starting with failed requires status needs-triage")

    # sections
    headings_present = set()
    for line in lines:
        m = re.match(r"##\s+(.+?)\s*$", line)
        if m:
            headings_present.add(m.group(1).strip())
    for h in _REQUIRED_SECTIONS:
        if h not in headings_present:
            findings.append(f"{display}:1: SECTION-MISSING {h}")

    # placeholders outside fences
    fence = False
    for i, line in enumerate(lines, 1):
        stripped = line.strip()
        if stripped.startswith("```") or stripped.startswith("~~~"):
            fence = not fence
            continue
        if fence:
            continue
        m = _PLACEHOLDER_RE.search(line)
        if m:
            token = m.group(0)
            findings.append(f"{display}:{i}: PLACEHOLDER {token}")

    for f in findings:
        print(f)
    return 1 if findings else 0
