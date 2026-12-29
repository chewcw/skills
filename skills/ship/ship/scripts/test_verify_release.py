#!/usr/bin/env python3
"""Behaviour tests for verify_release.py. Run: python3 scripts/test_verify_release.py"""
from __future__ import annotations
import subprocess
import sys
import tempfile
from pathlib import Path
HERE = Path(__file__).resolve().parent
SCRIPT = HERE / "verify_release.py"
CHECKS = [0]
FAILURES = []
def check(name, ok, detail=""):
    CHECKS[0] += 1
    if ok:
        print(f"ok {CHECKS[0]} {name}")
    else:
        FAILURES.append(name)
        print(f"FAIL {CHECKS[0]} {name} :: {detail}")
def git(repo, *args):
    return subprocess.run(["git", *args], cwd=str(repo), capture_output=True, text=True)
def must(repo, *args):
    r = git(repo, *args)
    if r.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {r.stderr}")
    return r.stdout.strip()
def commit(repo, files, message):
    for name, content in files.items():
        path = Path(repo) / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
    must(repo, "add", "-A")
    must(repo, "commit", "-q", "-m", message)
    return must(repo, "rev-parse", "HEAD")
def new_work(root, label):
    bare = Path(root) / f"{label}-origin.git"
    work = Path(root) / label
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(bare)], check=True)
    work.mkdir(parents=True)
    must(work, "init", "-q", "-b", "main")
    must(work, "config", "user.email", "t@example.invalid")
    must(work, "config", "user.name", "Tester")
    must(work, "remote", "add", "origin", str(bare))
    return work
def push_tag(work, tag):
    must(work, "push", "-q", "origin", "main")
    must(work, "push", "-q", "origin", tag)
def run_checker(work, *args):
    return subprocess.run([sys.executable, str(SCRIPT), "--repo", str(work), *args], capture_output=True, text=True)
def first_line(result):
    lines = result.stdout.splitlines()
    return lines[0] if lines else ""
def build(root, label, steps):
    work = new_work(root, label)
    shas = {}
    for key, files, message, tag in steps:
        shas[key] = commit(work, files, message)
        if tag:
            must(work, "tag", tag)
            push_tag(work, tag)
    return work, shas
def dedicated_fixture(root):
    return build(root, "dedicated", [
        ("base", {"VERSION": "1.0.0\n", "OTHER": "9.9.9\n"}, "base", "rel-v1.0.0"),
        ("a", {"work-a.txt": "a\n"}, "slice a work", None),
        ("ra", {"VERSION": "1.1.0\n"}, "release slice a", "rel-v1.1.0"),
        ("b", {"work-b.txt": "b\n"}, "slice b work", None),
        ("rb", {"VERSION": "1.2.0\n"}, "release slice b", "rel-v1.2.0")])
def bundled_fixture(root):
    return build(root, "bundled", [
        ("base", {"VERSION": "1.0.0\n"}, "base", "rel-v1.0.0"),
        ("a", {"work-a.txt": "a\n"}, "slice a work", None),
        ("b", {"work-b.txt": "b\n"}, "slice b work", None),
        ("r", {"VERSION": "1.1.0\n"}, "release both slices", "rel-v1.1.0")])
def local_only_fixture(root):
    work = new_work(root, "localonly")
    sha = commit(work, {"VERSION": "1.0.0\n"}, "base")
    must(work, "tag", "rel-v1.0.0")
    return work, sha
def main():
    with tempfile.TemporaryDirectory(prefix="verify-release-") as tmp:
        work, shas = dedicated_fixture(tmp)
        r = run_checker(work, "--commit", shas["b"], "--tag-prefix", "rel-v")
        check("a sole work commit answers dedicated", r.returncode == 0 and first_line(r) == "DEDICATED rel-v1.2.0 1.2.0", r.stdout + r.stderr)
        check("the dedicated answer carries detail lines", "tag: rel-v1.2.0" in r.stdout and "range-commits: 1" in r.stdout and "release-command: none" in r.stdout, r.stdout)
        r = run_checker(work, "--commit", shas["a"], "--tag-prefix", "rel-v")
        check("the sibling release answers for its own commit", r.returncode == 0 and first_line(r) == "DEDICATED rel-v1.1.0 1.1.0", r.stdout + r.stderr)
        bwork, bshas = bundled_fixture(tmp)
        r = run_checker(bwork, "--commit", bshas["a"], "--tag-prefix", "rel-v")
        check("two work commits answer bundled", r.returncode == 0 and first_line(r) == "BUNDLED rel-v1.1.0 1.1.0" and "range-commits: 2" in r.stdout, r.stdout + r.stderr)
        r = run_checker(work, "--commit", shas["rb"], "--tag-prefix", "rel-v")
        check("the release commit answers dedicated", r.returncode == 0 and first_line(r) == "DEDICATED rel-v1.2.0 1.2.0", r.stdout + r.stderr)
        must(work, "tag", "rel-v9.9.9", shas["b"])
        r = run_checker(work, "--commit", shas["b"], "--tag-prefix", "rel-v")
        check("a local-only tag never wins", r.returncode == 0 and first_line(r) == "DEDICATED rel-v1.2.0 1.2.0" and "9.9.9" not in r.stdout, r.stdout + r.stderr)
        r = run_checker(work, "--commit", shas["b"])
        check("no policy answers unknown", r.returncode == 0 and first_line(r) == "UNKNOWN no-project-policy", r.stdout + r.stderr)
        r = run_checker(work, "--commit", shas["b"], "--tag-prefix", "other-v")
        check("a wrong prefix answers unknown", r.returncode == 0 and first_line(r) == "UNKNOWN no-matching-origin-tag", r.stdout + r.stderr)
        unreleased = commit(work, {"work-c.txt": "c\n"}, "unreleased work")
        r = run_checker(work, "--commit", unreleased, "--tag-prefix", "rel-v")
        check("unreleased work answers unknown", r.returncode == 0 and first_line(r) == "UNKNOWN no-matching-origin-tag", r.stdout + r.stderr)
        lwork, lsha = local_only_fixture(tmp)
        r = run_checker(lwork, "--commit", lsha, "--tag-prefix", "rel-v")
        check("a local-only tag alone answers unknown", r.returncode == 0 and first_line(r) == "UNKNOWN no-matching-origin-tag", r.stdout + r.stderr)
    print(f"{CHECKS[0] - len(FAILURES)} checks passed, {len(FAILURES)} failed")
    return 1 if FAILURES else 0
if __name__ == "__main__":
    raise SystemExit(main())
