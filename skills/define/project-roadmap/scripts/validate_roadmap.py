#!/usr/bin/env python3
"""Gate for a roadmap folder.

Reads one folder and reports structural and referential defects. It never judges
meaning: a clean run means the documents agree with each other and with the
skill's shape, not that the roadmap is good or approved.

    python3 validate_roadmap.py <roadmap-dir>/<slug>

Exit 0 clean, 1 findings, 2 usage or missing folder.
Stdlib only. Reads the folder it is given and nothing above it.
"""

import hashlib
import json
import os
import re
import shutil
import sys
import tempfile
from pathlib import Path

DOCS = ("PROJECT.md", "REQUIREMENTS.md", "ROADMAP.md", "DECISIONS.md")

ID_TOKEN = re.compile(r"\b(?:RQ|REL|N|C|F|A|O|D)-\d+\b")
ID_ISH = re.compile(r"\b[A-Za-z]{1,4}-\d+\b")
RANGE = re.compile(r"\b(RQ|N|C|F)-(\d+)\s+to\s+\1-(\d+)\b")
RQ = re.compile(r"^RQ-\d{2}$")
CAP = re.compile(r"^C-\d{2}$")
FDN = re.compile(r"^F-\d{2}$")
CANONICAL = re.compile(r"^(?:RQ|N|C|F)-\d{2}$|^(?:REL|A|O|D)-\d+$")

# Section titles a document must carry. A title matches on prefix or containment,
# so a real run may name them slightly differently.
REQUIRED = {
    "PROJECT.md": {
        "vision": ("vision",),
        "users": ("users", "who uses"),
        "in scope": ("in scope",),
        "out of scope": ("out of scope",),
        "success": ("success",),
        "never": ("never", "refusal"),
        "binding constraints": ("binding constraint",),
        "assumptions": ("assumption",),
        "open questions": ("open question",),
    },
    "REQUIREMENTS.md": {
        "functional": ("functional", "requirements"),
        "non-functional": ("non-functional", "nonfunctional", "nfr"),
        "capability map": ("capability map", "capabilities"),
    },
    "ROADMAP.md": {
        "sequence rationale": ("sequence rationale", "sequence"),
        "changelog": ("changelog",),
    },
    "DECISIONS.md": {
        "deferred": ("deferred",),
        "settled": ("settled",),
    },
}

# Columns a named table must carry.
COLUMNS = {
    "assumptions": ("id", "assumption", "owner", "confirm", "status", "superseded by", "reopened by"),
    "open questions": ("id", "question", "owner", "by", "status", "superseded by", "reopened by"),
    "functional": ("id", "requirement", "acceptance", "source"),
    "non-functional": ("id", "target", "value"),
    "capability map": ("id", "capability", "makes possible", "requirements"),
    "foundations": ("id", "foundation", "unblocks", "home"),
    "deferred": ("id", "decision", "owner", "settle", "constraint", "status", "superseded by", "reopened by"),
    "settled": ("id", "decision", "date", "source", "status", "superseded by", "reopened by"),
}

# Sizing and stack detail belongs to later planning, not to a roadmap.
# The first three patterns come from the master-plan pack gate.
# Names only in places where a plain word carries no sizing meaning.
SIZING_HEADER = re.compile(
    r"\b(?:estimate[sd]?|effort|sizing|dev[- ]?days?|man[- ]?days?|"
    r"person[- ]?days?|story[- ]?points?|man[- ]?months?|person[- ]?months?|"
    r"headcount|staffing|ftes?)\b", re.I)
SIZING_TEXT = re.compile(
    r"\b(?:dev|developer|engineer|engineering|man|person)[- ]?(?:days?|weeks?|hours?)\b"
    r"|\b(?:story|function)[- ]?points?\b"
    r"|\b(?:man|person)[- ]?months?\b"
    r"|\bFTEs?\b", re.I)
SIZING_HEADING = re.compile(
    r"\b(?:estimat\w*|effort|sizing|day[- ]rate|dev[- ]days?|man[- ]days?|"
    r"person[- ]days?|story[- ]points?)\b", re.I)
MONTH_NAMES = ("January|February|March|April|May|June|July|August|September|October|November|December")
DATE_AS_SIZE = re.compile(
    rf"\b(?:{MONTH_NAMES})\s+(?:\d{{4}}|\d{{1,2}},?\s+\d{{4}})\b"
    rf"|\b(?:\d{{1,2}}\s+)?(?:{MONTH_NAMES})\s+\d{{4}}\b"
    r"|\bQ[1-4]\s*(?:19|20)\d{2}\b|\bdeadline\b", re.I)
COST_TEXT = re.compile(
    r"\$\s*\d|\b(?:USD|EUR|GBP|dollars?|budget|costs?|pricing|price|fees?)\b"
    r"|\b\d+(?:\.\d+)?\s*[kKmM]\b", re.I)
HEADCOUNT_TEXT = re.compile(
    r"\bheadcount\b|\b(?:hire|hiring|staffing|roster|team\s+of)\b"
    r"|\b\d+\s+(?:engineers?|developers?|people|staff|heads?)\b", re.I)
NUMERIC_DURATION = re.compile(
    r"\b\d+(?:\.\d+)?\s*(?:weeks?|months?|sprints?|dev[- ]?days?|man[- ]?days?|person[- ]?days?|story[- ]?points?)\b", re.I)
TECH_TERMS = [
    "PostgreSQL", "Postgres", "MySQL", "MongoDB", "SQL Server", "Oracle", "Redis",
    "Kafka", "React", "Vue", "Angular", "TypeScript", "JavaScript", "Node.js",
    "Java", "Spring", "Python", "Django", "Flask", "Rust", "Kotlin", "Swift",
    "Kubernetes", "Docker", "Terraform", "Ansible", "AWS", "Azure", "GCP",
    "Google Cloud", "GraphQL", "REST", "microservice", "microservices",
]
STACK_TEXT = re.compile(
    r"(?<![A-Za-z0-9])(?:" + "|".join(re.escape(term) for term in TECH_TERMS) + r")(?![A-Za-z0-9])", re.I)
ESTIMATE_IN_ROADMAP_RE = re.compile(
    "|".join([
        f"(?:{SIZING_HEADER.pattern})",
        f"(?:{SIZING_TEXT.pattern})",
        f"(?:{SIZING_HEADING.pattern})",
        f"(?:{DATE_AS_SIZE.pattern})",
        f"(?:{COST_TEXT.pattern})",
        f"(?:{HEADCOUNT_TEXT.pattern})",
        f"(?:{NUMERIC_DURATION.pattern})",
        f"(?:{STACK_TEXT.pattern})",
    ]), re.I)
TERMINAL_STATUS = {"superseded", "resolved", "closed", "dropped", "answered", "confirmed"}
SUPERSESSION_KINDS = ("assumptions", "open questions", "deferred", "settled")
ACTIVE_KINDS = ("assumptions", "open questions", "deferred")

REL_LABELS = ("objective", "delivers", "depends on", "exit criteria",
              "not in this release")
APPENDS = ("as built", "disposition")
REL_HEADING = re.compile(r"^##\s+REL-(\d+)\b")
SECTION = re.compile(r"^##\s+(?!#)(.*)$")
ID_HEADING = re.compile(r"^#{2,3}\s+(?:RQ|REL|N|C|F|A|O|D)-\d+\b")
TABLE_SEP = re.compile(r"^\|[\s:|-]+\|?\s*$")
LABEL = re.compile(r"^\*\*(.+?)\*\*\s*(.*)$")
LABEL_ANY = re.compile(r"\*\*(.+?)\*\*")
LABEL_NAMES = frozenset(REL_LABELS + APPENDS)
SNAPSHOT = re.compile(r"^rev-(\d+)\.md$")
RELEASE_N = re.compile(r"REL-(\d+)")
RELEASE_PHRASE = re.compile(
    r"\b(?:from|in|by|after|before|since|until)\s+(?:release|REL)-?\s*\d+\b", re.I)


class Finding:
    def __init__(self, doc, line, code, message):
        self.doc, self.line, self.code, self.message = doc, line, code, message

    def __str__(self):
        return f"{self.doc}:{self.line}: {self.code} {self.message}"


# ---------------------------------------------------------------- reading

def read(path):
    try:
        return path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return []


def sections(lines):
    """[(title, lo, hi)] per `## ` heading; lo is the first body line."""
    out, cur = [], None
    for i, text in enumerate(lines):
        m = SECTION.match(text)
        if m:
            if cur:
                out.append((cur[0], cur[1], i))
            cur = (m.group(1).strip(), i + 1)
    if cur:
        out.append((cur[0], cur[1], len(lines)))
    return out


def split_row(text):
    body = text.strip()
    if body.startswith("|"):
        body = body[1:]
    if body.endswith("|"):
        body = body[:-1]
    return [c.strip() for c in body.split("|")]


def tables_in(lines, lo, hi):
    """Every table in [lo, hi) as (header_line_no, headers, [(line_no, cells)])."""
    i = lo
    while i < hi - 1:
        if lines[i].lstrip().startswith("|") and TABLE_SEP.match(lines[i + 1].strip()):
            headers = split_row(lines[i])
            rows, j = [], i + 2
            while j < hi and lines[j].lstrip().startswith("|"):
                rows.append((j + 1, split_row(lines[j])))
                j += 1
            yield i + 1, headers, rows
            i = j
        else:
            i += 1


def table_at(lines, lo, hi):
    """First table in [lo, hi) as (header_line_no, headers, [(line_no, cells)])."""
    for got in tables_in(lines, lo, hi):
        return got
    return None


def header_value(lines, key):
    for text in lines[:15]:
        m = re.match(rf"^{key}:\s*(.+)$", text.strip())
        if m:
            return m.group(1).strip()
    return None


def title_matches(title, names):
    low = title.lower()
    return any(low.startswith(n) or n in low for n in names)


def section_kind(title):
    """The COLUMNS key this section is, longest match first."""
    low = title.lower()
    if "non-functional" in low or "nonfunctional" in low:
        return "non-functional"
    if "requirement" in low:
        return "functional"
    for key in sorted(COLUMNS, key=len, reverse=True):
        if key in low:
            return key
    return None


def ids_in(text):
    """Every id in prose, with `X-03 to X-06` read as four ids."""
    out = set(ID_TOKEN.findall(text))
    for prefix, first, last in RANGE.findall(text):
        lo, hi = int(first), int(last)
        if lo <= hi:
            out.update(f"{prefix}-{n:02d}" for n in range(lo, hi + 1))
    return out


def column_index(headers, name):
    for i, h in enumerate(headers):
        if name in h.lower():
            return i
    return None


# ---------------------------------------------------------------- shape

def check_files(folder, findings):
    for p in sorted(folder.iterdir()):
        if p.name.startswith("."):
            continue
        if p.is_file() and p.name in DOCS:
            continue
        if p.is_dir() and p.name == "history":
            continue
        findings.append(Finding(
            p.name, 0, "UNEXPECTED_FILE",
            "the folder is the four documents plus history/; move this out of "
            "the roadmap folder, or delete it"))


def check_docs(folder, findings):
    present = {}
    for name in DOCS:
        path = folder / name
        if not path.is_file():
            findings.append(Finding(name, 0, "MISSING_DOC", f"{name} is absent"))
        else:
            present[name] = read(path)
    return present


def check_sections(doc, lines, findings):
    secs = sections(lines)
    for required, names in REQUIRED.get(doc, {}).items():
        if not any(title_matches(t, names) for t, _, _ in secs):
            findings.append(Finding(
                doc, 0, "SECTION_MISSING", f"no `## {required.title()}` section"))

    allowed = set()
    for names in REQUIRED.get(doc, {}).values():
        allowed.update(names)
    if doc == "ROADMAP.md":
        allowed.update({"foundation", "parallel track", "strictly linear",
                        "sequence"})
    elif doc != "DECISIONS.md":
        return secs
    if doc == "DECISIONS.md":
        allowed.update({"resolved", "history"})
    for title, _, _ in secs:
        low = title.lower()
        if low.endswith("(extension)") or REL_HEADING.match(f"## {title}"):
            continue
        if any(a in low for a in allowed):
            continue
        findings.append(Finding(
            doc, 0, "SECTION_UNEXPECTED",
            f"`## {title}` is not a section this skill defines; move it out, or "
            "end the heading with `(extension)` to keep it deliberately"))
    return secs


def check_columns(doc, secs, lines, findings):
    for title, lo, hi in secs:
        kind = section_kind(title)
        if not kind:
            continue
        got = table_at(lines, lo, hi)
        if not got:
            continue
        _, headers, _ = got
        for col in COLUMNS[kind]:
            if column_index(headers, col) is None:
                findings.append(Finding(
                    doc, lo, "MISSING_COLUMN",
                    f"`## {title}` has no `{col.title()}` column"))


def check_rows(doc, secs, lines, findings):
    for title, lo, hi in secs:
        got = table_at(lines, lo, hi)
        if not got:
            continue
        head_no, headers, rows = got
        want = len(headers)
        for line_no, cells in rows:
            raw = lines[line_no - 1]
            if "||" in raw.strip().strip("|"):
                findings.append(Finding(
                    doc, line_no, "TABLE_ROW_ARITY",
                    "`||` merges two rows into one; split them onto separate lines"))
            elif len(cells) != want:
                findings.append(Finding(
                    doc, line_no, "TABLE_ROW_ARITY",
                    f"{len(cells)} cells under {want} headers; the row will not "
                    "render"))


def check_headings(doc, lines, findings):
    last = None
    for i, text in enumerate(lines):
        if not ID_HEADING.match(text):
            continue
        m = ID_TOKEN.search(text)
        if not m:
            continue
        prefix, num = m.group(0).split("-")[0], int(m.group(0).split("-")[1])
        if last and last[0] == prefix and num < last[1]:
            findings.append(Finding(
                doc, i + 1, "HEADING_ORDER",
                f"{m.group(0)} appears after {prefix}-{last[1]}; sections read in "
                "id order"))
        last = (prefix, num)


def check_ids(doc, secs, lines, findings, known):
    seen = {}
    for title, lo, hi in secs:
        if section_kind(title) not in known:
            continue
        for _, headers, rows in tables_in(lines, lo, hi):
            if not headers or headers[0].lower() not in ("id", "—", "-"):
                continue
            for line_no, cells in rows:
                if not cells:
                    continue
                cell = cells[0]
                for token in ID_ISH.findall(cell):
                    if not CANONICAL.match(token):
                        findings.append(Finding(
                            doc, line_no, "BAD_ID",
                            f"`{token}` is not a canonical id; a family token is "
                            "zero-padded, like `RQ-01`"))
                if CANONICAL.match(cell):
                    if cell in seen:
                        if cell[0] not in "DOA":
                            findings.append(Finding(
                                doc, line_no, "DUPLICATE_ID",
                                f"{cell} also at line {seen[cell]}"))
                    else:
                        seen[cell] = line_no
    return seen


def check_gaps(doc, ids, folder, findings):
    by_prefix = {}
    for token in ids:
        prefix, num = token.split("-")
        by_prefix.setdefault(prefix, set()).add(int(num))
    corpus = " ".join(" ".join(read(p)) for p in sorted(folder.glob("*.md")))
    for prefix, nums in by_prefix.items():
        if prefix == "REL" or not nums:
            continue
        for n in range(1, max(nums) + 1):
            if n in nums:
                continue
            token = f"{prefix}-{n:02d}"
            if token in corpus:
                continue
            findings.append(Finding(
                doc, 0, "ID_GAP",
                f"{token} is missing from the run of ids and is named nowhere; "
                "annotate why it was withdrawn, or renumber"))


# ---------------------------------------------------------------- roadmap

def rel_blocks(lines):
    """{n: {'line', 'labels', 'stacked', 'raw'}} for every `## REL-<n>` block."""
    out = {}
    for title, lo, hi in sections(lines):
        m = REL_HEADING.match(f"## {title}")
        if not m:
            continue
        n = int(m.group(1))
        labels, stacked, cur = {}, {}, None
        for i in range(lo, hi):
            text = lines[i]
            marks = [(a.start(), a.end(), a.group(1).strip().lower())
                     for a in LABEL_ANY.finditer(text)]
            marks = [a for a in marks if a[2] in LABEL_NAMES]
            if not marks:
                if cur:
                    labels[cur][-1] += " " + text
                continue
            head = text[:marks[0][0]]
            if cur and head.strip():
                labels[cur][-1] += " " + head
            for k, (_, end, name) in enumerate(marks):
                stop = marks[k + 1][0] if k + 1 < len(marks) else len(text)
                chunk = text[end:stop].strip()
                cur = name
                labels.setdefault(name, []).append(chunk)
                if name in APPENDS:
                    stacked.setdefault(name, []).append(chunk)
        out[n] = {
            "line": lo,
            "labels": {k: " ".join(v).strip() for k, v in labels.items()},
            "stacked": {k: [x.strip() for x in v] for k, v in stacked.items()},
            "raw": lines[lo - 1:hi],
        }
    return out


def check_rel_blocks(blocks, findings):
    for n, b in blocks.items():
        for label in REL_LABELS:
            if not b["labels"].get(label, "").strip():
                findings.append(Finding(
                    "ROADMAP.md", b["line"], "REL_NO_FIELD",
                    f"REL-{n} has no `**{label.title()}**` line"))


def check_leakage(project_lines, findings):
    for title, lo, hi in sections(project_lines):
        low = title.lower()
        if "constraint" in low:
            continue
        for i in range(lo, hi):
            if project_lines[i].lstrip().startswith("|"):
                continue
            if RELEASE_PHRASE.search(project_lines[i]):
                findings.append(Finding(
                    "PROJECT.md", i + 1, "RELEASE_PLAN_IN_PROJECT",
                    "release timing belongs in ROADMAP.md; PROJECT.md never "
                    "holds a release plan"))
    for title, lo, hi in sections(project_lines):
        got = table_at(project_lines, lo, hi)
        if not got:
            continue
        head_no, headers, _ = got
        for h in headers:
            if "release" in h.lower() or h.strip().lower() == "rel":
                findings.append(Finding(
                    "PROJECT.md", head_no, "RELEASE_PLAN_IN_PROJECT",
                    f"the `{h}` column turns this table into a release plan; "
                    "release placement lives in ROADMAP.md"))


def check_pack_leakage(docs, findings):
    for name in DOCS:
        lines = docs.get(name)
        if not lines:
            continue
        for i, text in enumerate(lines):
            if TABLE_SEP.match(text.strip()):
                continue
            hit = ESTIMATE_IN_ROADMAP_RE.search(text)
            if hit:
                findings.append(Finding(
                    name, i + 1, "ESTIMATE_IN_ROADMAP",
                    f"sizing or stack detail belongs in later planning. Found `{hit.group(0)}`"))


def check_supersession(docs, findings):
    collected = []
    defined = set()
    for name in DOCS:
        lines = docs.get(name)
        if not lines:
            continue
        for title, lo, hi in sections(lines):
            low = title.lower()
            kind = section_kind(title)
            in_archive = name == "DECISIONS.md" and ("resolved" in low or "history" in low)
            if kind not in SUPERSESSION_KINDS and not in_archive:
                continue
            active = kind in ACTIVE_KINDS and "resolved" not in low and "history" not in low
            for _, headers, rows in tables_in(lines, lo, hi):
                id_idx = column_index(headers, "id")
                if id_idx is None:
                    continue
                status_idx = column_index(headers, "status")
                sup_idx = column_index(headers, "superseded by")
                reo_idx = column_index(headers, "reopened by")
                for line_no, cells in rows:
                    if id_idx >= len(cells):
                        continue
                    rid = cells[id_idx].strip()
                    if not re.fullmatch(r"[DOA]-\d+", rid):
                        continue
                    collected.append((name, line_no, rid, active, cells, status_idx, sup_idx, reo_idx))
                    defined.add(rid)
    seen = {}
    for doc, line_no, rid, active, cells, status_idx, sup_idx, reo_idx in collected:
        if rid in seen:
            findings.append(Finding(
                doc, line_no, "DECISION_DUPLICATE", f"{rid} also defined at {seen[rid]}"))
        else:
            seen[rid] = f"{doc}:{line_no}"
    for doc, line_no, rid, active, cells, status_idx, sup_idx, reo_idx in collected:
        if active and status_idx is not None and status_idx < len(cells):
            value = cells[status_idx].strip().lower()
            if value in TERMINAL_STATUS:
                findings.append(Finding(
                    doc, line_no, "RESOLVED_ITEM_IN_ACTIVE_TABLE",
                    f"{rid} has terminal status `{value}` in an active table"))
        for idx in (sup_idx, reo_idx):
            if idx is None or idx >= len(cells):
                continue
            for token in sorted(set(ID_TOKEN.findall(cells[idx]))):
                if token[0] in "DOA" and token not in defined:
                    findings.append(Finding(
                        doc, line_no, "SUPERSESSION_DANGLING",
                        f"{rid} names {token}, which is defined in no supersession table"))


# ---------------------------------------------------------------- history

def snapshots(folder):
    hist = folder / "history"
    out = {}
    if hist.is_dir():
        for p in sorted(hist.iterdir()):
            m = SNAPSHOT.match(p.name)
            if m and p.is_file():
                out[int(m.group(1))] = p
    return out


def sha256_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def atomic_write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.parent / f".{path.name}.tmp"
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def snapshot_hash_text(folder):
    lines = []
    for path in sorted(snapshots(folder).values(), key=lambda p: p.name):
        lines.append(f"{sha256_file(path)}  {path.name}")
    return "\n".join(lines) + ("\n" if lines else "")


def write_snapshot_hash(folder):
    folder = Path(folder)
    path = folder / "history" / "snapshots.sha256"
    atomic_write(path, snapshot_hash_text(folder))
    return path


def check_snapshot_hash(folder, findings):
    folder = Path(folder)
    hist = folder / "history"
    if not hist.is_dir():
        return
    snaps = snapshots(folder)
    hash_path = hist / "snapshots.sha256"
    if not hash_path.is_file():
        if snaps:
            findings.append(Finding(
                "history/snapshots.sha256", 0, "SNAPSHOT_HASH_MISSING",
                "history has snapshots but no `snapshots.sha256`"))
        return
    listed = {}
    for i, text in enumerate(read(hash_path), 1):
        stripped = text.strip()
        if not stripped:
            continue
        parts = stripped.split()
        if len(parts) != 2 or not re.fullmatch(r"[0-9a-fA-F]{64}", parts[0]):
            findings.append(Finding(
                "history/snapshots.sha256", i, "SNAPSHOT_HASH_MISMATCH",
                "bad hash line. Expected `<sha256>  rev-<NN>.md`"))
            continue
        digest, name = parts[0].lower(), parts[1].lstrip("*")
        listed[Path(name).name] = digest
        target = hist / Path(name).name
        if not target.is_file():
            findings.append(Finding(
                "history/snapshots.sha256", i, "SNAPSHOT_HASH_MISMATCH",
                f"{name} is listed but missing from history"))
        elif sha256_file(target) != digest:
            findings.append(Finding(
                "history/snapshots.sha256", i, "SNAPSHOT_HASH_MISMATCH",
                f"{name} does not match its recorded hash"))
    for path in sorted(snaps.values(), key=lambda p: p.name):
        if path.name not in listed:
            findings.append(Finding(
                path.name, 0, "SNAPSHOT_HASH_MISMATCH",
                f"{path.name} has no entry in `history/snapshots.sha256`"))


def promise(block):
    """Block text with the two permitted appends removed."""
    keep, skipping = [], False
    for text in block["raw"]:
        lm = LABEL.match(text)
        if lm:
            skipping = lm.group(1).strip().lower() in APPENDS
        if not skipping:
            keep.append(text.rstrip())
    while keep and not keep[-1].strip():
        keep.pop()
    return "\n".join(keep)


def disposition_item(text):
    m = ID_TOKEN.search(text)
    return m.group(0) if m else text.strip()


def tail_of(text):
    for sep in (" — ", " —", "—", " - ", "-"):
        if sep in text:
            return text.split(sep, 1)[1].strip()
    return ""


def disposition_kind(text):
    """(kind, target) for one `**Disposition**` line."""
    tail = tail_of(text)
    low = tail.lower()
    if low.startswith("re-homed") or low.startswith("rehomed"):
        m = RELEASE_N.search(tail)
        return "rel", int(m.group(1)) if m else None
    if low.startswith("merged"):
        m = re.search(r"\bC-\d{2}\b", tail)
        return "cap", m.group(0) if m else None
    if low.startswith("dropped"):
        return "dropped", None
    if low.startswith("parked"):
        m = re.search(r"\bO-\d+\b", tail)
        return "parked", m.group(0) if m else None
    return "unknown", None


def check_history(folder, live_lines, findings):
    snaps = snapshots(folder)
    nums = sorted(snaps)
    revision = header_value(live_lines, "revision")
    status = (header_value(live_lines, "status") or "").lower()

    if revision and revision.isdigit():
        rn = int(revision)
        if status == "approved" and rn not in snaps:
            findings.append(Finding(
                "ROADMAP.md", 0, "SNAPSHOT_MISSING",
                f"revision {rn} is approved with no `history/rev-{rn:02d}.md`; "
                "copy ROADMAP.md there unchanged"))
        if nums and nums[-1] != rn:
            findings.append(Finding(
                "ROADMAP.md", 0, "SNAPSHOT_STALE",
                f"the newest snapshot is rev-{nums[-1]:02d} but the header says "
                f"revision {rn}"))
        for n in range(1, (nums[-1] if nums else 0) + 1):
            if n not in snaps:
                findings.append(Finding(
                    "ROADMAP.md", 0, "SNAPSHOT_GAP",
                    f"`history/rev-{n:02d}.md` is missing from an otherwise "
                    "contiguous run"))
        if rn >= 2:
            log = next((s for s in sections(live_lines)
                        if "changelog" in s[0].lower()), None)
            if not log:
                findings.append(Finding(
                    "ROADMAP.md", 0, "CHANGELOG_NO_ENTRY",
                    f"revision {rn} needs a `## Changelog` with a "
                    f"`### Revision {rn}` entry"))
            elif not re.search(rf"^#+\s*Revision\s+{rn}\b",
                               "\n".join(live_lines[log[1]:log[2]]), re.M):
                findings.append(Finding(
                    "ROADMAP.md", log[1], "CHANGELOG_NO_ENTRY",
                    f"no `### Revision {rn}` entry in the changelog"))
            if log:
                text = "\n".join(live_lines[log[1]:log[2]])
                entries = [int(n) for n in
                           re.findall(r"^#+\s*Revision\s+(\d+)\b", text, re.M)]
                if any(entries[i] <= entries[i + 1]
                       for i in range(len(entries) - 1)):
                    findings.append(Finding(
                        "ROADMAP.md", log[1], "CHANGELOG_ORDER",
                        "changelog revision entries are not newest first"))

    for n, path in snaps.items():
        got = header_value(read(path), "revision")
        if got and got.isdigit() and int(got) != n:
            findings.append(Finding(
                path.name, 0, "SNAPSHOT_LABEL",
                f"the file is rev-{n:02d} but its header says revision {got}"))
    return snaps


def check_closed(snaps, live_blocks, findings):
    """A closed release keeps its promise; appends may only be added."""
    versions = [(f"history/rev-{n:02d}.md", rel_blocks(read(snaps[n])))
                for n in sorted(snaps)]
    versions.append(("ROADMAP.md", live_blocks))

    closed_at, closed_pos, frozen = {}, {}, {}
    for pos, (doc, blocks) in enumerate(versions):
        for rid, blk in blocks.items():
            if "as built" in blk["labels"] and rid not in closed_pos:
                closed_at[rid] = doc
                closed_pos[rid] = pos
                frozen[rid] = {
                    "promise": promise(blk),
                    "as_built": blk["labels"]["as built"],
                    "dispositions": dict(
                        (disposition_item(t), t)
                        for t in blk["stacked"].get("disposition", [])),
                }

    for pos, (doc, blocks) in enumerate(versions):
        for rid, blk in blocks.items():
            if rid not in closed_pos or pos < closed_pos[rid]:
                continue
            ref = frozen[rid]
            if promise(blk) != ref["promise"]:
                findings.append(Finding(
                    doc, blk["line"], "CLOSED_RELEASE_EDITED",
                    f"REL-{rid} closed in {closed_at[rid]} and its text has "
                    "changed; a closed release takes an `As built` line and "
                    "dispositions, nothing else"))
                continue
            if blk["labels"].get("as built", "") != ref["as_built"]:
                findings.append(Finding(
                    doc, blk["line"], "CLOSED_RELEASE_EDITED",
                    f"REL-{rid} carries a different `As built` line than "
                    f"{closed_at[rid]}"))
            have = blk["stacked"].get("disposition", [])
            for item, text in ref["dispositions"].items():
                if text not in have:
                    findings.append(Finding(
                        doc, blk["line"], "CLOSED_RELEASE_EDITED",
                        f"REL-{rid}'s disposition for {item} was changed or "
                        "removed; append a new line instead"))


# ---------------------------------------------------------------- placement

def read_foundations(docs):
    """{F-id: home text}, read from whichever document carries the table."""
    out = {}
    for name in ("REQUIREMENTS.md", "ROADMAP.md"):
        lines = docs.get(name)
        if not lines:
            continue
        for title, lo, hi in sections(lines):
            if "foundation" not in title.lower():
                continue
            got = table_at(lines, lo, hi)
            if not got:
                continue
            _, headers, rows = got
            home = column_index(headers, "home")
            for _, cells in rows:
                if not cells:
                    continue
                m = re.search(r"\bF-\d{2}\b", cells[0])
                if not m:
                    continue
                out[m.group(0)] = cells[home] if home is not None and \
                    home < len(cells) else ""
    return out


def read_table_ids(lines, needles):
    """Ids in the first column of every table whose section is one of `needles`."""
    ids = set()
    for title, lo, hi in sections(lines):
        if section_kind(title) not in needles:
            continue
        for _, _, rows in tables_in(lines, lo, hi):
            for _, cells in rows:
                if cells and CANONICAL.match(cells[0]):
                    ids.add(cells[0])
    return ids


def read_release_column(lines):
    """{RQ-id: release cell} from a `Release` column, when the table carries one."""
    out = {}
    for title, lo, hi in sections(lines):
        if section_kind(title) != "functional":
            continue
        for _, headers, rows in tables_in(lines, lo, hi):
            idx = column_index(headers, "release")
            if idx is None:
                continue
            for _, cells in rows:
                if cells and RQ.match(cells[0]) and idx < len(cells):
                    out[cells[0]] = cells[idx]
    return out


def read_capabilities(lines):
    """{C-id: [RQ-...]} from the capability map."""
    out = {}
    for title, lo, hi in sections(lines):
        if "capabilit" not in title.lower():
            continue
        got = table_at(lines, lo, hi)
        if not got:
            continue
        _, headers, rows = got
        req = column_index(headers, "requirement")
        for _, cells in rows:
            if not cells or not CAP.match(cells[0]):
                continue
            raw = cells[req] if req is not None and req < len(cells) else ""
            out[cells[0]] = [t for t in ID_TOKEN.findall(raw) if RQ.match(t)]
    return out


def check_placement(docs, blocks, findings):
    project, req, roadmap = (docs["PROJECT.md"], docs["REQUIREMENTS.md"],
                             docs["ROADMAP.md"])
    reqs = {t for t in read_table_ids(req, ("functional",)) if RQ.match(t)}
    caps = read_capabilities(req)
    foundations = read_foundations(docs)
    open_q = read_table_ids(project, ("assumptions", "open questions"))
    stated = read_release_column(req)
    rq_caps = {}
    for cap, served in caps.items():
        for rq in served:
            rq_caps.setdefault(rq, set()).add(cap)

    deliverables, dispositions = {}, {}
    for rid, blk in blocks.items():
        found = ids_in(blk["labels"].get("delivers", ""))
        deliverables[rid] = found
        for text in blk["stacked"].get("disposition", []):
            dispositions[(rid, disposition_item(text))] = text

    closed = {rid for rid, blk in blocks.items() if "as built" in blk["labels"]}

    def placement(token, seen=frozenset()):
        """(releases, resolved) for one id, following its disposition if closed."""
        if token in seen:
            return set(), True
        releases, resolved = set(), False
        for rid in closed:
            text = dispositions.get((rid, token))
            if text is None:
                if token in deliverables[rid]:
                    releases.add(rid)
                    resolved = True
                continue
            resolved = True
            kind, target = disposition_kind(text)
            if kind == "rel" and target is not None:
                releases.add(target)
            elif kind == "cap" and target is not None:
                got, _ = placement(target, seen | {token})
                releases |= got
        for rid in deliverables:
            if rid not in closed and token in deliverables[rid]:
                releases.add(rid)
                resolved = True
        return releases, resolved

    for rid, found in deliverables.items():
        for token in sorted(found):
            if RQ.match(token) and token not in reqs:
                findings.append(Finding(
                    "ROADMAP.md", blocks[rid]["line"], "REQ_DANGLING",
                    f"REL-{rid} delivers {token}, which is in no requirements "
                    "table"))
            if CAP.match(token) and token not in caps:
                findings.append(Finding(
                    "ROADMAP.md", blocks[rid]["line"], "CAP_DANGLING",
                    f"REL-{rid} delivers {token}, which is in no capability map"))
            if FDN.match(token) and token not in foundations:
                findings.append(Finding(
                    "ROADMAP.md", blocks[rid]["line"], "DEP_DANGLING",
                    f"REL-{rid} delivers {token}, which is in no foundations "
                    "table"))

    out_scope = next((s for s in sections(project) if "out of scope" in s[0].lower()),
                     None)
    retired = ids_in("\n".join(
        project[out_scope[1]:out_scope[2]])) if out_scope else set()

    for rq in sorted(reqs):
        if rq in retired:
            continue
        cell = stated.get(rq, "").strip()
        if cell:
            # A stated release is authoritative. An empty cell places nothing.
            nums = [int(n) for n in re.findall(r"(?:REL-)?(\d+)", cell)]
            if not nums:
                continue
            placed = {n for n in nums if n in blocks}
        else:
            placed = set()
        if not placed:
            findings.append(Finding(
                "REQUIREMENTS.md", 0, "REQ_UNPLACED",
                f"{rq} sits in no release and in no out-of-scope row; place it, "
                "retire it, or dispose of it"))
        elif len(placed) > 1:
            findings.append(Finding(
                "REQUIREMENTS.md", 0, "REQ_DOUBLE_PLACED",
                f"{rq} reaches {', '.join(f'REL-{p}' for p in sorted(placed))}; "
                "a requirement sits in one release"))

    for cap in sorted(caps):
        if cap in retired:
            continue
        placed, resolved = placement(cap)
        if not placed and not resolved:
            findings.append(Finding(
                "REQUIREMENTS.md", 0, "CAP_UNPLACED",
                f"{cap} is delivered by no release"))

    for token, home in sorted(foundations.items()):
        text = home or ""
        if "every" in text.lower() or not text.strip():
            if not text.strip() and not placement(token)[1]:
                findings.append(Finding(
                    "ROADMAP.md", 0, "FDN_UNHOMED",
                    f"{token} has no Home and no release delivers it"))
            continue
        m = RELEASE_N.search(text)
        if not m:
            findings.append(Finding(
                "ROADMAP.md", 0, "FDN_UNHOMED",
                f"{token} has a `Home` that names no release "
                f"(`{text.strip()}`); write `REL-<n>` or `every release`"))
            continue
        want = int(m.group(1))
        if want not in blocks:
            findings.append(Finding(
                "ROADMAP.md", 0, "FDN_UNHOMED",
                f"{token} is homed in REL-{want}, which does not exist"))
            continue
        if token not in deliverables.get(want, ()):
            findings.append(Finding(
                "ROADMAP.md", blocks[want]["line"], "FDN_HOME_MISMATCH",
                f"{token} is homed in REL-{want} but that block carries no "
                "`Delivers` line naming it"))

    for rid, blk in blocks.items():
        for token in sorted(set(ID_TOKEN.findall(blk["labels"].get("depends on", "")))):
            if token.startswith("REL-"):
                if int(token.split("-")[1]) not in blocks:
                    findings.append(Finding(
                        "ROADMAP.md", blk["line"], "DEP_DANGLING",
                        f"REL-{rid} depends on {token}, which does not exist"))
                elif int(token.split("-")[1]) >= rid:
                    findings.append(Finding(
                        "ROADMAP.md", blk["line"], "REL_ORDER",
                        f"REL-{rid} depends on {token}, which is not earlier"))
            elif token.startswith("F-"):
                if token not in foundations:
                    findings.append(Finding(
                        "ROADMAP.md", blk["line"], "DEP_DANGLING",
                        f"REL-{rid} depends on {token}, which is in no "
                        "foundations table"))
            elif token.startswith(("A-", "O-")):
                if token not in open_q:
                    findings.append(Finding(
                        "ROADMAP.md", blk["line"], "DEP_DANGLING",
                        f"REL-{rid} depends on {token}, which is in no "
                        "assumptions or open-questions table"))

    for rid, blk in blocks.items():
        delivered_here = deliverables[rid]
        for text in blk["stacked"].get("disposition", []):
            item = disposition_item(text)
            if item not in reqs and item not in caps:
                findings.append(Finding(
                    "ROADMAP.md", blk["line"], "DISPOSITION_DANGLING",
                    f"disposition names {item}, which is in no requirements or "
                    "capability table"))
            elif item not in delivered_here:
                findings.append(Finding(
                    "ROADMAP.md", blk["line"], "DISPOSITION_DANGLING",
                    f"disposition names {item}, which REL-{rid} never delivered"))
            kind, target = disposition_kind(text)
            if kind == "rel":
                if target is None or target not in blocks:
                    findings.append(Finding(
                        "ROADMAP.md", blk["line"], "DISPOSITION_TARGET",
                        f"{item} is re-homed to REL-{target}, which does not exist"))
                elif target <= rid:
                    findings.append(Finding(
                        "ROADMAP.md", blk["line"], "DISPOSITION_TARGET",
                        f"{item} is re-homed to REL-{target}, which is not later "
                        f"than REL-{rid}; leftover never inherits its old slot"))
            elif kind == "cap" and (target is None or target not in caps):
                findings.append(Finding(
                    "ROADMAP.md", blk["line"], "DISPOSITION_TARGET",
                    f"{item} is merged into {target or 'nothing'}, which is not a "
                    "capability"))
            elif kind == "parked" and (target is None or target not in open_q):
                findings.append(Finding(
                    "ROADMAP.md", blk["line"], "DISPOSITION_TARGET",
                    f"{item} is parked as {target or 'nothing'}, which is not an "
                    "open question"))
            elif kind == "unknown":
                findings.append(Finding(
                    "ROADMAP.md", blk["line"], "DISPOSITION_TARGET",
                    f"{item} names no target; a disposition ends in re-homed, "
                    "merged, dropped, or parked"))
            if "as built" not in blk["labels"]:
                findings.append(Finding(
                    "ROADMAP.md", blk["line"], "AS_BUILT_ORPHAN",
                    f"REL-{rid} carries a disposition with no `**As built**` line"))


# ---------------------------------------------------------------- handoff

def norm_header(header):
    return header.strip().lower().replace(" ", "_")


def row_to_dict(headers, cells):
    out = {}
    for i, header in enumerate(headers):
        out[norm_header(header)] = cells[i].strip() if i < len(cells) else ""
    if "acceptance_criterion" in out:
        out["acceptance"] = out["acceptance_criterion"]
    return out


def kind_rows(lines, kind):
    out = []
    for title, lo, hi in sections(lines):
        if section_kind(title) != kind:
            continue
        for _, headers, rows in tables_in(lines, lo, hi):
            for line_no, cells in rows:
                out.append((line_no, headers, cells))
    return out


def rows_by_id(lines, kind):
    out = {}
    for _, headers, cells in kind_rows(lines, kind):
        row = row_to_dict(headers, cells)
        rid = row.get("id", "")
        if rid:
            out[rid] = row
    return out


def id_sort_key(token):
    return int(token.split("-")[1])


def section_line_values(lines, needles):
    for title, lo, hi in sections(lines):
        if not title_matches(title, needles):
            continue
        out = []
        for i in range(lo, hi):
            text = lines[i].strip()
            if not text or TABLE_SEP.match(text):
                continue
            if text.startswith("- "):
                text = text[2:].strip()
            if text:
                out.append(text)
        return out
    return []


def names_release(cell, rel_n):
    text = cell or ""
    if re.search(rf"\bREL-{rel_n}\b", text):
        return True
    return bool(re.fullmatch(rf"\s*{rel_n}\s*", text))


def build_handoff(folder, rel_n):
    folder = Path(folder)
    findings = []
    docs = {}
    for name in DOCS:
        docs[name] = read(folder / name)
    blocks = rel_blocks(docs["ROADMAP.md"])
    rel_id = f"REL-{rel_n}"
    if rel_n not in blocks:
        return None, [Finding("ROADMAP.md", 1, "HANDOFF_NO_RELEASE", f"{rel_id} is not in the roadmap")]
    blk = blocks[rel_n]
    line_no = blk["line"]
    delivers = ids_in(blk["labels"].get("delivers", ""))
    depends = ids_in(blk["labels"].get("depends on", ""))
    rq_all = rows_by_id(docs["REQUIREMENTS.md"], "functional")
    n_all = rows_by_id(docs["REQUIREMENTS.md"], "non-functional")
    cap_all = rows_by_id(docs["REQUIREMENTS.md"], "capability map")
    fdn_all = rows_by_id(docs["ROADMAP.md"], "foundations")
    if not fdn_all:
        fdn_all = rows_by_id(docs["REQUIREMENTS.md"], "foundations")
    assump_all = rows_by_id(docs["PROJECT.md"], "assumptions")
    open_all = rows_by_id(docs["PROJECT.md"], "open questions")
    deferred_all = rows_by_id(docs["DECISIONS.md"], "deferred")
    c_ids = sorted({t for t in delivers if CAP.match(t)}, key=id_sort_key)
    f_ids = sorted({t for t in delivers if FDN.match(t)}, key=id_sort_key)
    for token in sorted(delivers):
        known = True
        known = known and not (CAP.match(token) and token not in cap_all)
        known = known and not (FDN.match(token) and token not in fdn_all)
        known = known and not (RQ.match(token) and token not in rq_all)
        if not known:
            findings.append(Finding("ROADMAP.md", line_no, "HANDOFF_DANGLING", f"{rel_id} delivers unknown {token}"))
    for token in sorted(depends):
        known = True
        known = known and not (token.startswith("A-") and token not in assump_all)
        known = known and not (token.startswith("O-") and token not in open_all)
        known = known and not (token.startswith("C-") and token not in cap_all)
        known = known and not (token.startswith("F-") and token not in fdn_all)
        known = known and not (token.startswith("REL-") and int(token.split("-")[1]) not in blocks)
        if not known:
            findings.append(Finding("ROADMAP.md", line_no, "HANDOFF_DANGLING", f"{rel_id} depends on unknown {token}"))
    if findings:
        return None, findings
    caps_map = read_capabilities(docs["REQUIREMENTS.md"])
    stated = read_release_column(docs["REQUIREMENTS.md"])
    rq_selected = []
    for rq_id in sorted(rq_all, key=id_sort_key):
        direct = names_release(stated.get(rq_id, ""), rel_n) or names_release(rq_all[rq_id].get("release", ""), rel_n)
        via_cap = any(rq_id in caps_map.get(cid, []) for cid in c_ids)
        if direct or via_cap:
            row = dict(rq_all[rq_id])
            row["selection"] = "release-or-capability"
            rq_selected.append(row)
    n_rows = []
    for nid in sorted(n_all, key=id_sort_key):
        row = dict(n_all[nid])
        row["selection"] = "all-global"
        n_rows.append(row)
    c_rows = [dict(cap_all[cid]) for cid in c_ids if cid in cap_all]
    f_rows = [dict(fdn_all[fid]) for fid in f_ids if fid in fdn_all]
    a_ids = sorted({t for t in depends if t.startswith("A-")}, key=id_sort_key)
    o_ids = sorted({t for t in depends if t.startswith("O-")}, key=id_sort_key)
    a_rows = [dict(assump_all[aid]) for aid in a_ids if aid in assump_all]
    o_rows = [dict(open_all[oid]) for oid in o_ids if oid in open_all]
    d_rows = []
    for did in sorted(deferred_all, key=id_sort_key):
        if names_release(deferred_all[did].get("settle_by", ""), rel_n):
            d_rows.append(dict(deferred_all[did]))
    sources = {}
    for name in DOCS:
        path = folder / name
        if path.is_file():
            sources[name] = {"path": name, "sha256": sha256_file(path)}
    for path in sorted(snapshots(folder).values(), key=lambda p: p.name):
        rel = f"history/{path.name}"
        sources[rel] = {"path": rel, "sha256": sha256_file(path)}
    mapping = {
        "requirement": "R#",
        "non_functional": "R#",
        "delegated_decision": "D#",
        "open_question": "O#",
        "assumption": "A#",
        "capability": "roadmap-local",
        "foundation": "roadmap-local",
        "release": "roadmap-local",
    }
    entries = []
    counters = {"R": 0, "D": 0, "O": 0, "A": 0}

    def assigned(shape, source, kind):
        counters[shape] += 1
        return {"source": source, "kind": kind, "target": f"{shape}{counters[shape]}", "target_shape": f"{shape}#"}

    for row in rq_selected:
        entries.append(assigned("R", row["id"], "requirement"))
    for row in n_rows:
        entries.append(assigned("R", row["id"], "non_functional"))
    for row in d_rows:
        entries.append(assigned("D", row["id"], "delegated_decision"))
    for row in o_rows:
        entries.append(assigned("O", row["id"], "open_question"))
    for row in a_rows:
        entries.append(assigned("A", row["id"], "assumption"))
    for token in sorted(set(c_ids + f_ids + [rel_id])):
        kind = "release" if token.startswith("REL-") else ("capability" if token.startswith("C-") else "foundation")
        entries.append({"source": token, "kind": kind, "target": token, "target_shape": "roadmap-local"})
    revision_raw = header_value(docs["ROADMAP.md"], "revision") or ""
    manifest = {
        "schema": 1,
        "slug": header_value(docs["ROADMAP.md"], "slug") or folder.name,
        "revision": int(revision_raw) if revision_raw.isdigit() else revision_raw,
        "rel_id": rel_id,
        "rel_block": "\n".join(blk["raw"]),
        "rq": rq_selected,
        "n": n_rows,
        "c": c_rows,
        "f": f_rows,
        "a": a_rows,
        "o": o_rows,
        "d": d_rows,
        "constraints": section_line_values(docs["PROJECT.md"], ("binding constraint",)),
        "refusals": section_line_values(docs["PROJECT.md"], ("never", "refusal")),
        "out_of_scope": section_line_values(docs["PROJECT.md"], ("out of scope",)),
        "not_in_release": blk["labels"].get("not in this release", "").strip(),
        "sources": sources,
        "id_map": {"schema": 1, "mapping": mapping, "entries": entries},
    }
    return manifest, findings


MANIFEST_FIELDS = ("schema", "slug", "revision", "rel_id", "rel_block", "rq", "n", "c", "f", "a", "o", "d", "constraints", "refusals", "out_of_scope", "not_in_release", "sources", "id_map")


def check_handoff_file(folder, rel_n, out_path):
    manifest, findings = build_handoff(folder, rel_n)
    if findings:
        return findings
    try:
        data = json.loads(Path(out_path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return [Finding(str(out_path), 1, "MANIFEST_INVALID", str(exc))]
    if not isinstance(data, dict) or any(field not in data for field in MANIFEST_FIELDS):
        return [Finding(str(out_path), 1, "MANIFEST_INVALID", "manifest is missing required fields")]
    if data != manifest:
        return [Finding(str(out_path), 1, "MANIFEST_STALE", "manifest differs from the current roadmap documents")]
    return []


# ---------------------------------------------------------------- record shipped

def parse_disposition(spec):
    if "=" not in spec:
        return None
    item, value = spec.split("=", 1)
    item = item.strip()
    value = value.strip()
    if not item or not value:
        return None
    if value.startswith("re-homed:"):
        target = value.split(":", 1)[1].strip()
        if not re.fullmatch(r"REL-\d+", target):
            return None
        return item, f"re-homed to {target}"
    if value.startswith("merged:"):
        target = value.split(":", 1)[1].strip()
        if not re.fullmatch(r"C-\d+", target):
            return None
        return item, f"merged into {target}"
    if value == "dropped":
        return item, "dropped"
    if value.startswith("parked:"):
        target = value.split(":", 1)[1].strip()
        if not re.fullmatch(r"O-\d+", target):
            return None
        return item, f"parked as {target}"
    return None


def apply_record_shipped(root, rel_n, as_built, dispositions):
    root = Path(root)
    lines = read(root / "ROADMAP.md")
    new_rev = None
    for i, text in enumerate(lines[:15]):
        m = re.match(r"^(revision:\s*)(\d+)(.*)$", text)
        if m:
            new_rev = int(m.group(2)) + 1
            lines[i] = f"{m.group(1)}{new_rev}{m.group(3)}"
            break
    if new_rev is None:
        raise ValueError("no numeric revision header to bump")
    log = next((s for s in sections(lines) if "changelog" in s[0].lower()), None)
    if log:
        lines.insert(log[1], f"### Revision {new_rev} — shipped REL-{rel_n}")
    target = None
    for title, lo, hi in sections(lines):
        m = REL_HEADING.match(f"## {title}")
        if m and int(m.group(1)) == rel_n:
            target = (lo, hi)
            break
    if target is None:
        raise ValueError(f"REL-{rel_n} block not found")
    lo, hi = target
    pos = hi
    while pos > lo and not lines[pos - 1].strip():
        pos -= 1
    inserts = [f"**As built** {as_built}"]
    for item, phrase in dispositions:
        inserts.append(f"**Disposition** {item} — {phrase}")
    lines[pos:pos] = inserts
    text = "\n".join(lines) + "\n"
    atomic_write(root / "ROADMAP.md", text)
    hist = root / "history"
    hist.mkdir(parents=True, exist_ok=True)
    atomic_write(hist / f"rev-{new_rev:02d}.md", text)
    write_snapshot_hash(root)
    return new_rev


def print_findings(findings):
    for f in sorted(findings, key=lambda f: (f.doc, f.line, f.code)):
        print(f)


def record_shipped_cli(folder, rel_n, as_built, dispositions):
    folder = Path(folder)
    roadmap_lines = read(folder / "ROADMAP.md")
    blocks = rel_blocks(roadmap_lines)
    already = rel_n in blocks and "as built" in blocks[rel_n]["labels"]
    with tempfile.TemporaryDirectory() as tmp:
        copy_root = Path(tmp) / "slug"
        shutil.copytree(folder, copy_root)
        try:
            apply_record_shipped(copy_root, rel_n, as_built, dispositions)
        except (OSError, ValueError) as exc:
            print_findings([Finding("ROADMAP.md", 0, "HANDOFF_NO_RELEASE", str(exc))])
            return 1
        _, findings = validate(copy_root)
    if already and not any(f.code == "CLOSED_RELEASE_EDITED" for f in findings):
        line_no = blocks[rel_n]["line"] if rel_n in blocks else 0
        findings.append(Finding("ROADMAP.md", line_no, "CLOSED_RELEASE_EDITED", f"REL-{rel_n} already has an As built line"))
    if findings:
        print_findings(findings)
        return 1
    apply_record_shipped(folder, rel_n, as_built, dispositions)
    return 0


# ---------------------------------------------------------------- resume

def discover_roadmaps(root):
    root = Path(root)
    found = []
    seen = set()
    search = []
    nested = root / "docs" / "roadmap"
    if nested.is_dir():
        search.extend(p for p in sorted(nested.iterdir()) if p.is_dir())
    if root.is_dir():
        search.extend(p for p in sorted(root.iterdir()) if p.is_dir())
    for candidate in search:
        if not (candidate / "ROADMAP.md").is_file():
            continue
        try:
            key = str(candidate.resolve())
        except OSError:
            key = str(candidate)
        if key in seen:
            continue
        seen.add(key)
        found.append(candidate)
    return sorted(found, key=lambda p: str(p))


def resume_cli(root):
    root = Path(root)
    if not root.is_dir():
        print(f"{root}: not a folder", file=sys.stderr)
        return 2
    found = discover_roadmaps(root)
    if not found:
        print_findings([Finding(str(root), 0, "NO_ROADMAP", "no folder containing ROADMAP.md was found")])
        return 1
    if len(found) > 1:
        slugs = ", ".join(sorted(p.name for p in found))
        print_findings([Finding(str(root), 0, "MULTIPLE_ROADMAPS", f"multiple roadmap folders found. {slugs}")])
        return 1
    docs, findings = validate(found[0])
    if findings:
        print_findings(findings)
        return 1
    status = ""
    if docs and "ROADMAP.md" in docs:
        status = (header_value(docs["ROADMAP.md"], "status") or "").lower()
    print("next_action: master-plan" if status == "approved" else "next_action: project-roadmap")
    return 0


# ---------------------------------------------------------------- main

def validate(folder):
    folder = Path(folder)
    if not folder.is_dir():
        return None, []
    findings = []
    check_files(folder, findings)
    docs = check_docs(folder, findings)
    for name, lines in docs.items():
        secs = check_sections(name, lines, findings)
        check_columns(name, secs, lines, findings)
        check_rows(name, secs, lines, findings)
        check_headings(name, lines, findings)
        known = set(COLUMNS)
        ids = check_ids(name, secs, lines, findings, known)
        check_gaps(name, set(ids), folder, findings)

    check_pack_leakage(docs, findings)
    check_supersession(docs, findings)
    check_snapshot_hash(folder, findings)

    if "PROJECT.md" in docs:
        check_leakage(docs["PROJECT.md"], findings)

    if "ROADMAP.md" in docs:
        roadmap = docs["ROADMAP.md"]
        for key in ("slug", "revision", "status"):
            if not header_value(roadmap, key):
                findings.append(Finding(
                    "ROADMAP.md", 0, "HEADER_MISSING",
                    f"no `{key}:` in the roadmap header"))
        blocks = rel_blocks(roadmap)
        check_rel_blocks(blocks, findings)
        snaps = check_history(folder, roadmap, findings)
        check_closed(snaps, blocks, findings)
        if "PROJECT.md" in docs and "REQUIREMENTS.md" in docs:
            check_placement(docs, blocks, findings)

    return docs, findings


USAGE = ("usage: validate_roadmap.py <roadmap-dir> [--write-snapshot-hash] "
         "[--handoff REL-<n> --out <file> [--check]] "
         "[--record-shipped REL-<n> --as-built <text> [--disposition <spec>]...] "
         "| --resume <project-root> | --help")


def parse_rel(value):
    m = re.fullmatch(r"(?:REL-)?(\d+)", value or "")
    return int(m.group(1)) if m else None


def usage_error():
    print(USAGE, file=sys.stderr)
    return 2


def main(argv):
    args = list(argv[1:])
    if any(a in ("-h", "--help") for a in args):
        print(USAGE)
        return 0
    if not args:
        return usage_error()
    if "--resume" in args:
        if len(args) != 2 or args[0] != "--resume":
            return usage_error()
        return resume_cli(Path(args[1]))
    positional = []
    handoff = None
    out = None
    record = None
    as_built = None
    dispositions = []
    write_hash = False
    check = False
    i = 0
    while i < len(args):
        arg = args[i]
        if arg == "--write-snapshot-hash":
            write_hash = True
            i += 1
        elif arg == "--check":
            check = True
            i += 1
        elif arg in ("--handoff", "--out", "--record-shipped", "--as-built", "--disposition"):
            if i + 1 >= len(args):
                return usage_error()
            value = args[i + 1]
            if arg == "--handoff":
                handoff = value
            elif arg == "--out":
                out = value
            elif arg == "--record-shipped":
                record = value
            elif arg == "--as-built":
                as_built = value
            else:
                dispositions.append(value)
            i += 2
        elif arg.startswith("--"):
            return usage_error()
        else:
            positional.append(arg)
            i += 1
    if len(positional) != 1:
        return usage_error()
    folder = Path(positional[0])
    modes = sum([bool(write_hash), handoff is not None, record is not None])
    if modes > 1:
        return usage_error()
    if write_hash:
        if (check or handoff is not None or record is not None or out is not None
                or as_built is not None or dispositions):
            return usage_error()
        if not folder.is_dir() or not (folder / "history").is_dir():
            print(f"{folder}: no history folder", file=sys.stderr)
            return 2
        print(write_snapshot_hash(folder))
        return 0
    if handoff is not None:
        rel_n = parse_rel(handoff)
        if rel_n is None or out is None or as_built is not None or dispositions:
            return usage_error()
        if not folder.is_dir():
            print(f"{folder}: not a folder", file=sys.stderr)
            return 2
        if check:
            findings = check_handoff_file(folder, rel_n, Path(out))
            print_findings(findings)
            return 1 if findings else 0
        manifest, findings = build_handoff(folder, rel_n)
        if findings:
            print_findings(findings)
            return 1
        atomic_write(Path(out), json.dumps(manifest, sort_keys=True, indent=2) + "\n")
        print(out)
        return 0
    if check or out is not None:
        return usage_error()
    if record is not None:
        rel_n = parse_rel(record)
        if rel_n is None or as_built is None:
            return usage_error()
        parsed = []
        seen_items = set()
        for spec in dispositions:
            item = parse_disposition(spec)
            if item is None:
                return usage_error()
            if item[0] in seen_items:
                print("duplicate disposition item", file=sys.stderr)
                return usage_error()
            seen_items.add(item[0])
            parsed.append(item)
        if not folder.is_dir():
            print(f"{folder}: not a folder", file=sys.stderr)
            return 2
        return record_shipped_cli(folder, rel_n, as_built, parsed)
    if as_built is not None or dispositions:
        return usage_error()
    docs, findings = validate(folder)
    if docs is None:
        print(f"{folder}: not a folder", file=sys.stderr)
        return 2
    print_findings(findings)
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
