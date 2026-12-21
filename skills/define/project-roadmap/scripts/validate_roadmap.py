#!/usr/bin/env python3
"""Gate for a roadmap folder.

Reads one folder and reports structural and referential defects. It never judges
meaning: a clean run means the documents agree with each other and with the
skill's shape, not that the roadmap is good or approved.

    python3 validate_roadmap.py <roadmap-dir>/<slug>

Exit 0 clean, 1 findings, 2 usage or missing folder.
Stdlib only. Reads the folder it is given and nothing above it.
"""

import re
import sys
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
    "assumptions": ("id", "assumption", "owner", "confirm"),
    "open questions": ("id", "question", "owner", "by"),
    "functional": ("id", "requirement", "acceptance", "source"),
    "non-functional": ("id", "target", "value"),
    "capability map": ("id", "capability", "makes possible", "requirements"),
    "foundations": ("id", "foundation", "unblocks", "home"),
    "deferred": ("id", "decision", "owner", "settle", "constraint"),
    "settled": ("id", "decision", "date", "source"),
}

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
            # A stated release is authoritative; the capability route is the fallback
            # for a table that carries no Release column.
            nums = [int(n) for n in re.findall(r"(?:REL-)?(\d+)", cell)]
            if not nums:
                continue
            placed = {n for n in nums if n in blocks}
        else:
            placed, _ = placement(rq)
            for cap in sorted(rq_caps.get(rq, set())):
                got, _ = placement(cap)
                placed |= got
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


def main(argv):
    if len(argv) != 2:
        print("usage: validate_roadmap.py <roadmap-dir>/slug", file=sys.stderr)
        return 2
    docs, findings = validate(argv[1])
    if docs is None:
        print(f"{argv[1]}: not a folder", file=sys.stderr)
        return 2
    for f in sorted(findings, key=lambda f: (f.doc, f.line, f.code)):
        print(f)
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
