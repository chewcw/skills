#!/usr/bin/env python3
"""Behaviour tests for check_release_tag.py. Run: python3 test_check_release_tag.py"""
from __future__ import annotations
import os, shutil, subprocess, sys, tempfile
from pathlib import Path
HERE = Path(__file__).resolve().parent
CHECKER = HERE / "check_release_tag.py"
CHECKS = [0]
FAILURES = []
PATTERNS = {"python": "dev-tools/tool/tool/__init__.py", "manifest": "pyproject.toml", "plain": "VERSION"}
def check(name, ok, detail=""):
    CHECKS[0] += 1
    print(f"ok {CHECKS[0]} {name}" if ok else f"FAIL {CHECKS[0]} {name} :: {detail}")
    if not ok: FAILURES.append(name)
def git(repo, *a): return subprocess.run(["git", *a], cwd=str(repo), capture_output=True, text=True)
def must(repo, *a):
    r = git(repo, *a)
    if r.returncode: raise RuntimeError(f"git {' '.join(a)} failed: {r.stderr}")
    return r.stdout.strip()
def version_file(work, kind, ver):
    if kind == "manifest": return Path(work) / "pyproject.toml", f'[project]\nname = "tool"\nversion = "{ver}"\n'
    if kind == "plain": return Path(work) / "VERSION", f"{ver}\n"
    if kind == "none": return Path(work) / "README.md", "tool\n"
    return Path(work) / "dev-tools/tool/tool/__init__.py", f'__version__ = "{ver}"\n'
def write_version(work, kind, ver):
    p, t = version_file(work, kind, ver); p.parent.mkdir(parents=True, exist_ok=True); p.write_text(t)
def commit_all(work, msg):
    must(work, "add", "-A"); must(work, "commit", "-q", "-m", msg); return must(work, "rev-parse", "HEAD")
def make(root, label, kind="python", branch="main", version="1.2.3", tag="tool-v1.2.3", push_tag=True, annotated=False):
    bare = Path(root) / f"{label}-origin.git"; work = Path(root) / label
    subprocess.run(["git", "init", "-q", "--bare", "-b", branch, str(bare)], check=True)
    work.mkdir(parents=True); must(work, "init", "-q", "-b", branch)
    must(work, "config", "user.email", "t@example.invalid"); must(work, "config", "user.name", "Tester")
    must(work, "remote", "add", "origin", str(bare))
    write_version(work, kind, version); commit_all(work, "base"); must(work, "push", "-q", "origin", branch)
    if push_tag:
        must(work, "tag", "-a", tag, "-m", tag) if annotated else must(work, "tag", tag)
        must(work, "push", "-q", "origin", tag)
    return work
def run(work, *a): return subprocess.run([sys.executable, str(CHECKER), "--repo", str(work), *a], capture_output=True, text=True)
def pre(work, kind="python", *extra):
    binding = ("--derived-version",) if kind == "none" else ("--version-file-pattern", PATTERNS[kind])
    return run(work, "--tag-prefix", "tool-v", *binding, "--preflight", "--bump", "patch", *extra)
def ctag(work, kind="python", tag="tool-v1.2.3", *extra):
    binding = ("--derived-version",) if kind == "none" else ("--version-file-pattern", PATTERNS[kind])
    return run(work, "--tag-prefix", "tool-v", *binding, "--check-tag", tag, *extra)
def main():
    with tempfile.TemporaryDirectory() as tmp:
        for kind in ["python", "manifest", "plain"]:
            r = pre(make(tmp, f"clean-{kind}", kind=kind), kind)
            check(f"clean preflight passes for {kind} binding", r.returncode == 0 and "candidate=tool-v1.2.4" in r.stdout, r.stdout + r.stderr)
        r = pre(make(tmp, "trunk", branch="trunk"))
        check("non-main default branch is discovered from remote HEAD", r.returncode == 0 and "branch=trunk" in r.stdout, r.stdout + r.stderr)
        r = pre(make(tmp, "derived", kind="none"), "none")
        check("derived preflight skips version equality", r.returncode == 0 and "skip leg=version-equality" in r.stdout, r.stdout + r.stderr)
        r = pre(make(tmp, "notags", push_tag=False))
        check("no remote tag passes equality and bids zero-based candidate", r.returncode == 0 and "candidate=tool-v0.0.1" in r.stdout, r.stdout + r.stderr)
        w = make(tmp, "mismatch"); write_version(w, "python", "9.9.9"); commit_all(w, "tree only"); must(w, "push", "-q", "origin", "main")
        r = pre(w)
        check("declared mismatch fails the equality leg", r.returncode == 1 and "leg=version-equality" in r.stderr and "binding=tool-v" in r.stderr and "tool-v1.2.3" in r.stderr, r.stdout + r.stderr)
        w = make(tmp, "localonly"); must(w, "tag", "tool-v9.9.9")
        snap = lambda: (must(w, "rev-parse", "HEAD"), must(w, "tag", "--list"), git(w, "ls-remote", "--tags", "origin").stdout, git(w, "status", "--porcelain").stdout)
        before = snap(); r = pre(w)
        check("local-only tag fails its leg and writes nothing", r.returncode == 1 and "leg=local-only-tag" in r.stderr and snap() == before, r.stdout + r.stderr)
        w = make(tmp, "localweird"); must(w, "tag", "tool-vnext"); r = pre(w)
        check("non-numeric local tag still counts as local-only", r.returncode == 1 and "leg=local-only-tag" in r.stderr, r.stdout + r.stderr)
        w = make(tmp, "missing"); r = run(w, "--tag-prefix", "tool-v", "--version-file-pattern", "nope.toml", "--preflight", "--bump", "patch")
        check("missing version source fails its leg", r.returncode == 1 and "leg=version-source" in r.stderr and "subject=tool-v1.2.3" in r.stderr, r.stdout + r.stderr)
        w = make(tmp, "ambig", kind="manifest"); p = Path(w) / "sub/pyproject.toml"; p.parent.mkdir(parents=True, exist_ok=True); p.write_text('version = "1.2.3"\n'); commit_all(w, "nested"); must(w, "push", "-q", "origin", "main")
        r = pre(w, "manifest")
        check("ambiguous version source fails its leg", r.returncode == 1 and "leg=version-source" in r.stderr and "subject=tool-v1.2.3" in r.stderr and "pyproject.toml" in r.stderr, r.stdout + r.stderr)
        w = make(tmp, "dbfail")
        must(Path(tmp) / "dbfail-origin.git", "symbolic-ref", "HEAD", "refs/heads/absent")
        r = pre(w)
        check("undiscoverable default branch fails its leg", r.returncode == 1 and "leg=default-branch" in r.stderr, r.stdout + r.stderr)
        w = make(tmp, "taglistfail")
        shim = Path(tmp) / "gitshim"; shim.mkdir()
        real_git = shutil.which("git")
        (shim / "git").write_text(f"#!/usr/bin/env python3\nimport subprocess, sys\nargs = sys.argv[1:]\nif args[-2:] == ['tag', '--list']:\n    print('shim tag list failure', file=sys.stderr); sys.exit(3)\nsys.exit(subprocess.run([{real_git!r}] + args).returncode)\n")
        (shim / "git").chmod(0o755)
        env = {**os.environ, "PATH": str(shim) + os.pathsep + os.environ["PATH"]}
        r = subprocess.run([sys.executable, str(CHECKER), "--repo", str(w), "--tag-prefix", "tool-v", "--version-file-pattern", PATTERNS["python"], "--preflight", "--bump", "patch"], capture_output=True, text=True, env=env)
        check("a failed local tag listing fails the local-only leg", r.returncode == 1 and "leg=local-only-tag" in r.stderr, r.stdout + r.stderr)
        w = make(tmp, "args")
        r = run(w, "--tag-prefix", "tool-v", "--derived-version", "--version-file-pattern", "VERSION", "--preflight", "--bump", "patch")
        check("two version bindings exit 2", r.returncode == 2, r.stdout + r.stderr)
        r = run(w, "--tag-prefix", "tool-v", "--derived-version", "--preflight")
        check("preflight without bump exits 2", r.returncode == 2, r.stdout + r.stderr)
        r = ctag(make(tmp, "ct-clean"))
        check("clean check-tag passes for a lightweight tag", r.returncode == 0 and "OK check-tag" in r.stdout and "tag=tool-v1.2.3" in r.stdout, r.stdout + r.stderr)
        r = ctag(make(tmp, "ct-annotated", annotated=True))
        check("clean check-tag passes for an annotated tag", r.returncode == 0 and "OK check-tag" in r.stdout, r.stdout + r.stderr)
        for kind in ["manifest", "plain"]:
            r = ctag(make(tmp, f"ct-{kind}", kind=kind), kind)
            check(f"clean check-tag passes for {kind} binding", r.returncode == 0 and "OK check-tag" in r.stdout, r.stdout + r.stderr)
        r = ctag(make(tmp, "ct-derived", kind="none"), "none")
        check("derived check-tag skips the version leg", r.returncode == 0 and "skip leg=version-match" in r.stdout, r.stdout + r.stderr)
        r = ctag(make(tmp, "ct-absent", push_tag=False))
        check("absent remote tag fails the tag-remote leg", r.returncode == 1 and "leg=tag-remote" in r.stderr and "subject=tool-v1.2.3" in r.stderr, r.stdout + r.stderr)
        r = ctag(make(tmp, "ct-badsuffix", tag="tool-vnext"), "python", "tool-vnext")
        check("non-numeric tag suffix fails the tag-version leg", r.returncode == 1 and "leg=tag-version" in r.stderr, r.stdout + r.stderr)
        r = ctag(make(tmp, "ct-mismatch", version="1.2.4", tag="tool-v1.2.3"))
        check("tagged tree version mismatch fails the version-match leg", r.returncode == 1 and "leg=version-match" in r.stderr, r.stdout + r.stderr)
        w = make(tmp, "ct-unlanded", push_tag=False); must(w, "checkout", "-q", "-b", "side"); Path(w, "side.txt").write_text("side\n"); commit_all(w, "side work"); must(w, "tag", "tool-v1.2.3"); must(w, "push", "-q", "origin", "tool-v1.2.3"); must(w, "checkout", "-q", "main")
        r = ctag(w)
        check("unlanded tagged commit fails the ancestry leg", r.returncode == 1 and "leg=ancestry" in r.stderr, r.stdout + r.stderr)
        r = run(w, "--tag-prefix", "tool-v", "--derived-version", "--check-tag", "tool-v1.2.3", "--bump", "patch")
        check("bump with check-tag exits 2", r.returncode == 2, r.stdout + r.stderr)
    print(f"{CHECKS[0] - len(FAILURES)} checks passed, {len(FAILURES)} failed")
    return 1 if FAILURES else 0
if __name__ == "__main__": raise SystemExit(main())
