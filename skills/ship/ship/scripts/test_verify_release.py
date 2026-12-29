#!/usr/bin/env python3
"""Behaviour tests for verify_release.py. Run: python3 scripts/test_verify_release.py"""
from __future__ import annotations
import json
import shutil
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
    def expect(name, first, work, *args, code=0):
        r = run_checker(work, *args)
        check(name, r.returncode == code and (first is None or first_line(r) == first), r.stdout + r.stderr)
        return r
    with tempfile.TemporaryDirectory(prefix="verify-release-policy-") as tmp:
        work, shas = dedicated_fixture(tmp)
        expect("a matching version pattern answers dedicated", "DEDICATED rel-v1.2.0 1.2.0", work, "--commit", shas["b"], "--tag-prefix", "rel-v", "--version-file-pattern", "VERSION")
        expect("a wrong version pattern answers unknown", "UNKNOWN version-file-mismatch", work, "--commit", shas["b"], "--tag-prefix", "rel-v", "--version-file-pattern", "OTHER")
        policy_path = work / "policy.json"
        policy_path.write_text(json.dumps({"tag_prefix": "rel-v", "version_file_pattern": "VERSION", "release_command": "make release"}))
        r = expect("a policy file answers dedicated", "DEDICATED rel-v1.2.0 1.2.0", work, "--commit", shas["b"], "--policy", str(policy_path))
        check("the policy answer carries the release command", "release-command: make release" in r.stdout, r.stdout)
        expect("a command-line field overrides the policy", "UNKNOWN no-matching-origin-tag", work, "--commit", shas["b"], "--policy", str(policy_path), "--tag-prefix", "other-v")
        target = Path(tmp) / "PWNED"
        expect("the release command never runs", "DEDICATED rel-v1.2.0 1.2.0", work, "--commit", shas["b"], "--tag-prefix", "rel-v", "--release-command", f"touch {target}")
        check("the release command touched nothing", not target.exists())
        bad_policy = work / "bad-policy.json"
        bad_policy.write_text("{nope")
        expect("an invalid policy file exits 2", None, work, "--commit", shas["b"], "--policy", str(bad_policy), code=2)
        expect("a non-repo path exits 2", None, Path(tmp), "--tag-prefix", "rel-v", code=2)
        expect("an unknown commit exits 2", None, work, "--commit", "0" * 40, "--tag-prefix", "rel-v", code=2)
        vwork = new_work(tmp, "versiononly")
        commit(vwork, {"VERSION": "1.0.0\n"}, "base")
        must(vwork, "tag", "rel-v1.0.0")
        push_tag(vwork, "rel-v1.0.0")
        wsha = commit(vwork, {"work.txt": "w\n"}, "slice work")
        commit(vwork, {"VERSION": "1.1.0\n"}, "bump version")
        commit(vwork, {"README.md": "x\n"}, "marker")
        must(vwork, "tag", "rel-v1.1.0")
        push_tag(vwork, "rel-v1.1.0")
        expect("a version-only commit never counts as work", "DEDICATED rel-v1.1.0 1.1.0", vwork, "--commit", wsha, "--tag-prefix", "rel-v", "--version-file-pattern", "VERSION")
        expect("without a pattern the bump commit counts", "BUNDLED rel-v1.1.0 1.1.0", vwork, "--commit", wsha, "--tag-prefix", "rel-v")
        awork, ashas = bundled_fixture(tmp)
        csha = commit(awork, {"work-c.txt": "c\n"}, "slice c work")
        commit(awork, {"VERSION": "1.2.0\n"}, "release slice c")
        must(awork, "tag", "-a", "rel-v1.2.0", "-m", "release slice c")
        push_tag(awork, "rel-v1.2.0")
        expect("an annotated origin tag answers dedicated", "DEDICATED rel-v1.2.0 1.2.0", awork, "--commit", csha, "--tag-prefix", "rel-v")
        nwork = Path(tmp) / "noorigin"
        nwork.mkdir()
        must(nwork, "init", "-q", "-b", "main")
        must(nwork, "config", "user.email", "t@example.invalid")
        must(nwork, "config", "user.name", "Tester")
        nsha = commit(nwork, {"VERSION": "1.0.0\n"}, "base")
        expect("a repo with no origin answers unknown", "UNKNOWN no-origin", nwork, "--commit", nsha, "--tag-prefix", "rel-v")
        solo = Path(tmp) / "solo"
        solo.mkdir()
        shutil.copy(SCRIPT, solo / "verify_release.py")
        r = subprocess.run([sys.executable, str(solo / "verify_release.py"), "--repo", str(work), "--commit", shas["b"], "--tag-prefix", "rel-v"], capture_output=True, text=True)
        check("a solo copy of the checker answers dedicated", r.returncode == 0 and first_line(r) == "DEDICATED rel-v1.2.0 1.2.0", r.stdout + r.stderr)
    print(f"{CHECKS[0] - len(FAILURES)} checks passed, {len(FAILURES)} failed")
    return 1 if FAILURES else 0
if __name__ == "__main__":
    raise SystemExit(main())
