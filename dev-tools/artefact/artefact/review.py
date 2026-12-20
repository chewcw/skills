from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

from . import paths


def _git(root, args):
    r = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True)
    if r.returncode != 0:
        return None, (r.stderr or r.stdout).strip()
    return r.stdout, ""


def _valid_ref(root, ref):
    r = subprocess.run(["git", "rev-parse", "--verify", f"{ref}^{{commit}}"],
                       cwd=root, capture_output=True, text=True)
    return r.returncode == 0


def _short(root, ref):
    r = subprocess.run(["git", "rev-parse", "--short", ref], cwd=root, capture_output=True, text=True)
    out = (r.stdout or "").strip()
    return out if out else ref


def _dirty(root):
    r = subprocess.run(["git", "status", "--porcelain"], cwd=root, capture_output=True, text=True)
    return bool((r.stdout or "").strip())


def _err(msg):
    print(f"error: {msg}", file=sys.stderr)


def cmd_review_freeze(args) -> int:
    try:
        root = paths.repo_root()
    except paths.Refused as error:
        print(f"error: {error}", file=sys.stderr)
        return 2

    range_val = getattr(args, "range", None)
    commit_val = getattr(args, "commit", None)
    files_val = getattr(args, "files", None) or []
    diff_val = getattr(args, "diff", None)
    plan_val = getattr(args, "plan", None)

    forms = [x for x in (range_val, commit_val, files_val if files_val else None, diff_val) if x]
    if len(forms) != 1:
        _err("exactly one of --range, --commit, --files, --diff is required")
        return 2

    dirty = _dirty(root)

    if range_val is not None:
        if ".." not in range_val:
            _err(f"invalid range: {range_val}")
            return 2
        base_ref, head_ref = range_val.split("..", 1)
        if not base_ref or not head_ref:
            _err(f"invalid range: {range_val}")
            return 2
        if not _valid_ref(root, base_ref) or not _valid_ref(root, head_ref):
            bad = base_ref if not _valid_ref(root, base_ref) else head_ref
            _err(f"invalid ref: {bad}")
            return 2
        base_short = _short(root, base_ref)
        head_short = _short(root, head_ref)
        identity = f"range {base_short}..{head_short}" + (" dirty" if dirty else "")
        commits, _ = _git(root, ["log", "--oneline", f"{base_ref}..{head_ref}"])
        stat, _ = _git(root, ["diff", "--stat", f"{base_ref}..{head_ref}"])
        diff, _ = _git(root, ["diff", "-U10", f"{base_ref}..{head_ref}"])
        commits = commits or ""
        stat = stat or ""
        diff = diff or ""
        payload = f"target: {identity}\n\ncommits:\n{commits}\n\ndiff stat:\n{stat}\n\ndiff:\n{diff}"
        filename = f"review-{base_short}-{head_short}.md"

    elif commit_val is not None:
        if not _valid_ref(root, commit_val):
            _err(f"invalid ref: {commit_val}")
            return 2
        short = _short(root, commit_val)
        identity = f"commit {short}" + (" dirty" if dirty else "")
        parent_check = subprocess.run(["git", "rev-parse", "--verify", f"{commit_val}^"],
                                     cwd=root, capture_output=True, text=True)
        if parent_check.returncode == 0:
            parent = f"{commit_val}^"
            commits, _ = _git(root, ["log", "--oneline", f"{parent}..{commit_val}"])
            stat, _ = _git(root, ["diff", "--stat", f"{parent}..{commit_val}"])
            diff, _ = _git(root, ["diff", "-U10", f"{parent}..{commit_val}"])
        else:
            commits, _ = _git(root, ["log", "-1", "--oneline", commit_val])
            stat, _ = _git(root, ["show", "--stat", "--format=", commit_val])
            diff, _ = _git(root, ["show", "-U10", "--format=", commit_val])
        commits = commits or ""
        stat = stat or ""
        diff = diff or ""
        payload = f"target: {identity}\n\ncommits:\n{commits}\n\ndiff stat:\n{stat}\n\ndiff:\n{diff}"
        filename = f"review-{short}.md"

    elif files_val:
        paths_to_read = []
        for f in files_val:
            pp = Path(f)
            if not pp.is_file():
                alt = root / pp
                if not alt.is_file():
                    _err(f"file not found: {f}")
                    return 2
                pp = alt
            paths_to_read.append((f, pp))
        identity = "files " + " ".join(files_val) + (" dirty" if dirty else "")
        parts = [f"target: {identity}", ""]
        digest = hashlib.sha256()
        for f, pp in paths_to_read:
            content = pp.read_text()
            parts.append(f"file: {f}")
            parts.append(content)
            parts.append("")
            digest.update(f.encode())
            digest.update(b"\0")
            digest.update(pp.read_bytes())
            digest.update(b"\0")
        payload = "\n".join(parts)
        filename = f"review-files-{digest.hexdigest()[:12]}.md"

    else:  # diff
        dp = Path(diff_val)
        if not dp.is_file():
            alt = root / dp
            if not alt.is_file():
                _err(f"file not found: {diff_val}")
                return 2
            dp = alt
        content = dp.read_text()
        identity = f"diff {Path(diff_val).name}" + (" dirty" if dirty else "")
        payload = f"target: {identity}\n{content}"
        h = hashlib.sha256(content.encode()).hexdigest()[:12]
        filename = f"review-diff-{h}.md"

    if plan_val:
        out_dir = paths.sdd_dir(Path(plan_val).name)
    else:
        out_dir = paths.sdd_dir() / "_review"
    out_dir.mkdir(parents=True, exist_ok=True)

    file_path = out_dir / filename
    file_path.write_text(payload)
    digest = hashlib.sha256(payload.encode()).hexdigest()

    print(f"target: {identity}")
    print(f"hash: {digest}")
    print(f"file: {file_path.resolve()}")
    return 0


_SEVERITY_MAP = {
    "blocking": "Critical",
    "required": "Important",
    "important": "Important",
    "nit": "Minor",
    "optional": "Minor",
    "suggestion": "Minor",
    "critical": "Critical",
    "minor": "Minor",
}
_NON_FINDING = {"learning", "praise"}
_PLACEHOLDER_RE = re.compile(r"(?<![A-Za-z0-9_])(TBD|TODO|FIXME)(?![A-Za-z0-9_])|\?\?\?")


def _ledger_findings(path):
    findings = []
    for raw in Path(path).read_text().splitlines():
        if not raw.strip():
            continue
        line = raw.strip()
        if line.startswith("- "):
            line = line[2:].strip()
        findings.append(line)
    return findings


def _parse_severity(raw):
    key = raw.strip().lower()
    if key in _NON_FINDING:
        return None, key
    return _SEVERITY_MAP.get(key), key


def cmd_review_check_ledger(args) -> int:
    path_str = args.file
    p = Path(path_str)
    if not p.is_file():
        print(f"error: ledger file not found: {path_str}", file=sys.stderr)
        return 2
    file_flag = bool(getattr(args, "file_flag", False))

    lines = p.read_text().splitlines()
    normalized = []
    counts = {"Critical": 0, "Important": 0, "Minor": 0}
    ok = True

    for raw in lines:
        if not raw.strip():
            continue
        line = raw.strip()
        if line.startswith("- "):
            line = line[2:].strip()
        parts = line.split(",", 2)
        if len(parts) < 3:
            print(f"error: malformed line: {raw}", file=sys.stderr)
            ok = False
            continue
        sev_raw = parts[0].strip()
        loc = parts[1].strip()
        remainder = parts[2].strip()

        sev, key = _parse_severity(sev_raw)
        if key in _NON_FINDING:
            print(f"error: not a finding: {sev_raw}", file=sys.stderr)
            ok = False
            continue
        if sev is None:
            print(f"error: unknown severity: {sev_raw}", file=sys.stderr)
            ok = False
            continue

        if not re.search(r":\d+$", loc):
            if file_flag:
                print(f"warning: location has no line number: {loc}", file=sys.stderr)
            else:
                print(f"error: location missing line number: {loc}", file=sys.stderr)
                ok = False
                continue

        if not remainder:
            print(f"error: empty remainder: {raw}", file=sys.stderr)
            ok = False
            continue
        if _PLACEHOLDER_RE.search(remainder):
            print(f"error: placeholder remainder: {raw}", file=sys.stderr)
            ok = False
            continue

        counts[sev] += 1
        normalized.append(f"{sev}, {loc}, {remainder}")

    for line in normalized:
        print(line)
    for sev in ("Critical", "Important", "Minor"):
        print(f"{sev}: {counts[sev]}")
    return 0 if ok else 1


def cmd_review_settle(args) -> int:
    ledger = Path(args.ledger)
    if not ledger.is_file():
        print(f"error: ledger file not found: {args.ledger}", file=sys.stderr)
        return 2
    findings = _ledger_findings(ledger)
    n = args.finding
    if not isinstance(n, int) or n < 1 or n > len(findings):
        print(f"error: unknown finding: {n}", file=sys.stderr)
        return 1
    evidence = args.evidence or ""
    if evidence == "":
        print("error: evidence must not be empty", file=sys.stderr)
        return 1

    sidecar = Path(str(ledger) + ".settled.jsonl")
    existing = []
    if sidecar.is_file():
        for raw in sidecar.read_text().splitlines():
            if raw.strip():
                try:
                    existing.append(json.loads(raw))
                except json.JSONDecodeError:
                    pass
    if any(r.get("finding") == n for r in existing) and not getattr(args, "force", False):
        print(f"error: finding {n} already has a disposition", file=sys.stderr)
        return 1

    try:
        root = paths.repo_root()
    except paths.Refused as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    tree = ""
    cur = root
    while True:
        r = subprocess.run(["git", "rev-parse", "HEAD"], cwd=cur, capture_output=True, text=True)
        out = (r.stdout or "").strip()
        if r.returncode == 0 and len(out) == 40:
            tree = out
            break
        parent = cur.parent
        if parent == cur:
            break
        cur = parent
    if not tree:
        tree = "0" * 40
    timestamp = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    record = {
        "finding": n,
        "disposition": args.disposition,
        "evidence": evidence,
        "tree": tree,
        "timestamp": timestamp,
    }
    with sidecar.open("a") as fh:
        fh.write(json.dumps(record) + "\n")

    settled = {r.get("finding") for r in existing} | {n}
    open_count = len(findings) - len(settled)
    print(f"open: {open_count}")
    return 0


def cmd_review_status(args) -> int:
    ledger = Path(args.ledger)
    if not ledger.is_file():
        print(f"error: ledger file not found: {args.ledger}", file=sys.stderr)
        return 2
    findings = _ledger_findings(ledger)
    sidecar = Path(str(ledger) + ".settled.jsonl")
    records = []
    if sidecar.is_file():
        for raw in sidecar.read_text().splitlines():
            if raw.strip():
                try:
                    records.append(json.loads(raw))
                except json.JSONDecodeError:
                    pass
    disp_map = {}
    for r in records:
        disp_map.setdefault(r.get("finding"), r.get("disposition"))

    open_count = 0
    for i, fline in enumerate(findings, 1):
        line = fline
        if line.startswith("- "):
            line = line[2:].strip()
        parts = line.split(",", 2)
        sev_raw = parts[0].strip() if len(parts) > 0 else ""
        loc = parts[1].strip() if len(parts) > 1 else ""
        sev = _SEVERITY_MAP.get(sev_raw.lower(), sev_raw)
        disp = disp_map.get(i, "open")
        if disp == "open":
            open_count += 1
        print(f"{sev}, {loc}, {disp}")
    print(f"open: {open_count}")
    return 0
