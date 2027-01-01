from __future__ import annotations
import re
import sys
from pathlib import Path
from . import paths


_REQUIRED_FIELDS = ("topic", "status", "gate", "repo", "issue", "revision", "base", "touches")
_REQUIRED_SECTIONS = ("Intent", "Problem Statement", "Solution", "User Stories", "Success Criteria",
                     "Implementation Decisions", "Seams", "Testing Decisions",
                     "Out of Scope", "Further Notes", "Revisions")
_PLACEHOLDER_RE = re.compile(r"(?<![A-Za-z0-9_])(TBD|TODO|FIXME)(?![A-Za-z0-9_])|\?\?\?")
_INTENT_POINTER_RE = re.compile(r"^`intent/([a-z0-9][a-z0-9-]*)\.md` at revision ([1-9][0-9]*)$")
_INTENT_FM_RE = re.compile(r"^([a-z0-9][a-z0-9-]*)@([1-9][0-9]*)$")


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


_CRITERION_RE = re.compile(r"^SC-([0-9]+):\s+(.+?)\s+Proof:\s+(.+?)\s*$")
_CRITERION_ID_RE = re.compile(r"^SC-([0-9]+):\s+(.+?)\s*$")
_ITEM_SECTIONS = {
    "User Stories": ("US", "USER-STORIES"),
    "Implementation Decisions": ("DEC", "IMPLEMENTATION-DECISIONS"),
    "Seams": ("SM", "SEAMS"),
    "Testing Decisions": ("TD", "TESTING-DECISIONS"),
    "Out of Scope": ("OOS", "OUT-OF-SCOPE"),
}


def _item_findings(display, lines, headings_present):
    findings = []
    for heading, (prefix, slug) in _ITEM_SECTIONS.items():
        if heading == "Out of Scope":
            continue
        if heading not in headings_present:
            continue
        section_start = None
        for idx, line in enumerate(lines):
            if re.match(rf"##\s+{re.escape(heading)}\s*$", line):
                section_start = idx
                break
        if section_start is None:
            continue
        seen = set()
        found = 0
        pattern = re.compile(rf"^{prefix}-([0-9]+):\s+")
        for j in range(section_start + 1, len(lines)):
            line = lines[j]
            if re.match(r"##\s+", line):
                break
            stripped = line.strip()
            if not stripped.startswith("- "):
                continue
            bullet = stripped[2:].strip()
            m = pattern.match(bullet)
            if not m:
                findings.append(f"{display}:{j + 1}: {slug}-ID a {heading} bullet needs a {prefix} ID")
                continue
            found += 1
            item_id = f"{prefix}-{m.group(1)}"
            if item_id in seen:
                findings.append(f"{display}:{j + 1}: {slug}-DUP duplicate {item_id}")
            seen.add(item_id)
        if found == 0:
            findings.append(f"{display}:{section_start + 1}: {slug}-EMPTY the {heading} section holds no ID bullet")
    return findings


def parse_criteria(text: str) -> list[dict]:
    criteria: list[dict] = []
    in_section = False
    for i, line in enumerate(text.splitlines(), 1):
        if re.match(r"##\s+", line):
            in_section = bool(re.match(r"##\s+Success Criteria\s*$", line))
            continue
        if not in_section:
            continue
        stripped = line.strip()
        if not stripped.startswith("- "):
            continue
        bullet = stripped[2:].strip()
        match = _CRITERION_RE.match(bullet)
        if match:
            proof = match.group(3).strip()
            manual = proof.startswith("manual")
            command = None
            if not manual:
                found = re.search(r"`([^`]+)`", proof)
                command = found.group(1) if found else None
            criteria.append({"id": f"SC-{match.group(1)}", "claim": match.group(2).strip(),
                             "proof": proof, "manual": manual, "command": command, "line": i})
        else:
            id_match = _CRITERION_ID_RE.match(bullet)
            if id_match:
                criteria.append({"id": f"SC-{id_match.group(1)}", "claim": id_match.group(2).strip(),
                                 "proof": "", "manual": False, "command": None, "line": i})
            else:
                criteria.append({"id": None, "claim": bullet, "proof": "", "manual": False,
                                 "command": None, "line": i})
    return criteria


_ITEM_PREFIXES = tuple(prefix for prefix, _slug in _ITEM_SECTIONS.values())
_ITEM_ID_RE = re.compile(r"^(" + "|".join(_ITEM_PREFIXES) + r")-([0-9]+):\s+")
_ITEM_HEADINGS = set(_ITEM_SECTIONS)
CITED_ID_RE = re.compile(r"(?:SC|" + "|".join(_ITEM_PREFIXES) + r")-[0-9]+")


def parse_item_ids(text: str) -> set[str]:
    defined = set()
    in_section = False
    for line in text.splitlines():
        if re.match(r"##\s+", line):
            heading = re.sub(r"^##\s+", "", line).strip()
            in_section = heading in _ITEM_HEADINGS
            continue
        if not in_section:
            continue
        stripped = line.strip()
        if not stripped.startswith("- "):
            continue
        m = _ITEM_ID_RE.match(stripped[2:].strip())
        if m:
            defined.add(f"{m.group(1)}-{m.group(2)}")
    return defined


def _field_line(lines: list[str], name: str) -> int:
    for i, line in enumerate(lines, 1):
        stripped = line.lstrip()
        if stripped.startswith(f"{name}:"):
            return i
    return 1


def _intent_finding_lines(display, lines, fm):
    findings = []
    heading_line = None
    body_line = None
    body_text = ""
    for i, line in enumerate(lines):
        if re.match(r"##\s+Intent\s*$", line):
            heading_line = i + 1
            for j in range(i + 1, len(lines)):
                if re.match(r"##\s+", lines[j]):
                    break
                if lines[j].strip():
                    body_line = j + 1
                    body_text = lines[j].strip()
                    break
            break
    if heading_line is None:
        return findings
    if body_line is None:
        findings.append(f"{display}:{heading_line}: INTENT-MISMATCH Intent section is empty; write none or the short pointer")
        return findings
    intent_line = _field_line(lines, "intent") if "intent" in fm else heading_line
    raw = fm.get("intent", "")
    if not raw:
        if body_text != "none":
            findings.append(f"{display}:{body_line}: INTENT-MISMATCH no frontmatter intent needs an Intent body of none")
        return findings
    m = _INTENT_FM_RE.match(raw) if isinstance(raw, str) else None
    if not m:
        findings.append(f"{display}:{intent_line}: INTENT-MISMATCH frontmatter intent must be <slug>@<revision>")
        return findings
    slug, rev = m.group(1), m.group(2)
    pm = _INTENT_POINTER_RE.match(body_text)
    if not pm or pm.group(1) != slug or pm.group(2) != rev:
        findings.append(f"{display}:{body_line}: INTENT-MISMATCH Intent body must be `intent/{slug}.md` at revision {rev}")
        return findings
    intent_path = paths.intent_dir() / f"{slug}.md"
    if not intent_path.is_file():
        findings.append(f"{display}:{intent_line}: INTENT-FILE-MISSING intent file not found: {intent_path}")
        return findings
    ifm, _ = parse_frontmatter(intent_path.read_text())
    if str(ifm.get("revision", "")) != rev:
        findings.append(f"{display}:{intent_line}: INTENT-REVISION intent file revision is not {rev}: {intent_path}")
    if ifm.get("triage") == "open":
        findings.append(f"{display}:{intent_line}: INTENT-TRIAGE-OPEN intent file triage is open: {intent_path}")
    return findings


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
    findings.extend(_intent_finding_lines(display, lines, fm))

    # out of scope content and tags
    if "Out of Scope" in headings_present:
        section_start = None
        for idx, line in enumerate(lines):
            if re.match(r"##\s+Out of Scope\s*$", line):
                section_start = idx
                break
        if section_start is not None:
            seen_oos = set()
            for j in range(section_start + 1, len(lines)):
                line = lines[j]
                if re.match(r"##\s+", line):
                    break
                stripped = line.strip()
                if not stripped or stripped == "-":
                    continue
                bullet = stripped[2:].strip() if stripped.startswith("- ") else ""
                id_match = _ITEM_ID_RE.match(bullet)
                if id_match and id_match.group(1) != _ITEM_SECTIONS["Out of Scope"][0]:
                    id_match = None
                if id_match:
                    item_id = bullet[:id_match.end()].strip().rstrip(":")
                    bullet = bullet[id_match.end():].strip()
                    if item_id in seen_oos:
                        findings.append(f"{display}:{j + 1}: OUT-OF-SCOPE-DUP duplicate {item_id}")
                    seen_oos.add(item_id)
                elif bullet:
                    findings.append(f"{display}:{j + 1}: OUT-OF-SCOPE-ID an Out of Scope bullet needs an OOS ID")
                    continue
                if bullet.startswith(("never:", "later:")):
                    rest = bullet.split(":", 1)[1]
                    concept, sep, reason = rest.partition(" — ")
                    if not sep or not concept.strip() or not reason.strip():
                        findings.append(f"{display}:{j + 1}: OUT-OF-SCOPE-TAG a never: or later: bullet needs '<concept> — <reason>' with both sides filled")
            if not seen_oos:
                findings.append(f"{display}:{section_start + 1}: OUT-OF-SCOPE-EMPTY the Out of Scope section holds no ID bullet; add an OOS bullet or one nothing-excluded line")

    if "Success Criteria" in headings_present:
        section_start = None
        for idx, line in enumerate(lines):
            if re.match(r"##\s+Success Criteria\s*$", line):
                section_start = idx
                break
        parsed = parse_criteria(text)
        if not parsed:
            findings.append(f"{display}:{section_start + 1}: SUCCESS-CRITERIA-EMPTY the Success Criteria section holds no bullet")
        seen_ids: set[str] = set()
        for item in parsed:
            if not item["id"]:
                findings.append(f"{display}:{item['line']}: SUCCESS-CRITERIA-ID a criterion bullet needs an SC ID")
                continue
            if item["id"] in seen_ids:
                findings.append(f"{display}:{item['line']}: SUCCESS-CRITERIA-DUP duplicate criterion {item['id']}")
            seen_ids.add(item["id"])
            if item["manual"]:
                rest = item["proof"][len("manual"):].strip(" —-")
                if not rest:
                    findings.append(f"{display}:{item['line']}: SUCCESS-CRITERIA-PROOF a manual Proof needs what was checked and where it is recorded")
            elif not item["command"]:
                findings.append(f"{display}:{item['line']}: SUCCESS-CRITERIA-PROOF a criterion needs a Proof field with one exact command in backticks, or the manual form")

    findings.extend(_item_findings(display, lines, headings_present))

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


def _git(args):
    import subprocess
    return subprocess.run(["git"] + args, capture_output=True, text=True)


def _short_sha(ref):
    r = _git(["rev-parse", "--short", ref])
    out = (r.stdout or "").strip()
    return out if out else ref


def cmd_spec_drift(args) -> int:
    path_str = args.file
    p = Path(path_str)
    if not p.is_file():
        print(f"error: spec file not found: {path_str}", file=sys.stderr)
        return 2
    text = p.read_text()
    fm, _ = parse_frontmatter(text)

    base = fm.get("base", "")
    touches = fm.get("touches", [])
    if not isinstance(touches, list):
        if touches in (None, "", "none"):
            touches = []
        else:
            touches = [str(touches)]
    revision = fm.get("revision", "")

    plan_index = getattr(args, "plan_index", "") or ""
    mismatch = False
    if plan_index:
        idx_p = Path(plan_index)
        if idx_p.is_file():
            idx_fm, _ = parse_frontmatter(idx_p.read_text())
            index_spec = idx_fm.get("spec", "")
            index_base = idx_fm.get("base", "")
            rev = ""
            s = str(index_spec)
            if "@" in s:
                rev = s.rsplit("@", 1)[-1]
            if rev and str(rev) != str(revision):
                mismatch = True
            if index_base not in (None, "", "none"):
                base = index_base

    no_base = base in (None, "", "none")
    target = getattr(args, "target", "") or "HEAD"
    target_ok = _git(["rev-parse", "--verify", "--quiet", target + "^{commit}"]).returncode == 0

    moved = []
    commit_count = 0
    ancestor = None
    if not no_base:
        ar = _git(["merge-base", "--is-ancestor", str(base), target])
        ancestor = (ar.returncode == 0)
        if ancestor and touches:
            lr = _git(["log", "--oneline", f"{base}..{target}", "--"] + [str(t) for t in touches])
            commit_count = len([ln for ln in (lr.stdout or "").splitlines() if ln.strip()])
            dr = _git(["diff", "--name-only", f"{base}..{target}", "--"] + [str(t) for t in touches])
            moved = [ln.strip() for ln in (dr.stdout or "").splitlines() if ln.strip()]

    if no_base or not target_ok:
        cls = "unverified"
    elif not ancestor:
        cls = "semantic-stop"
    elif mismatch:
        cls = "review"
    elif not touches:
        cls = "clean"
    elif moved:
        cls = "review"
    else:
        cls = "clean"

    if cls in ("clean", "unverified"):
        code = 0
    else:
        code = 1
    if mismatch:
        code = 1
        cls = "review"

    short = "none" if no_base else _short_sha(str(base))
    paths_display = ", ".join(str(t) for t in touches) if touches else "none"
    moved_display = ", ".join(moved[:3]) if moved else "none"
    ancestor_display = "unknown" if no_base or not target_ok else ("yes" if ancestor else "no")

    if cls == "review" and mismatch:
        nxt = "re-plan the affected tasks"
    elif cls == "review":
        nxt = "review the moved paths"
    elif cls == "semantic-stop":
        nxt = "rebase or update base"
    elif cls == "unverified":
        nxt = "set base in the spec frontmatter"
    else:
        nxt = "none"

    print(f"DRIFT: {path_str}")
    print(f"BASE: {short}, {commit_count} commits over {paths_display}")
    print(f"ANCESTOR: {ancestor_display}")
    print(f"MOVED: {moved_display}")
    print(f"CLASS: {cls}")
    print(f"NEXT: {nxt}")
    return code
