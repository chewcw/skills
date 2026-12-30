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
    exist here, and a requirement that becomes W must say why. The changelog at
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
SEAL_NAME = "SEAL.sha256"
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
        reqs, nfr = parse_requirements(read(directory / "02-requirements.md"))
        wps = parse_work_packages(read(directory / "05-phases-wbs.md"))
        design = read(directory / "04-design.md")
    except FileNotFoundError:
        return {}, {}, {}, {}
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
    index_lines = texts["00-index.md"]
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
            lines = read(change)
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
        "risks": risks, "proofs": proofs,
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
