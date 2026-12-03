#!/usr/bin/env python3
"""Gate a master-plan pack: coverage, orphans, delegation, freeze.

PURPOSE
    Parse the seven documents of a master-plan pack, check the mechanical rules
    from references/gate.md, and optionally emit pack.json or write SEAL.sha256.

    The pack is a technical handoff, not a project plan: it says what must exist
    and how it is checked, never how long it takes, what it costs, or who works
    on it. An estimate in the pack is a finding, because sizing belongs to the
    people who will do the work.

USAGE
    python3 validate_pack.py <pack-dir>                  findings only, exit 1 on any
    python3 validate_pack.py <pack-dir> --emit           findings + write pack.json
    python3 validate_pack.py <pack-dir> --seal           refuse on findings, else seal inside the folder
    python3 validate_pack.py <pack-dir> --seal --force   seal despite findings
    python3 validate_pack.py <pack-dir> --seal --seal-root
                                                        seal to <initiative>/<version>.sha256, one
                                                        level up, where a copied folder cannot inherit it
    python3 validate_pack.py <pack-dir> --quiet          no summary line

VERSION DIRS
    A pack may sit in a version folder <initiative>/v1.0/, v1.1/. Seal with --seal-root so the
    seal lives beside the folder, never inside it. No path argument: the destination is the
    one place the validator can verify, so it is not configurable.

EXIT CODES
    0  clean            1  findings            2  usage or missing dir
    3  frozen (the pack is sealed and its contents changed)

CONTRACT
    Tables are found by header name, so renaming a column fails the gate. Adding a
    column passes unless it is a sizing column: no estimate is allowed in the pack.
    Standard library only; no dependencies.

ID STABILITY
    Inside a version folder, an R# or WP- in any earlier sealed version must still
    exist here, and a requirement that becomes W must say why. Amendment documents at
    the initiative root must cite ids that still resolve. Prose may be rewritten;
    numbers may not be dropped or handed to a different requirement.
"""

import hashlib
import json
import re
import sys
from pathlib import Path

DOCS = [
    "00-index.md",
    "01-scope-statement.md",
    "02-requirements.md",
    "03-architecture.md",
    "04-design.md",
    "05-phases-wbs.md",
    "06-delegated-and-open.md",
]

# Canonical id patterns. A leading zero is not a variant spelling: `R01` and `R1` would be
# two ids for one requirement, so the second version reads as a dropped requirement plus a
# new one. Padding is therefore rejected rather than quietly folded.
WP_RE = re.compile(r"^WP-[1-9]\d*(?:\.[1-9]\d*)*$")
REQ_RE = re.compile(r"^R[1-9]\d*$")
OPEN_RE = re.compile(r"^O[1-9]\d*$")
DELEG_RE = re.compile(r"^D[1-9]\d*$")
PHASE_RE = re.compile(r"^P[1-9]\d*$")
ASSUME_RE = re.compile(r"^A[1-9]\d*$")
VERSION_RE = re.compile(r"^v(\d+)\.(\d+)$")
# Sizing is the receiver's job, not the pack's. A column or a heading that asks for an
# estimate, or prose that supplies one in days, weeks, or points, turns a technical
# handoff into a project-management plan the author cannot defend. Names only: `cost`
# and `budget` are left alone because a commercial reason is a legitimate out-of-scope
# column, while `dev-days` never is.
SIZING_HEADER = re.compile(
    r"\b(?:estimate[sd]?|effort|sizing|dev[- ]?days?|man[- ]?days?|"
    r"person[- ]?days?|story[- ]?points?|man[- ]?months?|person[- ]?months?|"
    r"headcount|staffing|ftes?)\b", re.I)
SIZING_TEXT = re.compile(
    r"\b(?:dev|developer|engineer|engineering|man|person)[- ]?(?:days?|weeks?|hours?)\b"
    r"|\b(?:story|function)[- ]?points?\b"
    r"|\b(?:man|person)[- ]?months?\b"
    r"|\bFTEs?\b", re.I)
# A heading is a promise about what the section holds, so `## Estimate summary` is caught
# even when the table under it names no unit.
SIZING_HEADING = re.compile(
    r"\b(?:estimat\w*|effort|sizing|day[- ]rate|dev[- ]days?|man[- ]days?|"
    r"person[- ]days?|story[- ]points?)\b", re.I)
# What a cell says when it holds nothing. Shared, because an id cell and an id list must
# read `—` the same way or one of them reports a defect where the author wrote "none".
NO_VALUE = {"—", "-", "–", "none"}
SEAL_NAME = "SEAL.sha256"
PRIORITIES = {"M", "S", "C", "W"}


class Finding:
    __slots__ = ("path", "line", "code", "msg")

    def __init__(self, path, line, code, msg):
        self.path, self.line, self.code, self.msg = path, line, code, msg

    def __str__(self):
        return f"{self.path}:{self.line}: {self.code} {self.msg}"


def read(path):
    return path.read_text(encoding="utf-8").splitlines()


def frontmatter(lines):
    """Scalar-only YAML subset: `key: value`. Nested lists are skipped."""
    if not lines or lines[0].strip() != "---":
        return {}
    out = {}
    for raw in lines[1:]:
        if raw.strip() == "---":
            break
        if ":" in raw and not raw.startswith((" ", "-", "\t")):
            key, _, val = raw.partition(":")
            out[key.strip()] = val.strip().strip('"').strip("'")
    return out


def section(lines, title_re):
    """Return (heading_index, body_lines) for the first heading matching title_re."""
    pat = re.compile(title_re, re.I)
    for i, line in enumerate(lines):
        if line.lstrip().startswith("#") and pat.search(line):
            level = len(line) - len(line.lstrip("#"))
            body = []
            for rest in lines[i + 1:]:
                if rest.lstrip().startswith("#"):
                    if len(rest) - len(rest.lstrip("#")) <= level:
                        break
                body.append(rest)
            return i, body
    return None, []


def tables(lines, offset=0):
    """Yield (lineno, header_cells, rows). lineno is 1-based in the parent document."""
    i = 0
    while i < len(lines):
        if not lines[i].strip().startswith("|"):
            i += 1
            continue
        start = i
        block = []
        while i < len(lines) and lines[i].strip().startswith("|"):
            block.append(lines[i])
            i += 1
        cells = [[c.strip() for c in ln.strip().strip("|").split("|")] for ln in block]
        if len(cells) >= 2 and re.match(r"^:?-{2,}", cells[1][0] or "x"):
            yield start + offset + 1, cells[0], cells[2:]


def fenced(lines, offset=0):
    """Yield (lineno, lang, body_lines) for each ``` block. lineno is the fence line."""
    i = 0
    while i < len(lines):
        if not lines[i].strip().startswith("```"):
            i += 1
            continue
        lang = lines[i].strip()[3:].strip().lower()
        start, body = i, []
        i += 1
        while i < len(lines) and not lines[i].strip().startswith("```"):
            body.append(lines[i])
            i += 1
        yield start + offset + 1, lang, body
        i += 1


def named_tables(lines, *headers, offset=0):
    """Tables whose header contains every given name (substring, case-free)."""
    wanted = [h.lower() for h in headers]
    for lineno, header, rows in tables(lines, offset):
        low = [h.lower() for h in header]
        if all(any(w in h for h in low) for w in wanted):
            index = {}
            for pos, name in enumerate(low):
                index.setdefault(name, pos)
            yield lineno, index, rows


def pick(index, *candidates):
    """Column position for the first candidate name present, else None."""
    for c in candidates:
        for name, pos in index.items():
            if c in name:
                return pos
    return None


def cell(row, pos):
    if pos is None or pos >= len(row):
        return ""
    return row[pos].strip()


class IdRegistry:
    """The tables of one document that allocate one id family.

    Everywhere else an id appears it is a citation, so this is the only place a malformed
    id or a repeated one can be found. Both are reported rather than skipped or overwritten:
    a row that leaves the registry unnoticed takes every check on it with it, and a row that
    overwrites its twin hands the receiver a number that points at different text in each
    document.
    """

    def __init__(self, findings, doc, pattern, prefix, example, offset=0):
        self.findings = findings
        self.doc = doc
        self.pattern = pattern
        self.prefix = prefix
        self.example = example
        self.offset = offset
        self.allocated = {}

    def table(self, lines, id_names, *headers):
        """(line, id, row, column index) for every row in the matching tables."""
        rows = []
        for lineno, index, table_rows in named_tables(lines, *headers, offset=self.offset):
            id_pos = pick(index, *id_names)
            for j, row in enumerate(table_rows):
                key = cell(row, id_pos)
                where = lineno + 2 + j  # lineno is the header; the first row is two below
                if not key or key.lower() in NO_VALUE:
                    filled = [cell(row, pos) for pos in index.values()]
                    if any(f and f.lower() not in NO_VALUE for f in filled):
                        self.findings.append(Finding(
                            self.doc, where, "BAD_ID",
                            f"a row here carries content but no {self.prefix} id; the form is "
                            f"{self.example}"))
                    continue
                if not self.pattern.match(key):
                    self.findings.append(Finding(
                        self.doc, where, "BAD_ID",
                        f"`{key}` is not a valid {self.prefix} id; the form is {self.example}, "
                        "with no dash and no leading zero"))
                    continue
                if key in self.allocated:
                    self.findings.append(Finding(
                        self.doc, where, "DUPLICATE_ID",
                        f"{key} is already allocated at line {self.allocated[key]}; an id is "
                        "allocated once, so the first row stands and this one is ignored"))
                    continue
                self.allocated[key] = where
                rows.append((where, key, row, index))
        return rows


def parse_requirements(lines, findings=None):
    """Requirement rows. `02` has two tables and both allocate from the `R` family, so one
    registry spans them: a target that reuses a functional id is the same defect as a row
    twice in one table."""
    findings = [] if findings is None else findings
    registry = IdRegistry(findings, "02-requirements.md", REQ_RE, "R", "R1")
    reqs, nfr = {}, []
    for where, rid, row, idx in registry.table(lines, ("id",), "requirement", "priority"):
        reqs[rid] = {
            "_line": where,
            "id": rid,
            "text": cell(row, pick(idx, "requirement")),
            "priority": cell(row, pick(idx, "priority")).upper(),
            "acceptance": cell(row, pick(idx, "acceptance")),
            "source": cell(row, pick(idx, "source")),
        }
    for where, rid, row, idx in registry.table(lines, ("id",), "kind", "target"):
        nfr.append({
            "_line": where,
            "id": rid,
            "kind": cell(row, pick(idx, "kind")),
            "target": cell(row, pick(idx, "target")),
            "source": cell(row, pick(idx, "source")),
        })
    return reqs, nfr


def parse_work_packages(lines, findings=None):
    findings = [] if findings is None else findings
    registry = IdRegistry(findings, "05-phases-wbs.md", WP_RE, "WP-", "WP-1.2.1")
    out = {}
    for where, wid, row, idx in registry.table(lines, ("wp",), "wp", "traces"):
        out[wid] = {
            "line": where,
            "id": wid,
            "title": cell(row, pick(idx, "title")),
            "traces_raw": cell(row, pick(idx, "traces")),
            "owner": cell(row, pick(idx, "owner")),
            "depends_raw": cell(row, pick(idx, "depends")),
            "phase": cell(row, pick(idx, "phase")),
            "acceptance": cell(row, pick(idx, "acceptance")),
            "spec": cell(row, pick(idx, "spec")),
        }
    return out


def parse_phases(lines, findings=None):
    findings = [] if findings is None else findings
    registry = IdRegistry(findings, "05-phases-wbs.md", PHASE_RE, "P", "P1")
    out = {}
    for where, pid, row, idx in registry.table(lines, ("phase",), "phase", "outcome"):
        out[pid] = {
            "line": where,
            "id": pid,
            "outcome": cell(row, pick(idx, "outcome")),
            "exit": cell(row, pick(idx, "exit")),
            "includes": cell(row, pick(idx, "includes")),
        }
    return out


def parse_version(directory):
    """(requirements by id, non-functional by id, work packages by id) for a version folder."""
    try:
        reqs, nfr = parse_requirements(read(directory / "02-requirements.md"))
        wps = parse_work_packages(read(directory / "05-phases-wbs.md"))
    except FileNotFoundError:
        return {}, {}, {}
    return reqs, {r["id"]: r for r in nfr}, wps


def token_line(lines, token):
    """1-based line of the first occurrence of a whole token, or 0."""
    pat = re.compile(rf"(?<![\w.-]){re.escape(token)}(?![\w.-])")
    for i, line in enumerate(lines, 1):
        if pat.search(line):
            return i
    return 0


def parse_id_rows(lines, findings, doc, pattern, prefix, example, *headers):
    """Rows of an id table, with columns found by header name."""
    registry = IdRegistry(findings, doc, pattern, prefix, example)
    return [(where, key, {name: cell(row, pos) for name, pos in index.items()})
            for where, key, row, index in registry.table(lines, ("id",), *headers)]


def split_ids(raw):
    if not raw or raw.strip().lower() in NO_VALUE:
        return []
    return [t for t in re.split(r"[,\s]+", raw.strip()) if t]


def expand_traces(raw):
    """`R3-R7` -> R3..R7, plus plain ids. An `[ENABLER] for WP-n` phrase is not a trace."""
    stripped = re.sub(r"\[ENABLER\](?:\s+for\s+WP-[\d.]+)?", "", raw, flags=re.I)
    ids = []
    for tok in split_ids(stripped):
        m = re.match(r"^(R[1-9]\d*)-(R[1-9]\d*)$", tok)
        if m:
            ids.extend(f"R{n}" for n in range(int(m.group(1)[1:]), int(m.group(2)[1:]) + 1))
        else:
            ids.append(tok)
    return ids


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def seal_files(pack_dir):
    """Seals this version can carry: inside the folder, or <version>.sha256 one level up."""
    found = []
    inside = pack_dir / SEAL_NAME
    if inside.exists():
        found.append(inside)
    root = pack_dir.parent / f"{pack_dir.name}.sha256"
    if root.exists() and root != inside:
        found.append(root)
    return found


def verify_seal(pack_dir):
    """Return (seal file, code, document) for every seal that does not hold.

    A seal only attests the folder it sits next to: at the initiative root its entries must
    name this version (`v1.1/00-index.md`), inside the folder they must be bare names. That
    rule is what stops a seal copied from the previous version from looking valid.
    """
    bad = []
    for seal in seal_files(pack_dir):
        at_root = seal.parent.resolve() == pack_dir.resolve().parent
        prefix = f"{pack_dir.name}/" if at_root else ""
        for line in seal.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            digest, _, name = line.partition("  ")
            name = name.strip()
            wrong_place = (at_root and not name.startswith(prefix)) or \
                          (not at_root and "/" in name)
            if wrong_place:
                bad.append((seal.name, "SEAL_MISMATCH", name))
                continue
            rel = name[len(prefix):] if at_root else name
            target = pack_dir / rel
            if not target.exists() or sha256(target) != digest.strip():
                bad.append((seal.name, "SEAL_STALE", rel))
    return bad


def sibling_versions(pack_dir):
    """Version folders beside this one, oldest first. ((major, minor), path)"""
    out = []
    try:
        entries = list(pack_dir.parent.iterdir())
    except OSError:
        return out
    for p in entries:
        m = VERSION_RE.match(p.name)
        if m and p.is_dir():
            out.append(((int(m.group(1)), int(m.group(2))), p.resolve()))
    return sorted(out)


def normalize_docs(directory):
    """Numbered documents as text, minus the header lines that must change per version."""
    docs = {}
    for p in sorted(directory.glob("[0-9][0-9]-*.md")):
        lines = p.read_text(encoding="utf-8").splitlines()
        if p.name == "00-index.md":
            lines = [l for l in lines if not re.match(r"^\s*(version|date):", l)]
        docs[p.name] = lines
    return docs


def check(pack_dir):
    findings = []
    texts = {}
    for name in DOCS:
        p = pack_dir / name
        if p.exists():
            texts[name] = read(p)
        else:
            texts[name] = []
            findings.append(Finding(name, 0, "MISSING_DOC", "document is absent"))

    index = frontmatter(texts["00-index.md"])
    status = (index.get("status") or "").lower()

    reqs, nfr = parse_requirements(texts["02-requirements.md"], findings)
    wps = parse_work_packages(texts["05-phases-wbs.md"], findings)
    phases = parse_phases(texts["05-phases-wbs.md"], findings)

    # No estimate anywhere: not in a column header, not in a heading, not in a cell.
    # The number belongs to whoever does the work, and a number in the pack reads as
    # if it were agreed. One finding per offending line, so a table is one report.
    for name, lines in texts.items():
        for i, line in enumerate(lines, 1):
            text = line.strip()
            if text.startswith("#"):
                if SIZING_HEADING.search(text):
                    findings.append(Finding(
                        name, i, "ESTIMATE_IN_PACK",
                        "this section promises a size or an effort; the pack carries "
                        "none, the receiving team sizes the work"))
                continue
            if text.startswith("|") and any(
                    SIZING_HEADER.search(c.strip())
                    for c in text.strip("|").split("|")):
                findings.append(Finding(
                    name, i, "ESTIMATE_IN_PACK",
                    "this table has a size or effort column; drop it — the pack states "
                    "scope, not effort"))
            elif SIZING_TEXT.search(text):
                findings.append(Finding(
                    name, i, "ESTIMATE_IN_PACK",
                    "this states an effort in days or points; delete it — sizing is the "
                    "receiving team's, not the pack's"))

    for rid, r in reqs.items():
        if not r["acceptance"] or not r["source"] or r["priority"] not in PRIORITIES:
            findings.append(Finding(
                "02-requirements.md", r["_line"], "REQ_MISSING_FIELD",
                f"{rid} needs a priority from M/S/C/W, an acceptance criterion, and a source"))

    covered = set()
    for wid, w in wps.items():
        traces = expand_traces(w["traces_raw"])
        enabler = "[ENABLER]" in w["traces_raw"].upper()
        for t in traces:
            if REQ_RE.match(t):
                covered.add(t)
            elif not t.upper().startswith("[ENABLER]"):
                findings.append(Finding(
                    "05-phases-wbs.md", w["line"], "BAD_ID",
                    f"{wid} traces `{t}`, which is not an R# or [ENABLER]"))
        if not traces and not enabler:
            findings.append(Finding(
                "05-phases-wbs.md", w["line"], "ORPHAN_WP",
                f"{wid} traces nothing and is not [ENABLER]"))
        for field in ("title", "traces_raw", "owner", "depends_raw", "phase", "acceptance"):
            if not w[field]:
                findings.append(Finding(
                    "05-phases-wbs.md", w["line"], "WP_MISSING_FIELD",
                    f"{wid} has an empty `{field}` cell"))
        if w["phase"] and not PHASE_RE.match(w["phase"]):
            findings.append(Finding(
                "05-phases-wbs.md", w["line"], "WP_NO_PHASE",
                f"{wid} phase `{w['phase']}` is not a P#"))
        elif w["phase"] and w["phase"] not in phases:
            findings.append(Finding(
                "05-phases-wbs.md", w["line"], "WP_NO_PHASE",
                f"{wid} names {w['phase']}, which is in no phase row"))

    for rid in list(reqs) + [r["id"] for r in nfr]:
        if rid in covered:
            continue
        if rid in reqs and reqs[rid]["priority"] == "W":
            continue  # W means "won't in this delivery"; the Source cell says why
        line = (reqs.get(rid) or next(r for r in nfr if r["id"] == rid))["_line"]
        findings.append(Finding(
            "02-requirements.md", line, "UNCOVERED_REQ",
            f"{rid} is traced by no work package; trace it, or mark it W and say why"))

    # A picture is checked, not requested. The sections whose content is a graph need
    # one, and a picture that omits a named part is the drift a reader cannot see.
    idx, body = section(texts["03-architecture.md"], r"^\s*#+\s*components")
    components = []
    for _lineno, cidx, rows in named_tables(body, "component"):
        pos = pick(cidx, "component")
        components = [cell(r, pos) for r in rows if cell(r, pos)]
    cidx, cbody = section(texts["03-architecture.md"], r"^\s*#+\s*context")
    coff = (cidx + 1) if cidx is not None else 0
    cblocks = [(ln, b) for ln, _lang, b in fenced(cbody, coff)]
    if len(components) >= 3 and not cblocks:
        findings.append(Finding(
            "03-architecture.md", coff + 1, "DIAGRAM_MISSING",
            f"{len(components)} components and no picture in `Context`; add a mermaid block"))
    if cblocks:
        picture = "\n".join("\n".join(b) for _ln, b in cblocks).lower()
        for name in components:
            if name.lower() not in picture:
                findings.append(Finding(
                    "03-architecture.md", cblocks[0][0], "DIAGRAM_DRIFT",
                    f"`{name}` is in the components table but not in the Context picture"))

    sidx, sbody = section(texts["05-phases-wbs.md"], r"^\s*#+\s*sequence")
    soff = (sidx + 1) if sidx is not None else 0
    sblocks = [(ln, b) for ln, _lang, b in fenced(sbody, soff)]
    dependent = [wid for wid, w in wps.items() if split_ids(w["depends_raw"])]
    if len(dependent) >= 3 and not sblocks:
        findings.append(Finding(
            "05-phases-wbs.md", soff + 1, "DIAGRAM_MISSING",
            f"{len(dependent)} work packages have dependencies and `Sequence` has no picture; "
            "add a mermaid block"))
    if sblocks:
        spicture = "\n".join("\n".join(b) for _ln, b in sblocks)
        for wid in wps:
            if wid not in spicture:
                findings.append(Finding(
                    "05-phases-wbs.md", sblocks[0][0], "DIAGRAM_DRIFT",
                    f"{wid} is in the dictionary but not in the Sequence picture"))
        for wid in sorted(set(re.findall(r"WP-\d+(?:\.\d+)*", spicture))):
            if wps and wid not in wps:
                findings.append(Finding(
                    "05-phases-wbs.md", sblocks[0][0], "DIAGRAM_DRIFT",
                    f"the Sequence picture shows {wid}, which is in no dictionary row"))

    spec_col = None
    for _lineno, didx2, _rows in named_tables(texts["05-phases-wbs.md"], "wp", "traces"):
        spec_col = pick(didx2, "spec")
    if wps and spec_col is None:
        findings.append(Finding(
            "05-phases-wbs.md", 0, "WP_NO_SPEC",
            "the dictionary has no `Spec` column; name the design section each package lives in"))
    else:
        for wid, w in wps.items():
            if not w["spec"]:
                findings.append(Finding(
                    "05-phases-wbs.md", w["line"], "WP_NO_SPEC",
                    f"{wid} names no `Spec` section; a receiver who cannot find the design "
                    "invents it"))

    for wid, w in wps.items():
        for dep in split_ids(w["depends_raw"]):
            if not WP_RE.match(dep):
                findings.append(Finding(
                    "05-phases-wbs.md", w["line"], "BAD_ID",
                    f"{wid} depends on `{dep}`, which is not a WP- id"))
            elif dep not in wps:
                findings.append(Finding(
                    "05-phases-wbs.md", w["line"], "WP_BAD_DEP",
                    f"{wid} depends on {dep}, which does not exist"))

    graph = {wid: [d for d in split_ids(w["depends_raw"]) if d in wps] for wid, w in wps.items()}
    color, reported = {}, set()

    def walk(node, stack):
        color[node] = 1
        for nxt in graph.get(node, []):
            if color.get(nxt) == 1:
                cycle = tuple(sorted(set(stack + [node, nxt])))
                if cycle not in reported:
                    reported.add(cycle)
                    findings.append(Finding(
                        "05-phases-wbs.md", wps[node]["line"], "PHASE_CYCLE",
                        "dependency cycle: " + " -> ".join(stack + [node, nxt])))
                continue
            if color.get(nxt) is None:
                walk(nxt, stack + [node])
        color[node] = 2

    for wid in graph:
        if color.get(wid) is None:
            walk(wid, [])

    for pid, p in phases.items():
        if not p["exit"] or p["exit"].strip().lower() in {"tbd", "-", "—"}:
            findings.append(Finding(
                "05-phases-wbs.md", p["line"], "PHASE_NO_EXIT",
                f"{pid} has no checkable exit criteria"))

    idx, body = section(texts["01-scope-statement.md"], r"^\s*#+\s*out of scope")
    rows = [r for _l, _h, trows in tables(body) for r in trows]
    if idx is None or not rows:
        findings.append(Finding(
            "01-scope-statement.md", (idx or 0) + 1, "EMPTY_OUT_OF_SCOPE",
            "`Out of scope` has no rows; name what is excluded, or write `nothing excluded` and why"))

    idx, body = section(texts["03-architecture.md"], r"^\s*#+\s*pinned decisions")
    pinned = 0
    for lineno, header_idx, rows in named_tables(body, "decision"):
        src = pick(header_idx, "source")
        if src is None:
            findings.append(Finding(
                "03-architecture.md", lineno, "PIN_NO_SOURCE",
                "pinned decisions table has no `Source` column"))
            continue
        for r in rows:
            pinned += 1
            if not cell(r, src):
                findings.append(Finding(
                    "03-architecture.md", lineno, "PIN_NO_SOURCE",
                    f"`{cell(r, 0)}` is pinned with no source; cite one or make it an A#"))

    opens = parse_id_rows(texts["06-delegated-and-open.md"], findings,
                          "06-delegated-and-open.md", OPEN_RE, "O", "O1", "owner")
    for lineno, oid, cols in opens:
        if not cols.get("owner") or not cols.get("needed by"):
            findings.append(Finding(
                "06-delegated-and-open.md", lineno, "OPEN_NO_OWNER",
                f"{oid} needs an owner and a `Needed by` date"))

    didx, dbody = section(texts["00-index.md"], r"^\s*#+\s*decisions")
    drows = [r for _l, _h, trows in tables(dbody) for r in trows]
    if not drows and status in {"ready", "handed-off"}:
        findings.append(Finding(
            "00-index.md", (didx or 0) + 1, "NO_DECISIONS",
            f"status is {status} and `Decisions` names nothing; a reader cannot tell what "
            "they own without reading all seven documents"))

    delegated = parse_id_rows(texts["06-delegated-and-open.md"], findings,
                              "06-delegated-and-open.md", DELEG_RE, "D", "D1", "decision")
    if not delegated and status in {"ready", "handed-off"}:
        findings.append(Finding(
            "06-delegated-and-open.md", 0, "NO_DELEGATED",
            f"status is {status} but nothing is delegated; the pack is doing the receiver's design"))

    for name, lines in texts.items():
        for i, line in enumerate(lines, 1):
            for token in ("TBD", "TODO"):
                if token in line and not re.search(r"\bO\d+\b", line):
                    findings.append(Finding(
                        name, i, "TBD_WITHOUT_OPEN",
                        f"`{token}` with no O# reference; make it an open question"))

    here = pack_dir.resolve()
    siblings = sibling_versions(pack_dir)
    earlier = [(v, p) for v, p in siblings if p != here]
    current = next((v for v, p in siblings if p == here), None)
    if current is not None:
        below = [(v, p) for v, p in earlier if v < current]
        if below:
            _v, prev = below[-1]
            if seal_files(prev) and normalize_docs(prev) == normalize_docs(pack_dir):
                findings.append(Finding(
                    pack_dir.name, 0, "VERSION_NO_DIFF",
                    f"identical to {prev.name}, which is already sealed; a version with no "
                    "diff is a mistake or an empty gesture"))

    # Id stability. An id is allocated once: nothing that an earlier sealed version
    # handed the receiving team may vanish, and a requirement that becomes W must
    # write why. Prose may change, so text is never compared.
    live = dict(reqs)
    live.update({r["id"]: r for r in nfr})
    history = [(v, p) for v, p in earlier if v < (current or v) and seal_files(p)]
    if history:
        ever_req, ever_wp, last_req = {}, {}, {}
        for _v, old in sorted(history):
            old_reqs, old_nfr, old_wps = parse_version(old)
            for rid, row in {**old_reqs, **old_nfr}.items():
                ever_req.setdefault(rid, (old, row))
                last_req[rid] = row
            for wid, row in old_wps.items():
                ever_wp.setdefault(wid, (old, row))

        for rid in sorted(ever_req):
            if rid not in live:
                old = ever_req[rid][0]
                findings.append(Finding(
                    "02-requirements.md", 0, "REQ_DROPPED",
                    f"{rid} was in sealed {old.name} and is gone here; a dropped requirement "
                    "keeps its row and takes priority W with the reason in Source"))

        for rid in sorted(live):
            row, before = live[rid], last_req.get(rid)
            if (row.get("priority") == "W" and before and before.get("priority") != "W"
                    and before["source"].strip() == row["source"].strip()):
                findings.append(Finding(
                    "02-requirements.md", 0, "W_NO_REASON",
                    f"{rid} became W with an unchanged Source; write why it is not being built"))

        for wid in sorted(ever_wp):
            if wid in wps:
                continue
            old, row = ever_wp[wid]
            traced = [t for t in expand_traces(row["traces_raw"]) if REQ_RE.match(t)]
            lost = [t for t in traced
                    if t in live and live[t].get("priority") != "W" and t not in covered]
            if lost:
                findings.append(Finding(
                    "05-phases-wbs.md", 0, "WP_DROPPED",
                    f"{wid} from sealed {old.name} is gone and nothing traces "
                    f"{','.join(lost)} now; restore the package or W the requirement"))

    # The index points at ids. A pointer to an id that resolves nowhere sends the reader
    # to a decision, question, or package that does not exist in this version.
    aidx, abody = section(texts["01-scope-statement.md"], r"^\s*#+\s*assumptions")
    aoffset = (aidx + 1) if aidx is not None else 0
    assumptions = {key for _where, key, _row, _idx in IdRegistry(
        findings, "01-scope-statement.md", ASSUME_RE, "A", "A1", aoffset).table(
            abody, ("id",), "assumption")}
    known = (set(live) | set(wps) | set(phases) | assumptions
             | {o for _l, o, _c in opens} | {d for _l, d, _c in delegated})
    index_lines = texts["00-index.md"]
    for token in sorted(set(re.findall(r"\b(?:R|A|O|D|P)\d+\b|WP-\d+(?:\.\d+)*",
                                       "\n".join(index_lines)))):
        if token not in known:
            findings.append(Finding(
                "00-index.md", token_line(index_lines, token), "INDEX_DANGLING",
                f"names {token}, which resolves in no document of this version"))

    # An amendment cites the ids it alters, and those ids must still resolve here.
    if current is not None and current == max(v for v, _p in siblings):
        root = pack_dir.parent
        for amend in sorted(root.glob("07-amendment-*.md")):
            lines = read(amend)
            text = "\n".join(lines)
            for token in sorted(set(re.findall(r"\bR\d+\b", text))):
                if token not in live:
                    findings.append(Finding(
                        amend.name, token_line(lines, token), "AMENDMENT_DANGLING",
                        f"cites {token}, which resolves in no document of {pack_dir.name}"))
            for token in sorted(set(re.findall(r"\bWP-\d+(?:\.\d+)*\b", text))):
                if token not in wps:
                    findings.append(Finding(
                        amend.name, token_line(lines, token), "AMENDMENT_DANGLING",
                        f"cites {token}, which resolves in no document of {pack_dir.name}"))

    for seal_name, code, name in verify_seal(pack_dir):
        if code == "SEAL_MISMATCH":
            findings.append(Finding(
                seal_name, 0, "SEAL_MISMATCH",
                f"attests `{name}`, which is not a document of this version; a seal copied "
                "from another version proves nothing"))
        else:
            findings.append(Finding(
                seal_name, 0, "SEAL_STALE",
                f"{name} changed after sealing; write a new version, not an edit"))

    return findings, {
        "index": index, "requirements": reqs, "nfr": nfr,
        "work_packages": wps, "phases": phases,
        "delegated": delegated, "open": opens, "pinned": pinned,
    }


def emit(pack_dir, parsed):
    wp_by_req = {rid: [] for rid in parsed["requirements"]}
    for wid, w in parsed["work_packages"].items():
        for t in expand_traces(w["traces_raw"]):
            if t in wp_by_req:
                wp_by_req[t].append(wid)
    payload = {
        "pack": parsed["index"].get("pack", ""),
        "title": parsed["index"].get("title", ""),
        "version": parsed["index"].get("version", ""),
        "status": parsed["index"].get("status", ""),
        "date": parsed["index"].get("date", ""),
        "docs": [{"file": n, "sha256": sha256(pack_dir / n)}
                 for n in DOCS if (pack_dir / n).exists()],
        "requirements": [dict({k: v for k, v in r.items() if not k.startswith("_")},
                              work_packages=wp_by_req.get(rid, []))
                         for rid, r in parsed["requirements"].items()],
        "non_functional": [{k: v for k, v in r.items() if not k.startswith("_")}
                           for r in parsed["nfr"]],
        "work_packages": [{"id": w["id"], "title": w["title"],
                           "traces": expand_traces(w["traces_raw"]),
                           "owner": w["owner"],
                           "depends_on": split_ids(w["depends_raw"]),
                           "phase": w["phase"], "acceptance": w["acceptance"]}
                          for w in parsed["work_packages"].values()],
        "phases": [{"id": p["id"], "outcome": p["outcome"], "exit": p["exit"],
                    "includes": p["includes"]} for p in parsed["phases"].values()],
    }
    target = pack_dir / "pack.json"
    target.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return target


def seal(pack_dir, root=False):
    """Write a seal. Paths inside it are relative to where the seal file sits."""
    docs = sorted(p for p in pack_dir.glob("[0-9][0-9]-*.md"))
    existing = seal_files(pack_dir)
    if root or (existing and existing[0].parent.resolve() == pack_dir.resolve().parent):
        target = pack_dir.parent / f"{pack_dir.name}.sha256"
    else:
        target = pack_dir / SEAL_NAME
    prefix = f"{pack_dir.name}/" if target.parent != pack_dir else ""
    lines = [f"{sha256(p)}  {prefix}{p.name}" for p in docs]
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return len(docs), target


def main(argv):
    rest = argv[1:]
    flags = {a for a in rest if a.startswith("--")}
    args = [a for a in rest if not a.startswith("--")]
    if not args:
        print("usage: validate_pack.py <pack-dir> [--emit] [--seal] [--seal-root] "
              "[--force] [--quiet]")
        return 2

    pack_dir = Path(args[0])
    if not pack_dir.is_dir():
        print(f"validate_pack: not a directory: {pack_dir}")
        return 2

    findings, parsed = check(pack_dir)
    for f in findings:
        print(f)

    if any(f.code in {"SEAL_STALE", "SEAL_MISMATCH"} for f in findings) and "--seal" in flags:
        print(f"\nFROZEN: {pack_dir} is sealed and its contents changed.", file=sys.stderr)
        print("Open the next version folder; never re-seal an edit of a sealed one.",
              file=sys.stderr)
        return 3

    if findings:
        if "--quiet" not in flags:
            print(f"\n{len(findings)} finding(s). The pack is not handoff-ready.", file=sys.stderr)
        if "--seal" in flags and "--force" not in flags:
            print("refusing to seal with findings; fix them or pass --force", file=sys.stderr)
            return 1
        if "--emit" not in flags:
            return 1

    if "--seal" in flags:
        n, target = seal(pack_dir, "--seal-root" in flags)
        print(f"sealed {n} document(s) -> {target}")

    if "--emit" in flags:
        print(f"wrote {emit(pack_dir, parsed)}")

    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
