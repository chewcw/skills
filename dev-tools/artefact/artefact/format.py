# dev-tools/artefact/artefact/format.py
from __future__ import annotations
import re
import sys
from pathlib import Path
from .spec import _PLACEHOLDER_RE, _REQUIRED_FIELDS, _REQUIRED_SECTIONS

_SPEC_SEED_MAP = {"topic": "<topic>", "status": "draft", "gate": "passed",
                  "repo": "<owner/name>", "issue": "0", "revision": "1",
                  "base": "<sha>", "touches": "[]"}
_SPEC_FIELDS = [(name, _SPEC_SEED_MAP[name]) for name in _REQUIRED_FIELDS]
_SPEC_TABLES = {"Revisions": (["Rev", "Date", "Base", "What changed"], 0, -1)}
_SPEC_SEEDS = {"Intent": "`intent/<slug>.md` at revision <N>",
              "User Stories": "- US-1: As a <actor>, I want a <feature>, so that <benefit>.",
              "Implementation Decisions": "- DEC-1: <decision in one line>",
              "Seams": "- SM-1: <seam in one line>",
              "Testing Decisions": "- TD-1: <testing decision in one line>",
              "Out of Scope": "- OOS-1: <boundary in one line>",
              "Revisions": "| Rev | Date | Base | What changed |\n| --- | --- | --- | --- |\n| 1 | YYYY-MM-DD | <sha> | first gate |",
              "Success Criteria": "- SC-1: <claim in one line>. Proof: `<exact command>`"}
_INTENT_TABLES = {"Revisions": (["Rev", "Date", "What changed", "Why", "Affected"], 0, -1)}
_INTENT_SEEDS = {"Revisions": "| Rev | Date | What changed | Why | Affected |\n| --- | --- | --- | --- | --- |\n| 1 | YYYY-MM-DD | intent created | — | all slices |",
              "Slices": "Index only: one line each, link to the ticket.\n\n- [<name>](<url>): <one line>"}
_RETRO_FIELDS = [("proposals", "[]")]
KINDS = {
    "spec:file": {"fields": _SPEC_FIELDS, "headings": list(_REQUIRED_SECTIONS),
                  "tables": _SPEC_TABLES, "seeds": _SPEC_SEEDS, "preamble": "",
                  "optional_fields": ["intent", "spec_in", "superseded-by", "approved", "pack", "work_package"]},
    "spec:issue": {"fields": [], "headings": list(_REQUIRED_SECTIONS),
                   "tables": _SPEC_TABLES, "seeds": _SPEC_SEEDS, "preamble": "<!-- spec: <topic> -->"},
    "intent:file": {"fields": [("slug", "<slug>"), ("revision", "1"), ("updated", "YYYY-MM-DD"), ("epic", "0"), ("triage", "done")],
                    "headings": ["What it is", "Who it is for", "Why now", "Success", "Non-negotiables", "Never", "Hard limits", "Fog", "Slices", "Out of scope", "Revisions"],
                    "tables": _INTENT_TABLES, "seeds": _INTENT_SEEDS, "preamble": "# <Name>"},
    "slice:issue": {"fields": [],
                    "headings": ["Outcome", "Boundary", "Depends on", "Intent", "Why this slice exists"],
                    "tables": {},
                    "seeds": {"Boundary": "- Does: <the narrow thing>\n- Does not: <the adjacent thing left out>",
                              "Depends on": "- #<N> <name>",
                              "Intent": "`intent/<slug>.md` at revision <N>"},
                    "preamble": ""},
    "intent-epic:issue": {"fields": [], "headings": ["Intent", "Epic", "Slices", "Revisions"],
                          "tables": {"Revisions": _INTENT_TABLES["Revisions"]},
                          "seeds": {"Intent": "`intent/<slug>.md` at revision <N>",
                                    "Epic": "#<n> — <title>",
                                    "Slices": "- #<n> <name>",
                                    "Revisions": _INTENT_SEEDS["Revisions"]},
                          "preamble": ""},
    "plan-index:file": {"fields": [("issue", "0"), ("stage", "plan")],
                        "headings": ["Global Constraints", "Conventions", "Tasks"],
                        "tables": {}, "seeds": {},
                        "optional_fields": ["spec", "base", "intent"],
                        "contains": ["**Derived criteria:**"],
                        "preamble": "# <Feature Name> Implementation Plan\n\n**Summary (30 seconds):** <what this builds>\n\n**Goal:** <one sentence>\n\n**Derived criteria:** none"},
    "plan-task:file": {"fields": [], "headings": [], "tables": {}, "seeds": {},
                       "contains": ["**Depends on:**", "**Files:**", "**Interfaces:**", "**Acceptance:**", "**Non-goals:**"],
                       "preamble": "# Task N: <component name>\n\n**Depends on:** none\n\n**Files:**\n\n**Interfaces:**\n\n**Acceptance:** <SC ids this task covers>\n\n**Non-goals:** <what this task must not do>"},
    "plan-issue:issue": {"fields": [],
                         "headings": ["Outcome", "Boundary", "Plan", "Depends on"],
                         "tables": {},
                         "seeds": {"Boundary": "- Does: <the narrow thing>\n- Does not: <the adjacent thing left out>",
                                   "Plan": "- Plan: `<plan-dir>/00-index.md`\n- Verify: `artefact plan verify <plan-dir>`"},
                         "preamble": ""},
    "retro-incident:file": {"fields": _RETRO_FIELDS, "headings": [], "tables": {}, "seeds": {},
                          "optional_fields": ["roadmap", "release", "pack_ref"],
                          "contains": ["**What broke**", "**Root cause**", "**How it got in**", "**Guardrail proposal**"],
                          "preamble": "- **What broke** — <the observable failure>\n- **Root cause** — <one sentence, plus misdirections>\n- **How it got in** — <the stage that missed it>\n- **Guardrail proposal** — <the smallest change>"},
    "retro-cycle:file": {"fields": _RETRO_FIELDS, "headings": [], "tables": {}, "seeds": {},
                       "optional_fields": ["roadmap", "release", "pack_ref"],
                       "contains": ["**Went well**", "**Went wrong**", "**Root pattern**", "**Proposals**"],
                       "preamble": "- **Went well** — <stages with no rework>\n- **Went wrong** — <each friction with evidence>\n- **Root pattern** — <the common cause, or none found>\n- **Proposals** — <zero to three items>"},
    "adr:file": {"fields": [], "headings": ["Status", "Date", "Context", "Decision", "Alternatives Considered", "Consequences"],
                "tables": {},
                "seeds": {"Status": "Proposed", "Date": "YYYY-MM-DD"},
                "preamble": "# ADR-001: <title>"},
    "release-notes:file": {"fields": [], "headings": ["Rollback plan", "What shipped", "Observation window", "Surprises"],
                          "optional_fields": ["roadmap", "release", "pack_ref"],
                          "tables": {"Rollback plan": (["Question", "Answer"], 99, -1)},
                          "seeds": {"Rollback plan": "| Question | Answer |\n| --- | --- |\n| How do we undo this? | <exact command> |\n| What version do we return to? | <previous tag> |\n| Who can run it, right now? | <named person or role> |"},
                          "preamble": "- Version: <version>\n- Tag: <tag>\n- Environment: <target>\n- Commit: <sha>"},
    "glossary:file": {"fields": [], "headings": [], "tables": {}, "seeds": {},
                     "contains": ["| Term | Definition | Avoid |"], "free_headings": True,
                     "preamble": "# <Project> glossary\n\n## Terms\n\n| Term | Definition | Avoid |\n| --- | --- | --- |\n| <term> | <definition> | <avoid> |"},
    "pack-index:file": {"fields": [("pack", "<slug>"), ("title", "<initiative title>"), ("status", "draft"),
               ("version", "1.0"), ("date", "YYYY-MM-DD"), ("requester", "<name or role>"),
               ("tech_lead", "<name, role, or DELEGATED>"), ("source_artifacts", "<artifact>"),
               ("questions_asked", "0")],
    "headings": ["Read this if you are", "Decisions", "Load-bearing assumptions", "Vocabulary",
                 "Where things live", "Changed since the last seal", "Hand this to an agent",
                 "Phases", "Trace summary", "Start here", "What you owe back"],
    "tables": {"Read this if you are": (["Role", "Read", "You decide", "You build or accept", "You must not decide"], 99, -1),
               "Decisions": (["#", "Decision or acceptance", "Who owns it", "Default if unanswered", "Where"], 0, 1),
               "Vocabulary": (["Term", "Here it means"], 99, -1),
               "Phases": (["Phase", "Outcome", "Work packages"], 99, -1)},
    "seeds": {"Read this if you are": "| Role | Read | You decide | You build or accept | You must not decide |\n| --- | --- | --- | --- | --- |\n| Requester | 01, 02, 06 | the boundary, and any change after the seal | the outcome | module layout (`D1`), provider choice |",
              "Decisions": "| # | Decision or acceptance | Who owns it | Default if unanswered | Where |\n| --- | --- | --- | --- | --- |\n| 1 | <decision> | <role> | <default> | <where> |",
              "Vocabulary": "| Term | Here it means |\n| --- | --- |\n| invoice | <the monthly statement, not the line item: one invoice holds many lines> |",
              "Phases": "| Phase | Outcome | Work packages |\n| --- | --- | --- |\n| P1 | <one line> | WP-1, WP-2 |"},
    "contains": ["**Summary (30 seconds):**", "**This pack is:**", "**This pack is not:**"],
    "preamble": "# <Initiative title>\n\n**Summary (30 seconds):** <what is being delivered, for whom, why now, in three sentences.>\n\n**This pack is:** the agreed boundary, the requirement set, the solution shape, and the work breakdown.\n**This pack is not:** an execution plan, a schedule, or a cost baseline."},
    "evidence-summary:file": {"fields": [], "headings": [], "tables": {}, "seeds": {},
    "contains": ["Medium:", "Surface:", "Checked:", "Not checked:", "Run:"],
    "preamble": "Medium: <medium>\nSurface: <surface>\nChecked: <what was checked>\nNot checked: <what was not checked>\nRun: <reproduction command>"},
    "study-doc:file": {"fields": [],
    "headings": ["Overview", "Architecture", "Flows", "Concepts", "Business Logic", "Function Index", "Classes"],
    "optional": ["Classes"], "tables": {}, "seeds": {}, "preamble": "# <Study title>"},
    "pr-body:issue": {"fields": [],
    "headings": ["What", "Why", "How", "Merge", "Tests", "Review", "Evidence"],
    "optional": ["Merge", "Evidence"], "tables": {},
    "seeds": {"Evidence": "```text\n<command output capture>\n```"},
    "preamble": ""},
}
KINDS["slice:file"] = KINDS["slice:issue"]
KINDS["pr-body:file"] = KINDS["pr-body:issue"]
KINDS["intent-epic:file"] = KINDS["intent-epic:issue"]
KINDS["plan-issue:file"] = KINDS["plan-issue:issue"]
KINDS["brainstorm:file"] = KINDS["spec:file"]
KINDS["inline:file"] = {
    "fields": [("topic", "<topic>"), ("status", "draft"), ("repo", "<owner/name>"), ("date", "YYYY-MM-DD")],
    "headings": ["Objective", "Boundary", "Success criteria", "Testing", "Tasks"],
    "tables": {},
    "seeds": {"Boundary": "- Does: <the narrow thing>\n- Does not: <the adjacent thing left out>",
              "Success criteria": "- <observable result>",
              "Testing": "- <the command that proves it>",
              "Tasks": "- [ ] 1. <one action> — Verify: `<command>`"},
    "preamble": "# <the change, one line>"}
KINDS["inbox:file"] = {
    "fields": [("status", "local-only"), ("captured", "YYYY-MM-DD"), ("title", "<name>"), ("kind", "task")],
    "headings": ["What", "Where seen", "Why not now"],
    "tables": {},
    "seeds": {"Where seen": "- Task or step: <plan task, skill step>\n- Command: `<command>`\n- Output: <one or two lines, or \"none\">"},
    "preamble": ""}
KINDS["inbox:issue"] = {
    "fields": [], "headings": ["What", "Where seen", "Why not now"], "tables": {},
    "seeds": {"Where seen": "- Task or step: <plan task, skill step>\n- Command: `<command>`\n- Output: <one or two lines, or \"none\">"},
    "preamble": ""}
KINDS["scope:issue"] = {
    "fields": [], "headings": ["Outcome", "Boundary", "Triage Notes", "Further Notes"], "tables": {},
    "seeds": {"Boundary": "- Does: <the narrow thing>\n- Does not: <the adjacent thing left out>",
              "Triage Notes": "**What we've established so far:**\n- <verified fact>\n\n**What we still need:**\n- <open point, or nothing>"},
    "preamble": ""}
KINDS["gate:issue"] = {
    "fields": [], "headings": ["Outcome", "Boundary", "Notes"], "tables": {},
    "seeds": {"Boundary": "- Does: <the narrow thing>\n- Does not: <the adjacent thing left out>"},
    "preamble": ""}
KINDS["scope:file"] = KINDS["scope:issue"]
KINDS["gate:file"] = KINDS["gate:issue"]
KINDS["intent:issue"] = KINDS["intent:file"]
_KEY_RE = re.compile(r"^([A-Za-z0-9_-]+):")
_HEAD_RE = re.compile(r"^##\s+(.+?)\s*$")
_FIXABLE = {"FIELD-ORDER", "SECTION-ORDER", "TABLE-ORDER"}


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
            current = [line]
            blocks.append([match.group(1), current])
        elif current is None:
            if not blocks or blocks[-1][0] != "":
                blocks.append(["", []])
            blocks[-1][1].append(line)
        else:
            current.append(line)
    return blocks, list(lines[end + 1:])


def _sections(lines):
    before = []
    sections = []
    current = None
    skip = _fence_skip(lines)
    for i, line in enumerate(lines):
        match = _HEAD_RE.match(line) if not skip[i] else None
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
    fields = [name for name, _ in defn["fields"]]
    optional = list(defn.get("optional_fields", []))
    if not fields and not optional:
        return
    if blocks is None:
        for name in fields:
            found.append((1, "FIELD-MISSING", name))
        return
    present = [name for name, _ in blocks if name != ""]
    present_set = set(present)
    for name in fields:
        if name not in present_set:
            found.append((1, "FIELD-MISSING", name))
    known = set(fields) | set(optional)
    optional_set = set(optional)
    present_known = [name for name in present if name in known]
    expected_known = [name for name in fields if name in present_set]
    expected_known.extend(name for name in present if name in optional_set)
    if present_known != expected_known:
        found.append((1, "FIELD-ORDER", "frontmatter fields out of definition order"))
    for name in present:
        if name not in known:
            found.append((_key_line(lines, name), "FIELD-UNKNOWN", name))
    # duplicate keys
    end = None
    if lines and lines[0].strip() == "---":
        for i in range(1, len(lines)):
            if lines[i].strip() == "---":
                end = i
                break
    if end is not None:
        counts = {}
        for i in range(1, end):
            match = _KEY_RE.match(lines[i])
            if match is not None:
                name = match.group(1)
                counts[name] = counts.get(name, 0) + 1
                if counts[name] > 1:
                    found.append((i + 1, "FIELD-DUPLICATE", name))


def _section_findings(found, numbered, defn):
    if defn.get("free_headings"):
        return
    body = [line for _, line in numbered]
    skip = _fence_skip(body)
    defined = list(defn["headings"])
    defined_set = set(defined)
    optional = set(defn.get("optional", []))
    positions = []
    for i, line in enumerate(body):
        if skip[i]:
            continue
        match = _HEAD_RE.match(line)
        if match is not None:
            positions.append((i, match.group(1)))
    present = [name for _, name in positions]
    present_set = set(present)
    for name in defined:
        if name not in present_set and name not in optional:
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
    seen_headings = set()
    for i, name in positions:
        if name in seen_headings:
            found.append((numbered[i][0], "SECTION-DUPLICATE", name))
        seen_headings.add(name)


def _table_findings(found, numbered, defn):
    body = [line for _, line in numbered]
    _, sections = _sections(body)
    skip = _fence_skip(body)
    heading_positions = []
    for i, line in enumerate(body):
        if skip[i]:
            continue
        match = _HEAD_RE.match(line)
        if match is not None:
            heading_positions.append((match.group(1), i))
    first = {}
    for (name, offset), (sname, block_lines) in zip(heading_positions, sections):
        if name == sname and name not in first:
            first[name] = (offset, block_lines)
    for heading, (columns, sort_column, direction) in defn["tables"].items():
        entry = first.get(heading)
        if entry is None:
            found.append((1, "TABLE-SHAPE", heading))
            continue
        offset, block = entry
        rows = _rows(block)
        under = [(offset + i, line) for i, line in rows]
        if len(under) < 3:
            line = numbered[under[0][0]][0] if under else 1
            found.append((line, "TABLE-SHAPE", heading))
            continue
        header = _cells(under[0][1])
        sep = _cells(under[1][1])
        if header != columns or any(cell != "---" for cell in sep):
            found.append((numbered[under[0][0]][0], "TABLE-SHAPE", heading))
            continue
        data = under[2:]
        bad = False
        values = []
        sortable = sort_column < len(columns)
        for i, line in data:
            cells = _cells(line)
            if sortable:
                if len(cells) <= sort_column:
                    found.append((numbered[i][0], "TABLE-SHAPE", heading))
                    bad = True
                    break
                value = _num(cells[sort_column])
                if value is None:
                    found.append((numbered[i][0], "TABLE-SHAPE", heading))
                    bad = True
                    break
                values.append(value)
        if bad:
            continue
        if sortable:
            if direction < 0:
                ordered = all(values[i] >= values[i + 1] for i in range(len(values) - 1))
            else:
                ordered = all(values[i] <= values[i + 1] for i in range(len(values) - 1))
            if not ordered:
                found.append((numbered[data[0][0]][0], "TABLE-ORDER", heading))


def _contains_findings(found, lines, defn):
    needles = defn.get("contains", [])
    if not needles:
        return
    last = -1
    for needle in needles:
        pos = None
        for i in range(last + 1, len(lines)):
            if needle in lines[i]:
                pos = i
                break
        if pos is None:
            found.append((1, "CONTAINS-MISSING", needle))
        else:
            last = pos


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
    _contains_findings(found, lines, defn)
    _placeholder_findings(found, lines)
    return found


def render(defn, body_only=False):
    blocks = []
    if defn["fields"] and not body_only:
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


def normalize(text, defn):
    if not defn.get("headings"):
        result = re.sub(r"\n{3,}", "\n\n", text)
        return result.strip("\n") + "\n"
    lines = text.splitlines()
    blocks, body = _fm_blocks(lines)
    out_blocks = []
    if defn.get("fields") or defn.get("optional_fields"):
        if blocks is None:
            if defn["fields"]:
                fm_out = ["---"]
                for name, seed in defn["fields"]:
                    fm_out.append(f"{name}: {seed}")
                fm_out.append("---")
                out_blocks.append(fm_out)
        else:
            groups = {}
            order = []
            leading = []
            for name, block_lines in blocks:
                if name == "":
                    leading.extend(block_lines)
                    continue
                if name not in groups:
                    groups[name] = list(block_lines)
                    order.append(name)
                else:
                    groups[name].extend(block_lines)
            fm_out = ["---"]
            fm_out.extend(leading)
            required = [name for name, _ in defn["fields"]]
            optional = list(defn.get("optional_fields", []))
            for name in required:
                if name in groups:
                    fm_out.extend(groups[name])
                else:
                    fm_out.append(f"{name}: {_dict_seed(defn, name)}")
            for name in order:
                if name in optional and name in groups:
                    fm_out.extend(groups[name])
            fm_out.append("---")
            out_blocks.append(fm_out)
    # sections
    before, sections = _sections(body)
    preamble = _trim(before)
    while preamble and not preamble[0].strip():
        preamble.pop(0)
    if preamble:
        out_blocks.append(preamble)
    present = {}
    for name, block_lines in sections:
        if name not in present:
            present[name] = block_lines
    for heading in defn.get("headings", []):
        if heading not in present:
            continue
        bl = _trim(list(present[heading]))
        if heading in defn.get("tables", {}):
            rows = _rows(bl)
            if rows:
                columns, sort_column, direction = defn["tables"][heading]
                if _cells(rows[0][1]) == columns:
                    data = rows[2:]
                    parsed = []
                    for idx, (ri, line) in enumerate(data):
                        cells = _cells(line)
                        val = _num(cells[sort_column]) if sort_column < len(cells) else None
                        parsed.append((val, idx, cells))
                    def sort_key(item):
                        val, idx, cells = item
                        if val is None:
                            return (1, idx)
                        return (0, direction * val)
                    ordered = sorted(parsed, key=sort_key)
                    new_data = ["| " + " | ".join(cells) + " |" for _, _, cells in ordered]
                    header = "| " + " | ".join(columns) + " |"
                    sep = "| " + " | ".join(["---"] * len(columns)) + " |"
                    tbl = [header, sep] + new_data
                    bl = _trim(bl[:rows[0][0]] + tbl + bl[rows[-1][0] + 1:])
        out_blocks.append(bl)
    # join blocks with one blank line
    out_lines = []
    for i, block in enumerate(out_blocks):
        if i > 0:
            out_lines.append("")
        out_lines.extend(block)
    result = "\n".join(out_lines)
    result = result.rstrip("\n") + "\n"
    return result


def _dict_seed(defn, name):
    for n, seed in defn.get("fields", []):
        if n == name:
            return seed
    return ""


def intent_issue_body(text: str) -> tuple[list[tuple[int, str, str]], str]:
    lines = text.splitlines()
    blocks, body_lines = _fm_blocks(lines)
    if blocks is None:
        return [(1, "FRONTMATTER-MISSING", "no frontmatter block")], ""
    found = findings(text, KINDS["intent:file"])
    if found:
        return found, ""
    start = len(lines) - len(body_lines)
    offset = 0
    while offset < len(body_lines) and not body_lines[offset].strip():
        offset += 1
    if offset == len(body_lines) or re.match(r"^#\s+\S", body_lines[offset]) is None:
        line_no = start + offset + 1 if offset < len(body_lines) else 1
        return [(line_no, "BODY-HEADING-MISSING", "body does not start with a level one heading")], ""
    body = "\n".join(body_lines[offset:]) + "\n"
    return [], body


def cmd_format(args):
    body_only = getattr(args, "body_only", False)
    check = getattr(args, "check", "") or ""
    write = getattr(args, "write", "") or ""
    both = check and write
    if both:
        print("error: use only one of --check and --write", file=sys.stderr)
        return 2
    if body_only and (check or write):
        print("error: --body-only cannot be used with --check or --write", file=sys.stderr)
        return 2
    from_file = getattr(args, "from_file", "") or ""
    if from_file and (check or write or body_only):
        print("error: --from-file cannot be used with --check, --write or --body-only", file=sys.stderr)
        return 2
    key = f"{args.kind}:{args.target}"
    if key not in KINDS:
        kind_exists = any(k.startswith(f"{args.kind}:") for k in KINDS)
        if kind_exists:
            print(f"error: unknown target: {args.target} (kind {args.kind})", file=sys.stderr)
        else:
            print(f"error: unknown kind: {args.kind} (target {args.target})", file=sys.stderr)
        return 2
    defn = KINDS[key]
    if from_file:
        if key != "intent:issue":
            print("error: --from-file requires --kind intent --target issue", file=sys.stderr)
            return 2
        path = Path(from_file)
        if not path.is_file():
            print(f"error: file not found: {from_file}", file=sys.stderr)
            return 2
        found, body = intent_issue_body(path.read_text())
        if found:
            for line, code, message in found:
                print(f"{from_file}:{line}: {code} {message}")
            return 1
        sys.stdout.write(body)
        return 0
    if check:
        path = Path(check)
        if not path.is_file():
            print(f"error: file not found: {check}", file=sys.stderr)
            return 2
        found = findings(path.read_text(), defn)
        for line, code, message in found:
            print(f"{check}:{line}: {code} {message}")
        return 1 if found else 0
    if write:
        path = Path(write)
        if not path.is_file():
            print(f"error: file not found: {write}", file=sys.stderr)
            return 2
        text = path.read_text()
        found = findings(text, defn)
        fatal = any(code not in _FIXABLE for _, code, _ in found)
        if fatal:
            for line, code, message in found:
                print(f"{write}:{line}: {code} {message}")
            return 1
        new = normalize(text, defn)
        if new != text:
            path.write_text(new)
        return 0
    sys.stdout.write(render(defn, body_only=body_only))
    return 0
