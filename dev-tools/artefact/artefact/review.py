from __future__ import annotations

import hashlib
import subprocess
import sys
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
        parent_check = subprocess.run(["git", "rev-parse", "--verify", f"{commit_val}^{{commit}}"],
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