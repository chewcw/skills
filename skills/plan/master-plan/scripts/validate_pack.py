#!/usr/bin/env python3
"""Gate a master-plan pack: coverage, orphans, delegation, freeze.

PURPOSE
    Parse the seven documents of a master-plan pack, check the mechanical rules
    from references/gate.md, and optionally emit pack.json or write a root seal.

    The pack is a technical handoff, not a project plan: it says what must exist
    and how it is checked, never how long it takes, what it costs, or who works
    on it. An estimate in the pack is a finding, because sizing belongs to the
    people who will do the work.

USAGE
    python3 validate_pack.py <pack-dir>                  findings only, exit 1 on any
    python3 validate_pack.py <pack-dir> --emit           findings + write pack.json
    python3 validate_pack.py <pack-dir> --seal --seal-root <initiative-root>
                                                        refuse on findings, else seal at the root
    python3 validate_pack.py <pack-dir> --quiet          no summary line
    python3 validate_pack.py <initiative-root> --handoff [--tracker <file>] [--rules-version <v>]
    python3 validate_pack.py --resume <project-root> [--tracker <file>]

VERSION DIRS
    A pack may sit in a version folder <initiative>/v1.0/, v1.1/. The seal lives at the
    initiative root as <version>.sha256, beside the folder and never inside it. Sealing also
    writes CURRENT at that root. A copied folder cannot inherit a root seal.

EXIT CODES
    0  clean            1  findings            2  usage or missing dir
    3  frozen (the pack is sealed and its contents changed)

CONTRACT
    Tables are found by header name, so renaming a column fails the gate. Adding a
    column passes unless it is a sizing column: no estimate is allowed in the pack.
    Standard library only; no dependencies.

ID STABILITY
    Inside a version folder, an R# or WP- in any earlier sealed version must still
    exist here, and a requirement that becomes W must say why. The changelog at
    the initiative root must cite ids that still resolve. Prose may be rewritten;
    numbers may not be dropped or handed to a different requirement.
"""

import difflib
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
PROOF_RE = re.compile(r"^PROOF-[1-9]\d*$")
PHASE_RE = re.compile(r"^P[1-9]\d*$")
ASSUME_RE = re.compile(r"^A[1-9]\d*$")
FLOW_RE = re.compile(r"^F[1-9]\d*$")
STATE_RE = re.compile(r"^ST[1-9]\d*$")
SCREEN_RE = re.compile(r"^SC[1-9]\d*$")
EDGE_RE = re.compile(r"^E[1-9]\d*$")
VERSION_RE = re.compile(r"^v(\d+)\.(\d+)$")
# Sizing belongs to later planning, not the pack's. A column or a heading that asks for an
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
# One id, one meaning across the whole pack. Every prefix belongs to exactly one registry, so
# a token of one shape found in another registry's table is a defect on that row, not a second
# spelling: an id is unique across all seven documents, and the gate says so on the row.
ID_NAMESPACES = [
    (WP_RE, "work package"),
    (REQ_RE, "requirement"),
    (OPEN_RE, "open question"),
    (DELEG_RE, "delegated decision"),
    (PROOF_RE, "proof exercise"),
    (PHASE_RE, "phase"),
    (ASSUME_RE, "assumption"),
    (FLOW_RE, "flow"),
    (STATE_RE, "state"),
    (SCREEN_RE, "screen"),
    (EDGE_RE, "edge case"),
]


def id_namespace(token):
    """The label of the namespace whose pattern `token` matches, or None."""
    for pattern, label in ID_NAMESPACES:
        if pattern.match(token):
            return label
    return None
PRIORITIES = {"M", "S", "C", "W"}


class Finding:
    __slots__ = ("path", "line", "code", "msg")

    def __init__(self, path, line, code, msg):
        self.path, self.line, self.code, self.msg = path, line, code, msg

    def __str__(self):
        return f"{self.path}:{self.line}: {self.code} {self.msg}"


# The nine ISO 25010 characteristics, and what an author might call them. A category is covered
# when the NFR table names it, or when the pack writes `[no target — reason]` for it. Silence is
# the defect: it is indistinguishable from never having considered the category.
QUALITY = [
    ("functional suitability", ("functional", "suitability", "completeness", "correctness")),
    ("performance efficiency", ("performance", "efficiency", "latency", "throughput")),
    ("compatibility", ("compatibility", "interop", "co-existence", "integration")),
    ("interaction capability", ("interaction", "usability", "accessibility", "a11y", "ux")),
    ("reliability", ("reliability", "availability", "uptime", "recoverability", "durability")),
    ("security", ("security", "auth", "authorization", "confidentiality", "integrity")),
    ("maintainability", ("maintainability", "modularity", "testability", "analysability")),
    ("flexibility", ("flexibility", "portability", "scalability", "adaptability", "installability")),
    ("safety", ("safety", "harm", "fail-safe", "health")),
]


def uncovered_quality(body_text):
    """Quality categories the NFR section neither targets nor excludes with a reason."""
    flat = body_text.lower()
    missing = []
    for name, aliases in QUALITY:
        if any(alias in flat for alias in aliases + (name,)):
            continue
        missing.append(name)
    return missing


def read(path):
    return path.read_text(encoding="utf-8").splitlines()


def read_safe(path):
    """Lines of a UTF-8 file, or None when it cannot be read as UTF-8."""
    try:
        return path.read_text(encoding="utf-8").splitlines()
    except (UnicodeDecodeError, OSError):
        return None


def read_blank(path):
    lines = read_safe(path)
    return lines if lines is not None else []


LIST_KEYS = {"source_artifacts", "id_map"}


def frontmatter(lines):
    """Scalar keys plus the two nested list keys the provenance header uses.

    A list entry starts with `- ` and continues on indented `key: value` lines.
    A plain entry with no colon becomes a one-field dict, so a structured-list
    check can tell it from a path and sha256 entry.
    """
    if not lines or lines[0].strip() != "---":
        return {}
    out = {}
    list_key = None
    entry = None
    for raw in lines[1:]:
        if raw.strip() == "---":
            break
        stripped = raw.strip()
        if list_key is not None and stripped.startswith("- "):
            entry = {}
            out[list_key].append(entry)
            body = stripped[2:].strip()
            if ":" in body:
                key, _, val = body.partition(":")
                entry[key.strip()] = val.strip().strip('"').strip("'")
            elif body:
                entry["value"] = body
            continue
        if list_key is not None and entry is not None and raw[:1] in (" ", "\t") and ":" in stripped:
            key, _, val = stripped.partition(":")
            entry[key.strip()] = val.strip().strip('"').strip("'")
            continue
        if ":" in raw and not raw.startswith((" ", "-", "\t")):
            key, _, val = raw.partition(":")
            key = key.strip()
            val = val.strip().strip('"').strip("'")
            if key in LIST_KEYS and not val:
                out[key] = []
                list_key = key
                entry = None
            else:
                out[key] = val
                list_key = None
                entry = None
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
    overwrites its twin hands the builder a number that points at different text in each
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

    def table(self, lines, id_names, *headers, loose=False):
        """(line, id, row, column index) for every row in the matching tables.

        With `loose`, an id cell that does not match the pattern is reported against the row
        instead of withdrawing it. A risk row or a glossary term whose label is not an id is a
        defect on that row, not a reason to hide the row from the checks that read it.
        """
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
                    owner = id_namespace(key)
                    if owner:
                        msg = (f"`{key}` is a {owner} id, filed in a {self.prefix} table; an id "
                               "is unique across the pack, so it belongs in its own registry")
                    else:
                        msg = (f"`{key}` is not a valid {self.prefix} id; the form is "
                               f"{self.example}, with no dash and no leading zero")
                    self.findings.append(Finding(self.doc, where, "BAD_ID", msg))
                    if loose:
                        rows.append((where, key, row, index))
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
            "verify": cell(row, pick(idx, "verif", "test")),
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
            "consumes": cell(row, pick(idx, "consumes")),
            "produces": cell(row, pick(idx, "produces")),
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
    """(requirements, non-functional, work packages, design ids) for a version folder. The
    design ids are the four 04 namespaces as one dict of sets; an older version's own defects
    are parsed into a discard list, because only the current run reports."""
    discard = []
    try:
        req_lines = read_safe(directory / "02-requirements.md")
        wp_lines = read_safe(directory / "05-phases-wbs.md")
        design = read_safe(directory / "04-design.md")
    except (UnicodeDecodeError, OSError):
        return {}, {}, {}, {}
    if req_lines is None or wp_lines is None or design is None:
        return {}, {}, {}, {}
    reqs, nfr = parse_requirements(req_lines)
    wps = parse_work_packages(wp_lines)
    flows, _a = parse_flow_ids(design, discard)
    edges, _b = parse_edge_ids(design, discard)
    stidx, stbody = section(design, r"^\s*#+\s*states\s*$")
    states = IdRegistry(discard, "04-design.md", STATE_RE, "ST", "ST1",
                        (stidx + 1) if stidx is not None else 0)
    scidx, scbody = section(design, r"^\s*#+\s*screens\s*$")
    screens = IdRegistry(discard, "04-design.md", SCREEN_RE, "SC", "SC1",
                         (scidx + 1) if scidx is not None else 0)
    design_ids = (set(flows) | set(edges)
                  | {key for _w, key, _r, _i in states.table(stbody, ("id",), "state")}
                  | {key for _w, key, _r, _i in screens.table(scbody, ("id",), "screen")})
    return reqs, {r["id"]: r for r in nfr}, wps, design_ids


def token_line(lines, token):
    """1-based line of the first occurrence of a whole token, or 0."""
    pat = re.compile(rf"(?<![\w.-]){re.escape(token)}(?![\w.-])")
    for i, line in enumerate(lines, 1):
        if pat.search(line):
            return i
    return 0


def parse_id_rows(lines, findings, doc, pattern, prefix, example, *headers, scope=None):
    """Rows of an id table, with columns found by header name.

    `scope` narrows the search to the body of the section whose heading it names. `06` holds
    three id tables under three headings, so a table is read inside its own section rather
    than swept out of the whole document.
    """
    if scope is not None:
        _idx, body = section(lines, scope)
        offset = (_idx + 1) if _idx is not None else 0
        lines = body
    else:
        offset = 0
    registry = IdRegistry(findings, doc, pattern, prefix, example, offset)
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
    """The one seal place: <version>.sha256 at the initiative root."""
    root = pack_dir.parent / f"{pack_dir.name}.sha256"
    return [root] if root.exists() else []


def verify_seal(pack_dir):
    """Return (seal file, code, document) for every entry that does not hold.

    The root seal must list exactly the numbered documents in the folder.
    An entry with a wrong prefix or a document missing from the seal is a
    mismatch. A changed or missing attested file is stale.
    """
    bad = []
    for seal in seal_files(pack_dir):
        lines = read_safe(seal)
        if lines is None:
            bad.append((seal.name, "SEAL_MISMATCH", seal.name))
            continue
        prefix = f"{pack_dir.name}/"
        entries = {}
        misnamed = set()
        for line in lines:
            if not line.strip():
                continue
            digest, _, name = line.partition("  ")
            name = name.strip().lstrip("*")
            if not name.startswith(prefix):
                bad.append((seal.name, "SEAL_MISMATCH", name))
                misnamed.add(name.rsplit("/", 1)[-1])
                continue
            entries[name[len(prefix):]] = digest.strip().lower()
        try:
            actual = sorted(p.name for p in pack_dir.glob("[0-9][0-9]-*.md"))
        except OSError:
            actual = []
        for name in actual:
            if name not in entries and name not in misnamed:
                bad.append((seal.name, "SEAL_MISMATCH", name))
        for rel, digest in entries.items():
            target = pack_dir / rel
            if not target.exists():
                bad.append((seal.name, "SEAL_STALE", rel))
            else:
                try:
                    held = sha256(target)
                except OSError:
                    held = ""
                if held != digest:
                    bad.append((seal.name, "SEAL_STALE", rel))
    return bad


def version_tuple(name):
    m = VERSION_RE.match(name or "")
    return (int(m.group(1)), int(m.group(2))) if m else (0, 0)


def parse_current(root):
    """(version, seal hex, state) from the CURRENT file at an initiative root.

    State is one of missing, unparseable, or ok. Extra lines are ignored.
    """
    path = root / 'CURRENT'
    lines = read_safe(path)
    if lines is None:
        return None, None, "missing" if not path.exists() else "unparseable"
    version = None
    seal_hex = None
    for line in lines:
        key, sep, val = line.partition(":")
        if not sep:
            continue
        if key.strip() == "current" and version is None:
            version = val.strip()
        elif key.strip() == "seal" and seal_hex is None:
            seal_hex = val.strip().lower()
    if not version or not seal_hex or not VERSION_RE.match(version):
        return version, seal_hex, "unparseable"
    return version, seal_hex, "ok"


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
    try:
        paths = sorted(directory.glob("[0-9][0-9]-*.md"))
    except OSError:
        return docs
    for p in paths:
        lines = read_safe(p)
        if lines is None:
            continue
        if p.name == "00-index.md":
            lines = [l for l in lines if not re.match(r"^\s*(version|date):", l)]
        docs[p.name] = lines
    return docs


def plain(markdown):
    """A mermaid label with its markup stripped, lowercased, whitespace collapsed."""
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", " ", markdown.lower())).strip()


NODE_LABEL = re.compile(r'\[+\s*"?([^"\]\[]+?)"?\s*\]+')
PARTICIPANT = re.compile(r"^\s*participant\s+\w+\s+as\s+(.+?)\s*$", re.I | re.M)
LEGEND = re.compile(r"legend", re.I)


def picture_labels(body, lang):
    """(line offset, label) for every name a reader sees as a box or a lane.

    A sequence message is an action ("enqueue charge"), not a name, so it is not one of these:
    the participants are what the reader has to be able to resolve in the prose.
    """
    out = []
    seq = "sequence" in lang or "participant" in "\n".join(body).lower()
    for i, ln in enumerate(body):
        if LEGEND.search(ln):
            continue
        if seq:
            m = PARTICIPANT.match(ln)
            if m:
                out.append((i, m.group(1)))
            continue
        for m in NODE_LABEL.finditer(ln):
            out.append((i, m.group(1)))
    return out


def state_names(body):
    """Names a state diagram draws. States are bare tokens, so they are read positionally."""
    out = []
    for i, ln in enumerate(body):
        if LEGEND.search(ln):
            continue
        for m in re.finditer(r"(?:^\s*|-->\s*|\[\*\]\s*-->\s*)([A-Za-z_][\w-]*)", ln):
            name = m.group(1)
            if name.lower() not in {"statediagram", "statediagram-v2", "end", "note", "direction"}:
                out.append((i, name))
    return out


def prose_haystack(lines, start, end):
    """Document text outside [start, end), fence lines removed, markup flattened."""
    kept = [ln for i, ln in enumerate(lines)
            if not start <= i < end and not ln.lstrip().startswith("```")]
    return plain("\n".join(kept))


def check_pictures(doc, lines):
    """A picture is checked in both directions: the rows are inside it, its labels are in the prose.

    Rows-to-picture catches a block drawn from memory. Picture-to-prose is what keeps the text
    authoritative: a box, a participant, or a state the prose never names is a fact the reader
    of the text does not have, and the text is what the builder agent reads.
    """
    findings = []
    for lineno, lang, body in fenced(lines):
        if "mermaid" not in lang:
            continue
        start = lineno - 1
        end = start + 2 + len(body)
        is_state = "statediagram" in lang
        labels = state_names(body) if is_state else picture_labels(body, lang)
        haystack = prose_haystack(lines, start, end)
        for off, label in labels:
            name = plain(label)
            if not name:
                continue
            forms = {name}
            if len(name) > 2 and name.endswith("s"):
                forms.add(name[:-1])
            if is_state:
                forms |= {name.replace(" ", "_"), name.replace(" ", "-")}
            if not any(f and f in haystack for f in forms):
                findings.append(Finding(
                    doc, lineno + 1 + off, "DIAGRAM_DRIFT",
                    f"the picture names `{label.strip()}`, which the prose of this document never "
                    "mentions; name it in the text rather than only in the block"))
    return findings


def parse_risks(lines):
    """`06 § Risks` rows: trigger, what it breaks, mitigation, owner, phase.

    Labels are free text here (`Vendor sandbox slips`), because a risk is a sentence rather than
    an id, and forcing an `X#` onto one would put two registries in reach of the same defect.
    Phases are not free text: a mitigation landing in `P9` names a phase that does not exist.
    """
    findings = []
    registry = IdRegistry(findings, "06-delegated-and-open.md", re.compile(r"."), "", "")
    out = []
    for where, label, row, idx in registry.table(lines, ("risk", "id"), "risk", "trigger",
                                                 loose=True):
        out.append({
            "line": where,
            "label": label,
            "trigger": cell(row, pick(idx, "trigger")),
            "breaks": cell(row, pick(idx, "break", "impact")),
            "mitigation": cell(row, pick(idx, "mitigat")),
            "owner": cell(row, pick(idx, "owner")),
            "phase": cell(row, pick(idx, "phase")),
        })
    return out, findings


def parse_proofs(lines):
    """`06 § Proof of handoff` rows: the exercises the builder runs before they accept."""
    findings = []
    registry = IdRegistry(findings, "06-delegated-and-open.md", PROOF_RE, "PROOF-", "PROOF-1")
    out = []
    for where, pid, row, idx in registry.table(lines, ("id",), "exercise", "passes when"):
        out.append({
            "line": where,
            "id": pid,
            "exercise": cell(row, pick(idx, "exercise")),
            "passes": cell(row, pick(idx, "passes when", "passes", "evidence")),
            "owner": cell(row, pick(idx, "owner")),
        })
    return out, findings


def parse_flow_ids(lines, findings):
    """`### F1 - name` headings under `Flows`. The heading is the allocation, because a flow is
    cited by id (`04 § F1`), and a heading without one has no address to cite. The dash after
    the id is a separator, so the em dash and the hyphen are one form."""
    fidx, fbody = section(lines, r"^\s*#+\s*flows\s*$")
    flows = {}
    if fidx is None:
        return flows, {}
    registry = IdRegistry(findings, "04-design.md", FLOW_RE, "F", "F1", fidx + 1)
    for i, ln in enumerate(fbody):
        s = ln.strip()
        if not s.startswith("###") or len(s) - len(s.lstrip("#")) != 3:
            continue
        text = s.lstrip("#").strip()
        where = fidx + i + 2
        m = re.match(r"^(F[1-9]\d*)\s*(?:—|–|-)\s*(\S.*)$", text)
        if not m:
            first = text.split()[0] if text.split() else ""
            owner = id_namespace(first)
            hint = f"; `{first}` is a {owner} id" if owner else ""
            findings.append(Finding(
                "04-design.md", where, "BAD_ID",
                f"`{text}` is not a flow heading of the form `F1 - name`{hint}"))
            continue
        fid = m.group(1)
        if fid in registry.allocated:
            findings.append(Finding(
                "04-design.md", where, "DUPLICATE_ID",
                f"{fid} is already allocated at line {registry.allocated[fid]}; an id is "
                "allocated once, so the first flow stands and this one is ignored"))
            continue
        registry.allocated[fid] = where
        flows[fid] = {"line": where, "id": fid, "name": m.group(2).strip()}
    return flows, dict(registry.allocated)


def parse_edge_ids(lines, findings):
    """Inline ids on the edge-case bullets: `- **E1 - duplicate submit.** behaviour`. The
    bullet is the allocation. A case that cannot be cited is a case a PROOF exercise cannot
    point at, so an unnumbered bullet is a defect on the bullet."""
    eidx, ebody = section(lines, r"^\s*#+\s*edge cases\s*$")
    edges = {}
    if eidx is None:
        return edges, {}
    registry = IdRegistry(findings, "04-design.md", EDGE_RE, "E", "E1", eidx + 1)
    for i, ln in enumerate(ebody):
        s = ln.strip()
        if not s.startswith("- "):
            continue
        where = eidx + i + 2
        m = re.match(r"^- \*?\*?(E[1-9]\d*)\s*(?:—|–|-|\.)\s*(\S.*)$", s)
        if not m:
            findings.append(Finding(
                "04-design.md", where, "BAD_ID",
                "this edge-case bullet carries no E# id; the form is "
                "`- **E1 - duplicate submit.** expected behaviour`"))
            continue
        eid = m.group(1)
        if eid in registry.allocated:
            findings.append(Finding(
                "04-design.md", where, "DUPLICATE_ID",
                f"{eid} is already allocated at line {registry.allocated[eid]}; an id is "
                "allocated once, so the first case stands and this one is ignored"))
            continue
        registry.allocated[eid] = where
        edges[eid] = {"line": where, "id": eid, "case": m.group(2).rstrip("*").strip()}
    return edges, dict(registry.allocated)


def check(pack_dir):
    findings = []
    texts = {}
    unreadable = False
    for name in DOCS:
        p = pack_dir / name
        if p.exists():
            lines = read_safe(p)
            if lines is None:
                unreadable = True
                texts[name] = []
                findings.append(Finding(name, 0, "UNREADABLE_DOC", "document is not valid UTF-8"))
            else:
                texts[name] = lines
        else:
            texts[name] = []
            findings.append(Finding(name, 0, "MISSING_DOC", "document is absent"))
    if unreadable:
        return findings, {
            "index": {}, "requirements": {}, "nfr": [],
            "work_packages": {}, "phases": {}, "delegated": [], "open": [],
            "assumptions": [], "pinned": 0, "risks": [], "proofs": [],
        }

    index = frontmatter(texts["00-index.md"])
    status = (index.get("status") or "").lower()
    if status not in {"draft", "ready", "handed-off"}:
        findings.append(Finding(
            "00-index.md", 0, "STATUS_UNKNOWN",
            f"status `{index.get('status', '')}` is not draft, ready, or handed-off"))
    for field in ("roadmap", "release", "roadmap_revision", "source_artifacts"):
        value = index.get(field)
        if value is None or value == "" or value == []:
            findings.append(Finding(
                "00-index.md", 0, "PROVENANCE_MISSING", f"missing frontmatter field {field}"))
    if not index.get("rules_version"):
        findings.append(Finding(
            "00-index.md", 0, "RULE_VERSION_MISSING",
            "missing frontmatter field rules_version"))
    arts = index.get("source_artifacts")
    if arts not in (None, "", []):
        structured = (isinstance(arts, list) and bool(arts) and all(
            isinstance(a, dict) and a.get("path") and a.get("sha256") for a in arts))
        if not structured:
            findings.append(Finding(
                "00-index.md", 0, "SOURCE_ARTIFACTS_UNSTRUCTURED",
                "source_artifacts must be a list of entries with path and sha256"))

    reqs, nfr = parse_requirements(texts["02-requirements.md"], findings)
    wps = parse_work_packages(texts["05-phases-wbs.md"], findings)
    phases = parse_phases(texts["05-phases-wbs.md"], findings)

    # The 04 lists that carry citable ids. Flows allocate in their headings and edge cases in
    # their bullets; states and screens allocate in tables. All four are parsed before the
    # work-package loop, because a trace may cite any of them.
    flows, flow_alloc = parse_flow_ids(texts["04-design.md"], findings)
    edges, edge_alloc = parse_edge_ids(texts["04-design.md"], findings)
    stidx, stbody = section(texts["04-design.md"], r"^\s*#+\s*states\s*$")
    states = IdRegistry(findings, "04-design.md", STATE_RE, "ST", "ST1",
                        (stidx + 1) if stidx is not None else 0)
    state_rows = states.table(stbody, ("id",), "state", "entered when")
    scidx, scbody = section(texts["04-design.md"], r"^\s*#+\s*screens\s*$")
    screens = IdRegistry(findings, "04-design.md", SCREEN_RE, "SC", "SC1",
                         (scidx + 1) if scidx is not None else 0)
    screen_rows = screens.table(scbody, ("id",), "screen", "purpose")
    flow_ids = set(flow_alloc)
    edge_ids = set(edge_alloc)
    state_ids = {key for _w, key, _r, _i in state_rows}
    screen_ids = {key for _w, key, _r, _i in screen_rows}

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
                        "none, sizing belongs to later planning"))
                continue
            if text.startswith("|") and any(
                    SIZING_HEADER.search(c.strip())
                    for c in text.strip("|").split("|")):
                findings.append(Finding(
                    name, i, "ESTIMATE_IN_PACK",
                    "this table has a size or effort column; drop it — the pack states "
                    "scope, not effort, and sizing belongs to later planning"))
            elif SIZING_TEXT.search(text):
                findings.append(Finding(
                    name, i, "ESTIMATE_IN_PACK",
                    "this states an effort in days or points; delete it — sizing belongs to "
                    "later planning, not the pack's"))

    for rid, r in reqs.items():
        if not r["acceptance"] or not r["source"] or r["priority"] not in PRIORITIES:
            findings.append(Finding(
                "02-requirements.md", r["_line"], "REQ_MISSING_FIELD",
                f"{rid} needs a priority from M/S/C/W, an acceptance criterion, and a source"))
        if not r["verify"]:
            findings.append(Finding(
                "02-requirements.md", r["_line"], "NO_VERIFICATION",
                f"{rid} names no `Verification`; say test, inspection, analysis, or demo, because a "
                "requirement nobody can check is a wish"))

    id_map = index.get("id_map")
    if isinstance(id_map, list) and id_map:
        targets = {e.get("target") for e in id_map if isinstance(e, dict)}
        for rid in list(reqs) + [r["id"] for r in nfr]:
            if rid not in targets:
                row = reqs.get(rid) or next(r for r in nfr if r["id"] == rid)
                findings.append(Finding(
                    "02-requirements.md", row["_line"], "UNTRACED_REQUIREMENT",
                    f"{rid} has no id_map target and no entry declaring it new"))

    # Silence about a quality category reads the same as never considering it. A target or a
    # stated reason is the difference, and a stated reason is one line to write.
    nidx, nbody = section(texts["02-requirements.md"], r"^\s*#+\s*non-functional")
    if nidx is not None:
        for category in uncovered_quality("\n".join(nbody)):
            findings.append(Finding(
                "02-requirements.md", nidx + 1, "NFR_GAP",
                f"`{category}` has no target and no stated reason in `Non-functional targets`; "
                "add a row, or write `[no target - reason]`"))

    covered = set()
    for wid, w in wps.items():
        traces = expand_traces(w["traces_raw"])
        enabler = "[ENABLER]" in w["traces_raw"].upper()
        for t in traces:
            if REQ_RE.match(t):
                covered.add(t)
            elif t.upper().startswith("[ENABLER]"):
                continue
            else:
                design = next((ids for pat, ids in ((FLOW_RE, flow_ids), (STATE_RE, state_ids),
                                                    (SCREEN_RE, screen_ids), (EDGE_RE, edge_ids))
                               if pat.match(t)), None)
                if design is None:
                    findings.append(Finding(
                        "05-phases-wbs.md", w["line"], "BAD_ID",
                        f"{wid} traces `{t}`, which is not an R# or [ENABLER]"))
                elif t not in design:
                    findings.append(Finding(
                        "05-phases-wbs.md", w["line"], "DANGLING_REF",
                        f"{wid} traces `{t}`, which resolves to no flow, state, screen, or "
                        "edge case in 04"))
        if not traces and not enabler:
            findings.append(Finding(
                "05-phases-wbs.md", w["line"], "ORPHAN_WP",
                f"{wid} traces nothing and is not [ENABLER]"))
        for field in ("title", "traces_raw", "owner", "depends_raw", "phase", "acceptance",
                      "consumes", "produces"):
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

    # A consume resolves somewhere: a produce of another row, a system in External contracts,
    # an entity in Data, or a dependency in 06. Matching is by significant word, so a phrase
    # and the row that supplies it need not read alike word for word; they need only name the
    # same things. An input nobody supplies is discovered mid-phase.
    stop = {"a", "an", "the", "and", "or", "as", "is", "are", "was", "were", "be", "been",
            "its", "their", "they", "them", "of", "in", "on", "at", "to", "for", "from",
            "with", "by", "that", "this", "it"}

    def tokens(text):
        return {t for t in re.findall(r"[a-z][a-z0-9-]*", text.lower())
                if t not in stop and not t.isdigit()}

    source_text = " ".join(w["produces"] for w in wps.values())
    for source_doc, source_heading in (
            ("03-architecture.md", r"^\s*#+\s*external contracts"),
            ("03-architecture.md", r"^\s*#+\s*data\b"),
            ("03-architecture.md", r"^\s*#+\s*runtime"),
            ("06-delegated-and-open.md", r"^\s*#+\s*external dependencies")):
        src_idx, src_body = section(texts[source_doc], source_heading)
        if src_idx is not None:
            source_text += "\n" + "\n".join(src_body)
    source_tokens = tokens(source_text)
    for wid, w in wps.items():
        for phrase in w["consumes"].split(","):
            phrase = phrase.strip()
            if not phrase or phrase in NO_VALUE:
                continue
            phrase_tokens = tokens(phrase)
            if not phrase_tokens:
                continue
            if not all(t in source_tokens or (len(t) > 3 and t[:-1] in source_tokens)
                       for t in phrase_tokens):
                findings.append(Finding(
                    "05-phases-wbs.md", w["line"], "DANGLING_ARTIFACT",
                    f"{wid} consumes `{phrase}`, which no row produces and no contract, entity, "
                    "or external dependency names; point it at its real source, or produce it "
                    "upstream"))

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
    if len(components) >= 2 and not cblocks:
        findings.append(Finding(
            "03-architecture.md", coff + 1, "DIAGRAM_MISSING",
            f"{len(components)} components and no picture in `Context`; two components already "
            "have an arrow between them, so add a mermaid block"))
    if cblocks:
        picture = "\n".join("\n".join(b) for _ln, b in cblocks)
        flat = plain(picture)
        for name in components:
            if plain(name) not in flat:
                findings.append(Finding(
                    "03-architecture.md", cblocks[0][0], "DIAGRAM_DRIFT",
                    f"`{name}` is in the components table but not in the Context picture"))

    # Every picture is checked against the prose beside it, not only the sections that already
    # have a rows-to-picture check.
    for name, lines in texts.items():
        findings.extend(check_pictures(name, lines))

    ridx, rbody = section(texts["03-architecture.md"], r"^\s*#+\s*runtime")
    roff = (ridx + 1) if ridx is not None else 0
    rblocks = [(ln, b) for ln, l, b in fenced(rbody, roff) if "mermaid" in l]
    runtime_text = plain("\n".join(rbody))
    named_in_runtime = [c for c in components if plain(c) in runtime_text]
    if ridx is not None and len(named_in_runtime) >= 2 and not rblocks:
        findings.append(Finding(
            "03-architecture.md", roff + 1, "DIAGRAM_MISSING",
            "`Runtime` names two or more components and has no picture; add a mermaid block, "
            "or state that the only call stays inside one component"))

    didx3, dbody3 = section(texts["03-architecture.md"], r"^\s*#+\s*deployment")
    doff = (didx3 + 1) if didx3 is not None else 0
    dblocks = [(ln, b) for ln, l, b in fenced(dbody3, doff) if "mermaid" in l]
    topologies = len(re.findall(r"^\s*-\s*\*\*", "\n".join(dbody3), re.M))
    if didx3 is not None and topologies >= 2 and not dblocks:
        findings.append(Finding(
            "03-architecture.md", doff + 1, "DIAGRAM_MISSING",
            f"`Deployment` names {topologies} environments and draws no topology; add a mermaid "
            "block, or state that one environment exists and the topology carries nothing"))

    # Auth is a graph whenever more than one party is named, and the parties a reader has to
    # resolve are the components and the external systems the document already lists.
    xidx, xbody = section(texts["03-architecture.md"], r"^\s*#+\s*external contracts")
    systems = []
    for _lineno, xhidx, xrows in named_tables(xbody, "system"):
        xpos = pick(xhidx, "system")
        systems = [cell(r, xpos) for r in xrows if cell(r, xpos)]
    auth_idx, auth_body = section(texts["03-architecture.md"], r"^\s*#+\s*auth")
    if auth_idx is not None:
        auth_off = auth_idx + 1
        auth_blocks = [(ln, b) for ln, l, b in fenced(auth_body, auth_off) if "mermaid" in l]
        auth_text = plain("\n".join(auth_body))
        parties = [p for p in components + systems if plain(p) in auth_text]
        if len(parties) >= 2 and not auth_blocks:
            findings.append(Finding(
                "03-architecture.md", auth_off, "DIAGRAM_MISSING",
                f"`Auth` names {len(parties)} parties and has no picture; add a mermaid block, "
                "or state that one party checks its own token"))

    sidx, sbody = section(texts["05-phases-wbs.md"], r"^\s*#+\s*sequence")
    soff = (sidx + 1) if sidx is not None else 0
    sblocks = [(ln, b) for ln, _lang, b in fenced(sbody, soff)]
    dependent = [wid for wid, w in wps.items() if split_ids(w["depends_raw"])]
    if len(dependent) >= 2 and not sblocks:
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
                    f"{wid} names no `Spec` section; a builder who cannot find the design "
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
        for wid in split_ids(p["includes"].replace(";", ",")):
            if WP_RE.match(wid) and wid in wps and wps[wid]["phase"] != pid:
                findings.append(Finding(
                    "05-phases-wbs.md", p["line"], "PHASE_MEMBERSHIP",
                    f"{pid} includes {wid}, whose Phase cell is {wps[wid]['phase']}"))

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
                          "06-delegated-and-open.md", OPEN_RE, "O", "O1", "owner",
                          scope=r"^\s*#+\s*open")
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
                              "06-delegated-and-open.md", DELEG_RE, "D", "D1", "decision",
                              scope=r"^\s*#+\s*delegated")
    if not delegated and status in {"ready", "handed-off"}:
        findings.append(Finding(
            "06-delegated-and-open.md", 0, "NO_DELEGATED",
            f"status is {status} but nothing is delegated; the pack is doing the builder's design"))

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
    # handed the builder may vanish, and a requirement that becomes W must
    # write why. Prose may change, so text is never compared.
    live = dict(reqs)
    live.update({r["id"]: r for r in nfr})
    history = [(v, p) for v, p in earlier if v < (current or v) and seal_files(p)]
    if history:
        ever_req, ever_wp, last_req = {}, {}, {}
        ever_design = {}
        for _v, old in sorted(history):
            old_reqs, old_nfr, old_wps, old_design = parse_version(old)
            for rid, row in {**old_reqs, **old_nfr}.items():
                ever_req.setdefault(rid, (old, row))
                last_req[rid] = row
            for wid, row in old_wps.items():
                ever_wp.setdefault(wid, (old, row))
            for did in old_design:
                ever_design.setdefault(did, old.name)

        for did in sorted(ever_design):
            if did in (flow_ids | edge_ids | state_ids | screen_ids):
                continue
            findings.append(Finding(
                "04-design.md", 0, "ID_DROPPED",
                f"{did} was in sealed {ever_design[did]} and is gone here; a removed flow, "
                "state, screen, or case keeps its row with the disposition written on it, so "
                "its citations still resolve"))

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
    aidx2, abody2 = section(texts["03-architecture.md"], r"^\s*#+\s*alternatives considered")
    alternatives = len(re.findall(r"^\s*-\s", "\n".join(abody2), re.M))
    if pinned >= 2 and alternatives < 2:
        findings.append(Finding(
            "03-architecture.md", (aidx2 or 0) + 1, "ALT_MISSING",
            f"{pinned} decisions are pinned and `Alternatives considered` holds {alternatives}; "
            "name what lost and what it would have cost, or state that every technical choice "
            "here is a constraint from 01"))

    # A design that moves an existing entity without saying how is the defect a builder
    # cannot recover from: the builder meets it in production, on the data.
    eidx, ebody = section(texts["03-architecture.md"], r"^\s*#+\s*data")
    eoff = (eidx + 1) if eidx is not None else 0
    existing, new_entities = [], []
    reported_state = False
    for _lineno, cidx2, rows in named_tables(ebody, "entity", offset=eoff):
        ent, state = pick(cidx2, "entity"), pick(cidx2, "new or existing")
        if state is None:
            if ent is not None and not reported_state:
                findings.append(Finding(
                    "03-architecture.md", eoff, "DATA_STATE_MISSING",
                    "`03 § Data` carries no `New or existing` column; mark each entity new or existing"))
                reported_state = True
            continue
        existing.extend(cell(r, ent) for r in rows
                        if cell(r, ent) and cell(r, state).strip().lower().startswith("existing"))
        new_entities.extend(cell(r, ent) for r in rows
                            if cell(r, ent) and cell(r, state).strip().lower().startswith("new"))
    midx, mbody = section(texts["04-design.md"], r"^\s*#+\s*migration")
    if len(existing) >= 2 and texts["04-design.md"] and midx is None:
        findings.append(Finding(
            "04-design.md", 0, "MIGRATION_UNDECLARED",
            f"03 § Data holds {len(existing)} existing entities and `Migration` is absent; say what "
            "moves, or `[N/A — nothing stored changes shape or owner]`"))
    if new_entities and texts["04-design.md"]:
        shidx, shbody = section(texts["04-design.md"], r"^\s*#+\s*data shapes")
        if shidx is None:
            findings.append(Finding(
                "04-design.md", 0, "SHAPE_MISSING",
                f"{', '.join(new_entities)} marked new in 03 § Data and `Data shapes` is absent; "
                "shape the entity: field, type, null, unique or indexed, and the note that saves "
                "a wrong guess"))
        else:
            flat_shapes = plain("\n".join(shbody))
            for ent in new_entities:
                if plain(ent) not in flat_shapes:
                    findings.append(Finding(
                        "04-design.md", shidx + 1, "SHAPE_MISSING",
                        f"`{ent}` is marked new in 03 § Data and `Data shapes` never names it; "
                        "the builder cannot implement a schema from a name alone"))
    if midx is not None:
        mtext = plain("\n".join(mbody))
        if "[n/a" not in mtext and not re.search(r"cutover|cut over|go/no-go", mtext, re.I):
            findings.append(Finding(
                "04-design.md", midx + 1, "MIGRATION_NO_CUTOVER",
                "`Migration` states what moves but not the cutover: what must be true before the "
                "switch, and who calls go"))

    # A flow and a state set are graphs by definition, so the pair is demanded at two rows.
    fidx, fbody = section(texts["04-design.md"], r"^\s*#+\s*flows")
    if fidx is not None:
        fblocks = [(ln, b) for ln, l, b in fenced(fbody, fidx + 1) if "mermaid" in l]
        fsteps = sum(len(rows) for _l, _h, rows in tables(fbody))
        if fsteps >= 2 and not fblocks:
            findings.append(Finding(
                "04-design.md", fidx + 1, "DIAGRAM_MISSING",
                f"{fsteps} flow steps and no picture in `Flows`; add a mermaid block above the "
                "table, or keep the flow to a single step and say so"))
    stidx, stbody = section(texts["04-design.md"], r"^\s*#+\s*states")
    if stidx is not None:
        stblocks = [(ln, b) for ln, l, b in fenced(stbody, stidx + 1) if "mermaid" in l]
        nstates = sum(len(rows) for _l, _h, rows in tables(stbody))
        if nstates >= 2 and not stblocks:
            findings.append(Finding(
                "04-design.md", stidx + 1, "DIAGRAM_MISSING",
                f"{nstates} states and no picture in `States`; add a mermaid block above the "
                "table, or keep the state set to one state and say so"))

    sidx3, sbody3 = section(texts["04-design.md"], r"^\s*#+\s*release and rollback")
    if sidx3 is not None and not re.search(
            r"reversed by|rolling back|roll back|rollback is|revert",
            "\n".join(sbody3), re.I):
        findings.append(Finding(
            "04-design.md", sidx3 + 1, "ROLLBACK_UNDECLARED",
            "`Release and rollback` names no reversal; say how the change is taken back out, "
            "even when the answer is that it cannot be"))
    elif sidx3 is not None and not re.search(r"\btrigger\b", "\n".join(sbody3), re.I):
        findings.append(Finding(
            "04-design.md", sidx3 + 1, "RELEASE_NO_TRIGGER",
            "`Release and rollback` says how the change is reversed but not what calls the "
            "reversal; name the signal and who calls it"))

    # A baseline and a limitation list are the two things a builder reconstructs from memory
    # when the pack omits them, and both are cheap to write while the author still knows.
    sidx0, sbody0 = section(texts["01-scope-statement.md"], r"^\s*#+\s*current state")
    if sidx0 is None:
        findings.append(Finding(
            "01-scope-statement.md", 0, "BASELINE_MISSING",
            "`Current state` is absent; a builder cannot tell which behaviour that exists today "
            "must survive, so the builder rebuilds the wrong half"))

    lidx, _lbody = section(texts["03-architecture.md"], r"^\s*#+\s*known limitations")
    if texts["03-architecture.md"] and lidx is None:
        findings.append(Finding(
            "03-architecture.md", 0, "LIMITATION_MISSING",
            "`Known limitations` is absent; a defect the builder inherits silently becomes the "
            "builder's defect, or write `[N/A — nothing in this area is degraded]`"))

    # A delivery nobody measures fails in a caller's log. Silence about metrics reads the same
    # as never considering them, and a `[N/A - reason]` line is one bullet to write.
    ccidx, ccbody = section(texts["03-architecture.md"], r"^\s*#+\s*cross-cutting")
    if ccidx is not None and not any(
            re.search(r"metric|alert|observab|telemetr|measur", ln, re.I)
            for ln in ccbody if ln.strip().startswith("-")):
        findings.append(Finding(
            "03-architecture.md", ccidx + 1, "NO_METRICS",
            "`Cross-cutting concepts` carries no metrics and alerts bullet; say what is measured "
            "and what pages a human, or write `[N/A - reason]` for why this delivery is unmeasured"))

    didx4, dbody4 = section(texts["06-delegated-and-open.md"], r"^\s*#+\s*external dependencies")
    doff4 = (didx4 + 1) if didx4 is not None else 0
    deps = []
    for _lineno, didx5, rows in named_tables(dbody4, "dependency", offset=doff4):
        deps = [r for r in rows if cell(r, pick(didx5, "dependency"))]
        owner, phase = pick(didx5, "owner"), pick(didx5, "needed by phase", "needed by", "phase")
        for r in deps:
            if not cell(r, owner) or not cell(r, phase):
                findings.append(Finding(
                    "06-delegated-and-open.md", _lineno, "DEP_MISSING_FIELD",
                    f"`{cell(r, pick(didx5, 'dependency'))}` needs an owner and the phase it must "
                    "land by; a dependency nobody chases is a phase that cannot exit"))

    ridx, rbody = section(texts["06-delegated-and-open.md"], r"^\s*#+\s*risks")
    risks, risk_findings = parse_risks(rbody)
    findings.extend(risk_findings)
    for r in risks:
        if not r["trigger"] or not r["mitigation"] or not r["phase"]:
            findings.append(Finding(
                "06-delegated-and-open.md", r["line"], "RISK_MISSING_FIELD",
                f"`{r['label']}` needs a trigger, a mitigation, and the phase the mitigation lands "
                "in; a risk with no mitigation is a worry"))
        phase = r["phase"].strip()
        if phase and phase.lower() not in NO_VALUE and phase not in phases:
            findings.append(Finding(
                "06-delegated-and-open.md", r["line"], "RISK_NO_PHASE",
                f"`{r['label']}` mitigation lands in `{phase}`, which is in no phase row"))

    pidx, pbody = section(texts["06-delegated-and-open.md"], r"^\s*#+\s*proof of handoff")
    proofs, proof_findings = parse_proofs(pbody)
    findings.extend(proof_findings)
    for p in proofs:
        if not p["exercise"] or not p["passes"]:
            findings.append(Finding(
                "06-delegated-and-open.md", p["line"], "PROOF_NO_EVIDENCE",
                f"{p['id']} names no pass condition; say what the builder shows when it passes"))
    if not proofs and status in {"ready", "handed-off"}:
        findings.append(Finding(
            "06-delegated-and-open.md", (pidx or 0) + 1, "NO_PROOF",
            f"status is {status} and `Proof of handoff` holds no exercise; a builder who never "
            "built, deployed, or rolled back does not know what they received"))

    aidx, abody = section(texts["01-scope-statement.md"], r"^\s*#+\s*assumptions")
    aoffset = (aidx + 1) if aidx is not None else 0
    arows = IdRegistry(findings, "01-scope-statement.md", ASSUME_RE, "A", "A1",
                       aoffset).table(abody, ("id",), "assumption")
    assumptions = {key for _where, key, _row, _idx in arows}
    assumptions_list = [
        {"id": key, "_line": where,
         "status": cell(row, pick(index, "status")),
         "superseded_by": cell(row, pick(index, "superseded by")),
         "reopened_by": cell(row, pick(index, "reopened by")),
         "cols": {name: cell(row, pos) for name, pos in index.items()}}
        for where, key, row, index in arows]

    register_specs = [
        ("06-delegated-and-open.md", delegated, r"^\s*#+\s*delegated", "decision"),
        ("06-delegated-and-open.md", opens, r"^\s*#+\s*open", "question"),
        ("01-scope-statement.md", assumptions_list, r"^\s*#+\s*assumptions", "assumption"),
    ]
    known_register_ids = ({key for _l, key, _c in delegated}
                          | {key for _l, key, _c in opens} | assumptions)
    resolved_status = {"superseded", "resolved", "closed", "dropped", "answered", "confirmed"}
    for doc_name, rows_in, scope_re, table_key in register_specs:
        _sidx, sbody = section(texts[doc_name], scope_re)
        found_tables = [(hdr) for _ln, hdr, _r in tables(sbody)
                        if any("id" in h.lower() for h in hdr)
                        and any(table_key in h.lower() for h in hdr)]
        if not found_tables:
            findings.append(Finding(
                doc_name, 0, "PACK_RECORD_MISSING_REGISTER",
                "register table is absent, so its lifecycle columns cannot be checked"))
            continue
        for hdr in found_tables:
            low = [h.lower() for h in hdr]
            missing_cols = [c for c in ("status", "superseded by", "reopened by")
                            if not any(c in h for h in low)]
            if missing_cols:
                findings.append(Finding(
                    doc_name, 0, "PACK_RECORD_MISSING_REGISTER",
                    "register table lacks " + ", ".join(missing_cols) + " columns"))
    register_rows = []
    for _l, key, cols in delegated:
        register_rows.append(("06-delegated-and-open.md", _l, key, cols))
    for _l, key, cols in opens:
        register_rows.append(("06-delegated-and-open.md", _l, key, cols))
    for item in assumptions_list:
        register_rows.append(("01-scope-statement.md", item["_line"], item["id"], item["cols"]))
    for doc_name, where, key, cols in register_rows:
        status_val = (cols.get("status") or "").strip().lower()
        if status_val in resolved_status:
            findings.append(Finding(
                doc_name, where, "PACK_RESOLVED_ITEM_ACTIVE",
                f"{key} has status {status_val} but stays in an active register"))
        for col in ("superseded by", "reopened by"):
            for token in re.findall(r"\b[DOA][1-9]\d*\b", cols.get(col) or ""):
                if token not in known_register_ids:
                    findings.append(Finding(
                        doc_name, where, "PACK_SUPERSESSION_DANGLING",
                        f"{key} {col} names {token}, which is in no register"))

    # One id, one meaning across the whole pack. Each registry guards its own table, but two
    # registries claiming one token would hand the builder a number that points at different
    # text in two documents. The map is the pack-wide guarantee the convention relies on.
    allocations = {}

    def claim(token, doc, line):
        if not token:
            return
        first = allocations.get(token)
        if first:
            findings.append(Finding(
                doc, line, "DUPLICATE_ID",
                f"{token} is already allocated in {first[0]} at line {first[1]}; an id is "
                "unique across the pack, so the second claim is ignored"))
            return
        allocations[token] = (doc, line)

    for rid, r in reqs.items():
        claim(rid, "02-requirements.md", r["_line"])
    for r in nfr:
        claim(r["id"], "02-requirements.md", r["_line"])
    for wid, w in wps.items():
        claim(wid, "05-phases-wbs.md", w["line"])
    for pid, p in phases.items():
        claim(pid, "05-phases-wbs.md", p["line"])
    for where, key, _row, _idx in arows:
        claim(key, "01-scope-statement.md", where)
    for _where, key, _cols in opens:
        claim(key, "06-delegated-and-open.md", _where)
    for _where, key, _cols in delegated:
        claim(key, "06-delegated-and-open.md", _where)
    for p in proofs:
        claim(p["id"], "06-delegated-and-open.md", p["line"])
    for fid, f in flows.items():
        claim(fid, "04-design.md", f["line"])
    for eid, e in edges.items():
        claim(eid, "04-design.md", e["line"])
    for where, key, _row, _idx in state_rows:
        claim(key, "04-design.md", where)
    for where, key, _row, _idx in screen_rows:
        claim(key, "04-design.md", where)

    known = (set(live) | set(wps) | set(phases) | assumptions
             | {o for _l, o, _c in opens} | {d for _l, d, _c in delegated}
             | flow_ids | edge_ids | state_ids | screen_ids)
    index_lines = list(texts["00-index.md"])
    if index_lines and index_lines[0].strip() == "---":
        for fm_end in range(1, len(index_lines)):
            if index_lines[fm_end].strip() == "---":
                index_lines = [""] * (fm_end + 1) + index_lines[fm_end + 1:]
                break
    for token in sorted(set(re.findall(r"\b(?:R|A|O|D|P|F|ST|SC|E)\d+\b|WP-\d+(?:\.\d+)*",
                                       "\n".join(index_lines)))):
        if token not in known:
            findings.append(Finding(
                "00-index.md", token_line(index_lines, token), "INDEX_DANGLING",
                f"names {token}, which resolves in no document of this version"))

    # The changelog cites the ids it alters, and those ids must still resolve here.
    if current is not None and current == max(v for v, _p in siblings):
        root = pack_dir.parent
        for change in sorted(root.glob("CHANGELOG*.md")):
            lines = read_blank(change)
            text = "\n".join(lines)
            for token in sorted(set(re.findall(r"\bR\d+\b", text))):
                if token not in live:
                    findings.append(Finding(
                        change.name, token_line(lines, token), "CHANGELOG_DANGLING",
                        f"cites {token}, which resolves in no document of {pack_dir.name}"))
            for token in sorted(set(re.findall(r"\bWP-\d+(?:\.\d+)*\b", text))):
                if token not in wps:
                    findings.append(Finding(
                        change.name, token_line(lines, token), "CHANGELOG_DANGLING",
                        f"cites {token}, which resolves in no document of {pack_dir.name}"))
            for token in sorted(set(re.findall(r"\b(?:F|ST|SC|E)\d+\b", text))):
                if token not in (flow_ids | edge_ids | state_ids | screen_ids):
                    findings.append(Finding(
                        change.name, token_line(lines, token), "CHANGELOG_DANGLING",
                        f"cites {token}, which resolves in no document of {pack_dir.name}"))

    try:
        inside_seals = sorted(pack_dir.glob("*.sha256"))
    except OSError:
        inside_seals = []
    for inside in inside_seals:
        findings.append(Finding(
            inside.name, 0, "SEAL_INSIDE_FOLDER",
            "seals belong at the initiative root, not inside a version folder"))

    if VERSION_RE.match(pack_dir.name):
        root_dir = pack_dir.parent
        sealed_list = [(v, p) for v, p in siblings
                       if (root_dir / f"{p.name}.sha256").exists()]
        highest_sealed = sealed_list[-1] if sealed_list else None
        is_highest_sealed = bool(highest_sealed and highest_sealed[1] == pack_dir.resolve())
        fm_version = (index.get("version") or "").strip().lstrip("v")
        if fm_version != pack_dir.name[1:]:
            findings.append(Finding(
                "00-index.md", 0, "VERSION_MISMATCH",
                f"frontmatter version {index.get('version', '')!r} differs from folder {pack_dir.name}"))
        cur_version, cur_seal, cur_state = parse_current(root_dir)
        if cur_state == "missing":
            if is_highest_sealed:
                findings.append(Finding(
                    'CURRENT', 0, "CURRENT_MISSING",
                    "the highest sealed version has no CURRENT file at the initiative root"))
        elif cur_state == "unparseable":
            findings.append(Finding(
                'CURRENT', 0, "CURRENT_MISMATCH", "CURRENT does not name a version and seal digest"))
        else:
            cur_folder = root_dir / cur_version
            cur_seal_file = root_dir / f"{cur_version}.sha256"
            held = None
            if cur_seal_file.exists():
                try:
                    held = sha256(cur_seal_file)
                except OSError:
                    held = None
            if not cur_folder.is_dir() or held is None or cur_seal != held:
                findings.append(Finding(
                    'CURRENT', 0, "CURRENT_MISMATCH",
                    "CURRENT names a missing folder or a seal digest that does not hold"))
            elif is_highest_sealed and version_tuple(cur_version) < version_tuple(pack_dir.name):
                findings.append(Finding(
                    'CURRENT', 0, "STALE_CURRENT",
                    f"CURRENT names {cur_version} while this sealed folder is {pack_dir.name}"))
        if (sealed_list and not (root_dir / f"{pack_dir.name}.sha256").exists()
                and version_tuple(pack_dir.name) < version_tuple(sealed_list[-1][1].name)):
            findings.append(Finding(
                pack_dir.name, 0, "VERSION_UNSEALED",
                f"{pack_dir.name} is older than sealed {sealed_list[-1][1].name} and has no root seal"))
        if is_highest_sealed and len(sealed_list) > 1:
            prev_name = sealed_list[-2][1].name
            cur_name = sealed_list[-1][1].name
            changelog = root_dir / 'CHANGELOG.md'
            if not changelog.exists() or not any(l.strip() for l in read_blank(changelog)):
                findings.append(Finding(
                    'CHANGELOG.md', 0, "CHANGELOG_MISSING",
                    "more than one sealed version exists and the changelog is absent"))
            diff_file = root_dir / 'CHANGELOG.diff'
            diff_lines = read_blank(diff_file) if diff_file.exists() else []
            if not diff_file.exists() or not any(l.strip() for l in diff_lines):
                findings.append(Finding(
                    'CHANGELOG.diff', 0, "CHANGELOG_DIFF_MISSING",
                    "more than one sealed version exists and the diff is absent"))
            else:
                expected = changelog_diff_text(sealed_list[-2][1], sealed_list[-1][1])
                try:
                    actual = diff_file.read_text(encoding="utf-8")
                except (OSError, UnicodeDecodeError):
                    actual = ""
                def strip_one(text):
                    return text[:-1] if text.endswith("\n") else text
                if strip_one(actual) != strip_one(expected):
                    findings.append(Finding(
                        'CHANGELOG.diff', 0, "CHANGELOG_DIFF_STALE",
                        f"diff does not match the sealed {prev_name} to {cur_name} folders"))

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
        "delegated": delegated, "open": opens, "assumptions": assumptions_list,
        "pinned": pinned, "risks": risks, "proofs": proofs,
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
                           "phase": w["phase"], "acceptance": w["acceptance"],
                           "spec": w["spec"], "consumes": w["consumes"],
                           "produces": w["produces"]}
                          for w in parsed["work_packages"].values()],
        "phases": [{"id": p["id"], "outcome": p["outcome"], "exit": p["exit"],
                    "includes": p["includes"]} for p in parsed["phases"].values()],
        "risks": [{"risk": r["label"], "trigger": r["trigger"], "breaks": r["breaks"],
                   "mitigation": r["mitigation"], "owner": r["owner"], "phase": r["phase"]}
                  for r in parsed.get("risks", [])],
        "proof_of_handoff": [{"id": p["id"], "exercise": p["exercise"],
                              "passes_when": p["passes"], "owner": p["owner"]}
                             for p in parsed.get("proofs", [])],
        "provenance": {
            "roadmap": parsed["index"].get("roadmap", ""),
            "release": parsed["index"].get("release", ""),
            "roadmap_revision": parsed["index"].get("roadmap_revision", ""),
            "rules_version": parsed["index"].get("rules_version", ""),
            "source_artifacts": parsed["index"].get("source_artifacts", []),
            "id_map": parsed["index"].get("id_map", []),
        },
        "delegated": [{"id": key,
                       "status": cols.get("status", ""),
                       "superseded_by": cols.get("superseded by", ""),
                       "reopened_by": cols.get("reopened by", ""),
                       **{k: v for k, v in cols.items()
                          if k not in ("status", "superseded by", "reopened by")}}
                      for _l, key, cols in parsed.get("delegated", [])],
        "open": [{"id": key,
                  "status": cols.get("status", ""),
                  "superseded_by": cols.get("superseded by", ""),
                  "reopened_by": cols.get("reopened by", ""),
                  **{k: v for k, v in cols.items()
                     if k not in ("status", "superseded by", "reopened by")}}
                 for _l, key, cols in parsed.get("open", [])],
        "assumptions": [{"id": a["id"], "status": a.get("status", ""),
                          "superseded_by": a.get("superseded_by", ""),
                          "reopened_by": a.get("reopened_by", ""),
                          **{k: v for k, v in a.get("cols", {}).items()
                             if k not in ("status", "superseded by", "reopened by")}}
                        for a in parsed.get("assumptions", [])],
    }
    target = pack_dir / "pack.json"
    target.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return target


def _diff_lines(path):
    try:
        return path.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError):
        return []


def changelog_diff_text(prev_dir, new_dir):
    def rel_files(directory):
        try:
            return {p.relative_to(directory).as_posix()
                    for p in directory.rglob("*") if p.is_file()}
        except OSError:
            return set()
    names = sorted((rel_files(prev_dir) | rel_files(new_dir)) - {"pack.json"})
    out = []
    for rel in names:
        old = _diff_lines(prev_dir / rel)
        new = _diff_lines(new_dir / rel)
        if old == new:
            continue
        out.extend(difflib.unified_diff(
            old, new, fromfile=f"{prev_dir.name}/{rel}",
            tofile=f"{new_dir.name}/{rel}", lineterm=""))
    return "\n".join(out) + ("\n" if out else "")


def seal(pack_dir, seal_root):
    """Write the root seal and CURRENT. Entries are relative to the seal root."""
    prev_version, _prev_seal, _prev_state = parse_current(seal_root)
    prev_dir = None
    if (prev_version and prev_version != pack_dir.name
            and (seal_root / f"{prev_version}.sha256").exists()):
        candidate = seal_root / prev_version
        if candidate.is_dir():
            prev_dir = candidate
    docs = sorted(p for p in pack_dir.glob("[0-9][0-9]-*.md"))
    target = seal_root / f"{pack_dir.name}.sha256"
    lines = [f"{sha256(p)}  {pack_dir.name}/{p.name}" for p in docs]
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    current = seal_root / 'CURRENT'
    current.write_text(f"current: {pack_dir.name}\nseal: {sha256(target)}\n", encoding="utf-8")
    if prev_dir is not None:
        tmp = seal_root / "CHANGELOG.diff.tmp"
        tmp.write_text(changelog_diff_text(prev_dir, pack_dir), encoding="utf-8")
        tmp.replace(seal_root / "CHANGELOG.diff")
    return len(docs), target


MARKER_RE = re.compile(
    r"\b(pack-epic|pack-proof|pack):\s*([A-Za-z0-9._-]+)@(v?[0-9]+\.[0-9]+)"
    r"(?:\s+(?!(?:roadmap|release):)([A-Za-z0-9.-]+))?")


def marker_version(value):
    return (value or "").lstrip("v")


def load_tracker(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if isinstance(data, dict) and isinstance(data.get("issues"), list):
        return data["issues"]
    if isinstance(data, list):
        return data
    raise ValueError("tracker must be a list or an object with issues")


def tracker_markers(issues):
    out = []
    for issue in issues:
        if not isinstance(issue, dict):
            continue
        body = str(issue.get("body", ""))
        found = list(MARKER_RE.finditer(body))
        malformed = (str(issue.get("state", "")) == "open"
                     and re.search(r"pack(?:-epic|-proof)?:", body) is not None
                     and not found)
        for m in found:
            out.append({"issue": issue.get("number"), "state": str(issue.get("state", "")),
                        "kind": m.group(1), "slug": m.group(2),
                        "version": m.group(3), "target": m.group(4)})
        if malformed:
            out.append({"issue": issue.get("number"), "state": str(issue.get("state", "")),
                        "kind": "malformed", "slug": None, "version": None, "target": None})
    return out


def roadmap_header(lines):
    out = {}
    for line in lines:
        if line.startswith("## "):
            break
        m = re.match(r"^([a-zA-Z_]+):\s*(.+?)\s*$", line)
        if m:
            out[m.group(1).lower()] = m.group(2).strip()
    return out


def find_roadmap(root, slug):
    for base in [root] + list(root.parents):
        cand = base / "docs" / "roadmap" / slug
        if cand.is_dir() and (cand / "ROADMAP.md").is_file():
            return cand
    return None


def fit_report_for(wps):
    report = []
    findings = []
    for wid, w in wps.items():
        counts = {}
        for key in ("produces", "acceptance", "owner", "spec"):
            raw = (w.get(key) or "").strip()
            if not raw or raw.lower() in NO_VALUE:
                counts[key] = 0
            else:
                counts[key] = len([x for x in raw.split(";") if x.strip()])
        oversize = any(v > 1 for v in counts.values())
        reason = f"too big for one spec: {wid} needs slicing" if oversize else None
        report.append({"id": wid, "wp": wid, "counts": counts,
                       "fit": "fail" if oversize else "pass", "park_reason": reason})
        if oversize:
            findings.append(Finding(
                "05-phases-wbs.md", w.get("line", 0), "WP_OVERSIZE",
                f"{wid} holds more than one item in a fit cell and needs slicing"))
    return report, findings


def run_handoff(root, tracker_path, rules_version_arg):
    findings = []
    cur_version, cur_seal, cur_state = parse_current(root)
    folder = None
    status = ""
    index = {}
    if cur_state == "missing":
        findings.append(Finding('CURRENT', 0, "CURRENT_MISSING", "no CURRENT file at the initiative root"))
    elif cur_state == "unparseable":
        findings.append(Finding('CURRENT', 0, "CURRENT_MISMATCH", "CURRENT does not name a version and seal digest"))
    else:
        folder = root / cur_version
        seal_file = root / f"{cur_version}.sha256"
        sealed_versions = [p.name for p in sorted(root.glob("v*"))
                           if p.is_dir() and VERSION_RE.match(p.name)
                           and (root / f"{p.name}.sha256").exists()]
        if any(version_tuple(n) > version_tuple(cur_version) for n in sealed_versions):
            findings.append(Finding('CURRENT', 0, "STALE_CURRENT", f"CURRENT names {cur_version} but a newer version is sealed"))
        if not folder.is_dir():
            findings.append(Finding('CURRENT', 0, "CURRENT_MISMATCH", f"CURRENT names missing folder {cur_version}"))
            folder = None
        else:
            held = None
            if seal_file.exists():
                try:
                    held = sha256(seal_file)
                except OSError:
                    held = None
            if held is None or cur_seal != held:
                findings.append(Finding('CURRENT', 0, "CURRENT_MISMATCH", "CURRENT seal digest does not match the root seal"))
    parsed = {"work_packages": {}, "phases": {}, "index": {}}
    if folder is not None and folder.is_dir():
        check_findings, parsed = check(folder)
        handled = {"CURRENT_MISSING", "CURRENT_MISMATCH", "STALE_CURRENT", "VERSION_UNSEALED"}
        check_findings = [f for f in check_findings if f.code not in handled]
        findings = check_findings + findings
        index = parsed.get("index", {})
        status = (index.get("status") or "").lower()
        seal_file = root / f"{cur_version}.sha256"
        has_seal = seal_file.exists()
        if not has_seal:
            findings.append(Finding('00-index.md', 0, "VERSION_UNSEALED", f"{cur_version} has no root seal"))
        if status != "handed-off" or not has_seal:
            findings.append(Finding('00-index.md', 0, "HANDOFF_NOT_SEALED", "handoff needs handed-off status and a root seal"))
        if not index.get("id_map"):
            findings.append(Finding('00-index.md', 0, "PROVENANCE_MISSING", "missing frontmatter field id_map"))
        arts = index.get("source_artifacts")
        if isinstance(arts, list):
            for entry in arts:
                if not isinstance(entry, dict) or not entry.get("path") or not entry.get("sha256"):
                    continue
                target = root / entry["path"]
                held = None
                if target.is_file():
                    try:
                        held = sha256(target)
                    except OSError:
                        held = None
                if held is None or held.lower() != str(entry["sha256"]).lower():
                    findings.append(Finding('00-index.md', 0, "PROVENANCE_MISMATCH", f"source artifact {entry['path']} is missing or its hash differs"))
        slug = (index.get("roadmap") or "").strip()
        if slug and slug != "none":
            road_dir = find_roadmap(root, slug)
            if road_dir is None:
                findings.append(Finding('00-index.md', 0, "PROVENANCE_MISMATCH", f"roadmap {slug} was not found"))
            else:
                road_lines = read_blank(road_dir / "ROADMAP.md")
                header = roadmap_header(road_lines)
                if header.get("slug") != slug:
                    findings.append(Finding('00-index.md', 0, "PROVENANCE_MISMATCH", "roadmap slug differs from the pack header"))
                if str(header.get("revision", "")).strip() != str(index.get("roadmap_revision", "")).strip():
                    findings.append(Finding('00-index.md', 0, "PROVENANCE_MISMATCH", "roadmap revision differs from the pack header"))
                release = (index.get("release") or "").strip()
                road_text = "\n".join(road_lines)
                if release and release != "none" and not re.search(r"^\s*#.*\b" + re.escape(release) + r"\b", road_text, re.M):
                    findings.append(Finding('00-index.md', 0, "PROVENANCE_MISMATCH", f"release {release} has no heading in the roadmap"))
                corpus = []
                for md in sorted(road_dir.glob("*.md")):
                    corpus.extend(read_blank(md))
                corpus_text = "\n".join(corpus)
                id_map = index.get("id_map")
                if isinstance(id_map, list):
                    for entry in id_map:
                        if not isinstance(entry, dict):
                            continue
                        token = entry.get("source")
                        if token and token != "new" and token not in corpus_text:
                            findings.append(Finding('00-index.md', 0, "PROVENANCE_MISMATCH", f"id_map source {token} is absent from the roadmap"))
        if rules_version_arg is not None:
            pack_rules = index.get("rules_version")
            if not pack_rules:
                findings.append(Finding('00-index.md', 0, "SEALED_UNDER_OLD_RULES", "pack records no rules version"))
            elif str(pack_rules) != str(rules_version_arg):
                findings.append(Finding('00-index.md', 0, "SEALED_UNDER_OLD_RULES", "pack was sealed under older rules"))
                findings.append(Finding('00-index.md', 0, "RULE_VERSION_MISMATCH", f"rules_version {pack_rules} differs from {rules_version_arg}"))
    fit_report, fit_findings = fit_report_for(parsed.get("work_packages", {}))
    findings.extend(fit_findings)
    actions = []
    slug_pack = (index.get("pack") or "").strip()
    current_norm = marker_version(cur_version)
    if tracker_path is not None:
        try:
            issues = load_tracker(tracker_path)
        except (OSError, ValueError) as exc:
            print(f"validate_pack: cannot read tracker: {exc}", file=sys.stderr)
            return 2
        markers = tracker_markers(issues)
        for m in markers:
            if m["kind"] == "malformed":
                findings.append(Finding(str(tracker_path), 0, "TRACKER_AMBIGUOUS_OPEN", f"open issue #{m['issue']} carries a pack marker with no slug and version"))
            elif m["slug"] == slug_pack and m["state"] == "open" and marker_version(m["version"]) != current_norm:
                findings.append(Finding(str(tracker_path), 0, "TRACKER_OLD_VERSION_OPEN", f"open issue #{m['issue']} is for {m['slug']}@{m['version']} while CURRENT is {cur_version}"))
        own = [m for m in markers if m["slug"] == slug_pack]
        open_epics = [m for m in own if m["kind"] == "pack-epic" and m["state"] == "open" and marker_version(m["version"]) == current_norm]
        closed_epics = [m for m in own if m["kind"] == "pack-epic" and m["state"] != "open" and marker_version(m["version"]) == current_norm]
        old_epics = [m for m in own if m["kind"] == "pack-epic" and m["state"] == "open" and marker_version(m["version"]) != current_norm]
        if len(open_epics) > 1:
            findings.append(Finding(str(tracker_path), 0, "TRACKER_AMBIGUOUS_OPEN", "more than one open epic for the current version"))
            actions.append("stop")
        elif old_epics:
            actions.append("stop")
        elif len(open_epics) == 1:
            actions.append(f"adopt-epic #{open_epics[0]['issue']}")
        elif closed_epics:
            actions.append("report-closed-epic")
        else:
            actions.append("create-epic")
        for wid in parsed.get("work_packages", {}):
            mine = [m for m in own if m["kind"] == "pack" and m["target"] == wid]
            open_cur = [m for m in mine if m["state"] == "open" and marker_version(m["version"]) == current_norm]
            open_old = [m for m in mine if m["state"] == "open" and marker_version(m["version"]) != current_norm]
            closed_cur = [m for m in mine if m["state"] != "open" and marker_version(m["version"]) == current_norm]
            if len(open_cur) > 1:
                findings.append(Finding(str(tracker_path), 0, "TRACKER_AMBIGUOUS_OPEN", f"more than one open story for {wid}"))
                actions.append("stop")
            elif open_old:
                actions.append("stop")
            elif len(open_cur) == 1:
                actions.append(f"adopt-story {wid} #{open_cur[0]['issue']}")
            elif closed_cur:
                actions.append(f"report-closed-story {wid}")
            else:
                actions.append(f"create-story {wid}")
        for pid in parsed.get("phases", {}):
            proofs = [m for m in own if m["kind"] == "pack-proof" and m["target"] == pid and marker_version(m["version"]) == current_norm]
            if not proofs:
                actions.append(f"create-proof {pid}")
    else:
        actions.append("create-epic")
        for wid in parsed.get("work_packages", {}):
            actions.append(f"create-story {wid}")
        for pid in parsed.get("phases", {}):
            actions.append(f"create-proof {pid}")
    for f in findings:
        print(f)
    print("fit_report: " + json.dumps({"work_packages": fit_report}, sort_keys=True))
    print("handoff_report: " + json.dumps({"version": cur_version, "status": status, "actions": actions}, sort_keys=True))
    if findings and "--quiet" not in sys.argv:
        print(f"\n{len(findings)} finding(s). The pack is not handoff-ready.", file=sys.stderr)
    return 1 if findings else 0


def discover_initiatives(project_root):
    found = {}
    def has_packish(d):
        if (d / 'CURRENT').exists():
            return True
        try:
            return any(p.is_dir() and VERSION_RE.match(p.name) for p in d.iterdir())
        except OSError:
            return False
    bases = []
    plan_base = project_root / "docs" / "plan"
    if plan_base.is_dir():
        bases.append(plan_base)
    bases.append(project_root)
    for base in bases:
        try:
            children = sorted(base.iterdir())
        except OSError:
            continue
        for child in children:
            if child.is_dir() and has_packish(child):
                found[child.resolve()] = child
    return [found[k] for k in sorted(found)]


def run_resume(project_root, tracker_path):
    findings = []
    initiatives = discover_initiatives(project_root)
    if len(initiatives) > 1:
        findings.append(Finding(str(project_root), 0, "MULTIPLE_INITIATIVES", "more than one pack initiative was found"))
        for f in findings:
            print(f)
        print("next_action: stop")
        return 1
    if not initiatives:
        findings.append(Finding(str(project_root), 0, "NO_INITIATIVE", "no pack initiative was found"))
        for f in findings:
            print(f)
        print("next_action: stop")
        return 1
    ini = initiatives[0]
    cur_version, _cur_seal, cur_state = parse_current(ini)
    if cur_state == "missing":
        findings.append(Finding('CURRENT', 0, "CURRENT_MISSING", "no CURRENT file at the initiative root"))
    version_folders = []
    try:
        version_folders = [p for p in sorted(ini.iterdir()) if p.is_dir() and VERSION_RE.match(p.name)]
    except OSError:
        version_folders = []
    sealed_names = {p.name for p in version_folders if (ini / f"{p.name}.sha256").exists()}
    draft_versions = [p.name for p in version_folders if p.name not in sealed_names]
    for name in draft_versions:
        findings.append(Finding(name, 0, "UNSEALED_DRAFT_VERSION", f"{name} has no root seal"))
    status = ""
    status_folder = None
    if cur_version and (ini / cur_version).is_dir():
        status_folder = ini / cur_version
    elif sealed_names:
        status_folder = ini / sorted(sealed_names, key=version_tuple)[-1]
    elif version_folders:
        status_folder = version_folders[-1]
    if status_folder is not None:
        status = (frontmatter(read_blank(status_folder / "00-index.md")).get("status") or "").lower()
    if tracker_path is not None:
        try:
            issues = load_tracker(tracker_path)
        except (OSError, ValueError) as exc:
            print(f"validate_pack: cannot read tracker: {exc}", file=sys.stderr)
            return 2
        markers = tracker_markers(issues)
        open_epics = [m for m in markers if m["kind"] == "pack-epic" and m["state"] == "open"]
        print("tracker_open_epics: " + json.dumps([m["issue"] for m in open_epics]))
        if cur_version:
            for m in open_epics:
                if marker_version(m["version"]) != marker_version(cur_version):
                    findings.append(Finding(str(tracker_path), 0, "TRACKER_OLD_VERSION_OPEN", f"open epic #{m['issue']} is for {m['version']} while CURRENT is {cur_version}"))
    for f in findings:
        print(f)
    sealed_current = bool(cur_version and cur_version in sealed_names)
    if status == "handed-off" and sealed_current and not findings:
        print("next_action: pack-to-issues")
    elif status in ("draft", "ready") or draft_versions:
        print("next_action: master-plan Phase 5/6")
    else:
        print("next_action: stop")
    return 1 if findings else 0


def main(argv):
    rest = argv[1:]
    value_flags = {"--seal-root", "--tracker", "--rules-version", "--resume"}
    values = {}
    flags = set()
    args = []
    i = 0
    while i < len(rest):
        token = rest[i]
        if token in value_flags:
            if i + 1 < len(rest) and not rest[i + 1].startswith("--"):
                values[token] = rest[i + 1]
                i += 2
            else:
                values[token] = None
                flags.add(token)
                i += 1
            continue
        if token.startswith("--"):
            flags.add(token)
        else:
            args.append(token)
        i += 1

    if "--resume" in values:
        if values["--resume"] is None:
            print("usage: validate_pack.py --resume <project-root> [--tracker <file>]")
            return 2
        project_root = Path(values["--resume"])
        if not project_root.is_dir():
            print(f"validate_pack: not a directory: {project_root}")
            return 2
        return run_resume(project_root, values.get("--tracker"))

    if not args:
        print("usage: validate_pack.py <pack-dir> [--emit] [--seal] "
              "[--seal-root <initiative-root>] [--quiet]")
        return 2

    pack_dir = Path(args[0])
    if not pack_dir.is_dir():
        print(f"validate_pack: not a directory: {pack_dir}")
        return 2

    if "--handoff" in flags:
        return run_handoff(pack_dir, values.get("--tracker"), values.get("--rules-version"))

    seal_mode = "--seal" in flags
    findings, parsed = check(pack_dir)
    if seal_mode:
        lifecycle_only = {"CURRENT_MISSING", "CURRENT_MISMATCH", "STALE_CURRENT",
                          "CHANGELOG_MISSING", "CHANGELOG_DIFF_MISSING", "CHANGELOG_DIFF_STALE"}
        findings = [f for f in findings if f.code not in lifecycle_only]
    for f in findings:
        print(f)

    if "--force" in flags:
        print(Finding(pack_dir.name, 0, "FORCE_REJECTED", "sealing never overrides findings"))
        if "--quiet" not in flags:
            print("\n1 finding(s). The pack is not handoff-ready.", file=sys.stderr)
        return 1

    if seal_mode and any(f.code in {"SEAL_STALE", "SEAL_MISMATCH"} for f in findings):
        print(f"\nFROZEN: {pack_dir} is sealed and its contents changed.", file=sys.stderr)
        print("Open the next version folder; never re-seal an edit of a sealed one.",
              file=sys.stderr)
        return 3

    if seal_mode:
        seal_root_value = values.get("--seal-root")
        if seal_root_value is None:
            print(Finding(pack_dir.name, 0, "SEAL_ROOT_REQUIRED",
                          "--seal needs --seal-root <initiative-root>"))
            return 1
        seal_root = Path(seal_root_value).resolve()
        if seal_root != pack_dir.resolve().parent:
            print(Finding(pack_dir.name, 0, "SEAL_MISMATCH",
                          "--seal-root must be the folder beside this version folder"))
            return 1
        if findings:
            extra = Finding(pack_dir.name, 0, "SEALED_WITH_FINDINGS",
                            "sealing was refused while findings stand")
            print(extra)
            if "--quiet" not in flags:
                print(f"\n{len(findings) + 1} finding(s). The pack is not handoff-ready.", file=sys.stderr)
            print("refusing to seal with findings", file=sys.stderr)
            return 1
        n, target = seal(pack_dir, seal_root)
        print(f"sealed {n} document(s) -> {target}")
        if "--emit" in flags:
            print(f"wrote {emit(pack_dir, parsed)}")
        return 0

    if findings:
        if "--quiet" not in flags:
            print(f"\n{len(findings)} finding(s). The pack is not handoff-ready.", file=sys.stderr)
        if "--emit" not in flags:
            return 1

    if "--emit" in flags:
        print(f"wrote {emit(pack_dir, parsed)}")

    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
