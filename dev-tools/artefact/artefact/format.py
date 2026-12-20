# dev-tools/artefact/artefact/format.py
from __future__ import annotations
import re
import sys
from pathlib import Path
from .spec import _PLACEHOLDER_RE, _REQUIRED_FIELDS, _REQUIRED_SECTIONS

_SPEC_FIELDS = [("topic", "<topic>"), ("status", "draft"), ("gate", "passed"),
                ("repo", "<owner/name>"), ("issue", "0"), ("revision", "1"),
                ("base", "<sha>"), ("touches", "[]")]
_SPEC_TABLES = {"Revisions": (["Rev", "Date", "Base", "What changed"], 0)}
_SPEC_SEEDS = {"Revisions": "| Rev | Date | Base | What changed |\n| --- | --- | --- | --- |\n| 1 | YYYY-MM-DD | <sha> | first gate |"}
KINDS = {
    "spec:file": {"fields": _SPEC_FIELDS, "headings": list(_REQUIRED_SECTIONS),
                  "tables": _SPEC_TABLES, "seeds": _SPEC_SEEDS, "preamble": ""},
    "spec:issue": {"fields": [], "headings": list(_REQUIRED_SECTIONS),
                   "tables": _SPEC_TABLES, "seeds": _SPEC_SEEDS, "preamble": "<!-- spec: <topic> -->"},
}
assert [n for n, _ in _SPEC_FIELDS] == list(_REQUIRED_FIELDS)
_KEY_RE = re.compile(r"^([A-Za-z0-9_-]+):")
_HEAD_RE = re.compile(r"^##\s+(.+?)\s*$")


def _fm_blocks(lines):
    if not lines or lines[0].strip() != "---":
        return None, list(lines)
    end = None
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            end = i
            break
    if end is None:
        return None, list(lines)
    blocks = []
    current = None
    for i in range(1, end):
        line = lines[i]
        match = _KEY_RE.match(line)
        if match is not None:
            current = []
            blocks.append([match.group(1), current])
        elif current is None:
            if not blocks:
                blocks.append(["", []])
            blocks[-1][1].append(line)
        else:
            current.append(line)
    return blocks, list(lines[end + 1:])


def _sections(lines):
    before = []
    sections = []
    current = None
    for line in lines:
        match = _HEAD_RE.match(line)
        if match is not None:
            current = [match.group(1), [line]]
            sections.append(current)
        elif current is None:
            before.append(line)
        else:
            current[1].append(line)
    return before, sections


def _trim(lines):
    out = list(lines)
    while out and not out[-1].strip():
        out.pop()
    return out


def _fence_skip(lines):
    n = len(lines)
    skip = [False] * n
    fence = False
    for i, line in enumerate(lines):
        stripped = line.strip()
        if stripped.startswith("```") or stripped.startswith("~~~"):
            fence = not fence
            continue
        if fence:
            skip[i] = True
    return skip


def _rows(body):
    n = len(body)
    skip = _fence_skip(body)
    start = None
    for i in range(n):
        if skip[i]:
            continue
        if body[i].strip().startswith("|"):
            start = i
            break
    if start is None:
        return []
    rows = []
    index = start
    while index < n and not skip[index] and body[index].strip().startswith("|"):
        rows.append((index, body[index]))
        index += 1
    return rows


def _cells(line):
    text = line.strip()
    if text.startswith("|"):
        text = text[1:]
    if text.endswith("|"):
        text = text[:-1]
    return [cell.strip() for cell in text.split("|")]


def _num(cell):
    text = cell.strip()
    if re.fullmatch(r"-?[0-9]+", text):
        return int(text)
    return None


def _key_line(lines, name):
    for i, line in enumerate(lines, 1):
        match = _KEY_RE.match(line)
        if match is not None and match.group(1) == name:
            return i
    return 1


def _frontmatter_findings(found, blocks, defn, lines):
    if not defn["fields"]:
        return
    fields = [name for name, _ in defn["fields"]]
    if blocks is None:
        for name in fields:
            found.append((1, "FIELD-MISSING", name))
        return
    present = [name for name, _ in blocks if name != ""]
    present_set = set(present)
    for name in fields:
        if name not in present_set:
            found.append((1, "FIELD-MISSING", name))
    known = set(fields)
    expected = [name for name in fields if name in present_set]
    actual = [name for name in present if name in known]
    if actual != expected:
        found.append((1, "FIELD-ORDER", "frontmatter fields out of definition order"))
    for name in present:
        if name not in known:
            found.append((_key_line(lines, name), "FIELD-UNKNOWN", name))


def _section_findings(found, numbered, defn):
    body = [line for _, line in numbered]
    defined = list(defn["headings"])
    defined_set = set(defined)
    positions = []
    for i, line in enumerate(body):
        match = _HEAD_RE.match(line)
        if match is not None:
            positions.append((i, match.group(1)))
    present = [name for _, name in positions]
    present_set = set(present)
    for name in defined:
        if name not in present_set:
            found.append((1, "SECTION-MISSING", name))
    expected = [name for name in defined if name in present_set]
    actual = [name for name in present if name in defined_set]
    if actual != expected:
        first = next((i for i, name in positions if name in defined_set), None)
        line = numbered[first][0] if first is not None else 1
        found.append((line, "SECTION-ORDER", "headings out of definition order"))
    for i, name in positions:
        if name not in defined_set:
            found.append((numbered[i][0], "SECTION-UNKNOWN", name))


def _table_findings(found, numbered, defn):
    body = [line for _, line in numbered]
    _, sections = _sections(body)
    starts = {}
    for i, line in enumerate(body):
        match = _HEAD_RE.match(line)
        if match is not None:
            starts[match.group(1)] = i
    blocks = {}
    for name, block_lines in sections:
        if name not in blocks:
            blocks[name] = block_lines
    for heading, (columns, sort_column) in defn["tables"].items():
        under = []
        block = blocks.get(heading)
        if block is not None:
            offset = starts[heading]
            under = [(offset + i, line) for i, line in _rows(block)]
        if not under or _cells(under[0][1]) != columns:
            line = numbered[under[0][0]][0] if under else 1
            found.append((line, "TABLE-SHAPE", heading))
            continue
        data = under[2:]
        values = []
        for i, line in data:
            cells = _cells(line)
            if len(cells) > sort_column:
                value = _num(cells[sort_column])
                if value is not None:
                    values.append(value)
        ordered = all(values[i] > values[i + 1] for i in range(len(values) - 1))
        if not ordered:
            line = numbered[data[0][0]][0] if data else 1
            found.append((line, "TABLE-ORDER", heading))


def _placeholder_findings(found, lines):
    fence = False
    for i, line in enumerate(lines, 1):
        stripped = line.strip()
        if stripped.startswith("```") or stripped.startswith("~~~"):
            fence = not fence
            continue
        if fence:
            continue
        for match in _PLACEHOLDER_RE.finditer(line):
            found.append((i, "PLACEHOLDER", match.group(0)))


def findings(text, defn):
    lines = text.splitlines()
    found = []
    blocks, body = _fm_blocks(lines)
    start = len(lines) - len(body)
    numbered = [(start + i + 1, line) for i, line in enumerate(body)]
    _frontmatter_findings(found, blocks, defn, lines)
    _section_findings(found, numbered, defn)
    _table_findings(found, numbered, defn)
    _placeholder_findings(found, lines)
    return found


def render(defn):
    blocks = []
    if defn["fields"]:
        frontmatter = ["---"]
        for name, seed in defn["fields"]:
            frontmatter.append(f"{name}: {seed}")
        frontmatter.append("---")
        blocks.append(frontmatter)
    if defn["preamble"]:
        blocks.append([defn["preamble"]])
    seeds = defn.get("seeds", {})
    for heading in defn["headings"]:
        block = [f"## {heading}"]
        if heading in seeds:
            block.append("")
            block.extend(seeds[heading].split("\n"))
        blocks.append(block)
    out = []
    for i, block in enumerate(blocks):
        if i > 0:
            out.append("")
        out.extend(block)
    return "\n".join(out) + "\n"


def cmd_format(args):
    key = f"{args.kind}:{args.target}"
    if key not in KINDS:
        print(f"error: unknown kind: {args.kind} (target {args.target})", file=sys.stderr)
        return 2
    defn = KINDS[key]
    check = getattr(args, "check", "") or ""
    if check:
        path = Path(check)
        if not path.is_file():
            print(f"error: file not found: {check}", file=sys.stderr)
            return 2
        found = findings(path.read_text(), defn)
        for line, code, message in found:
            print(f"{check}:{line}: {code} {message}")
        return 1 if found else 0
    sys.stdout.write(render(defn))
    return 0
