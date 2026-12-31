#!/usr/bin/env python3
"""Read-only release tag checks. Standard library only."""
from __future__ import annotations
import argparse, fnmatch, re, subprocess, sys
from pathlib import Path
VRE = re.compile(r"^(\d+)\.(\d+)\.(\d+)$"); TRE = re.compile(r"\d+\.\d+\.\d+")
class Fail(Exception):
    def __init__(self, leg, subject, detail):
        super().__init__(detail); self.leg, self.subject, self.detail = leg, subject, detail
def pv(t):
    m = VRE.match(t or ""); return tuple(map(int, m.groups())) if m else None
def fv(v): return ".".join(map(str, v))
def bump(v, k): return (v[0], v[1], v[2] + 1) if k == "patch" else (v[0], v[1] + 1, 0) if k == "minor" else (v[0] + 1, 0, 0)
def git(repo, *a): return subprocess.run(["git", "-C", str(repo), *a], capture_output=True, text=True)
def gout(repo, *a):
    r = git(repo, *a); return r.stdout.strip() if r.returncode == 0 else None
def remote_tags(repo, prefix):
    r = git(repo, "ls-remote", "--tags", "origin")
    if r.returncode: raise Fail("remote-tags", prefix, r.stderr.strip() or "ls-remote failed")
    out = []
    for line in r.stdout.splitlines():
        p = line.split()
        if len(p) < 2: continue
        ref = p[1][10:] if p[1].startswith("refs/tags/") else p[1]
        ref = ref[:-3] if ref.endswith("^{}") else ref
        if ref and ref not in out: out.append(ref)
    return out
def default_branch(repo, given, prefix):
    if given: return given
    r = git(repo, "ls-remote", "--symref", "origin", "HEAD")
    if r.returncode == 0:
        for line in r.stdout.splitlines():
            p = line.split()
            if len(p) >= 2 and p[0] == "ref:" and p[1].startswith("refs/heads/"): return p[1][11:]
    raise Fail("default-branch", prefix, "cannot discover default branch from origin HEAD")
def fetch_branch(repo, branch, prefix):
    r = git(repo, "fetch", "--quiet", "origin", f"+refs/heads/{branch}:refs/remotes/origin/{branch}")
    if r.returncode: raise Fail("default-branch", branch, r.stderr.strip() or "fetch failed")
    ref = gout(repo, "rev-parse", f"refs/remotes/origin/{branch}")
    if not ref: raise Fail("default-branch", branch, "missing after fetch")
    return ref
def version_at(repo, ref, pattern, subject):
    r = git(repo, "ls-tree", "-r", "--name-only", ref)
    if r.returncode: raise Fail("version-source", pattern, "ls-tree failed")
    hits = [p for p in r.stdout.splitlines() if fnmatch.fnmatch(p, pattern) or fnmatch.fnmatch(p, "*/" + pattern)]
    if len(hits) != 1: raise Fail("version-source", subject, f"pattern {pattern} matched {len(hits)} files at {ref}")
    s = git(repo, "show", f"{ref}:{hits[0]}"); m = TRE.search(s.stdout) if s.returncode == 0 else None
    if not m: raise Fail("version-source", subject, f"no dotted version token in {hits[0]}")
    return pv(m.group(0))
def highest(names, prefix):
    best = None
    for n in names:
        v = pv(n[len(prefix):]) if n.startswith(prefix) else None
        if v and (best is None or v > best): best = v
    return best
def preflight(a):
    branch = default_branch(a.repo, a.default_branch, a.tag_prefix); ref = fetch_branch(a.repo, branch, a.tag_prefix)
    names = remote_tags(a.repo, a.tag_prefix); top = highest(names, a.tag_prefix)
    if a.derived_version: print(f"skip leg=version-equality binding={a.tag_prefix} reason=derived-version")
    elif top is not None:
        d = version_at(a.repo, ref, a.version_file_pattern, a.tag_prefix + fv(top))
        if d != top: raise Fail("version-equality", a.tag_prefix + fv(top), f"declared {fv(d)} at origin/{branch} != highest remote {fv(top)}")
    lt = git(a.repo, "tag", "--list")
    if lt.returncode: raise Fail("local-only-tag", a.tag_prefix, lt.stderr.strip() or "tag --list failed")
    extra = sorted(t for t in lt.stdout.splitlines() if t.startswith(a.tag_prefix) and t not in names)
    if extra: raise Fail("local-only-tag", extra[0], f"local-only tag {extra[0]} absent from remote")
    cand = a.tag_prefix + fv(bump(top or (0, 0, 0), a.bump))
    if cand in names: raise Fail("candidate-exists", cand, f"candidate {cand} already on remote")
    print(f"OK preflight binding={a.tag_prefix} candidate={cand} highest={a.tag_prefix + fv(top) if top else 'none'} branch={branch}"); return 0
def check_tag(a):
    branch = default_branch(a.repo, a.default_branch, a.tag_prefix); ref = fetch_branch(a.repo, branch, a.tag_prefix)
    tag = a.check_tag; names = remote_tags(a.repo, a.tag_prefix)
    if tag not in names: raise Fail("tag-remote", tag, f"tag {tag} not on remote")
    r = git(a.repo, "fetch", "--quiet", "origin", f"refs/tags/{tag}")
    commit = gout(a.repo, "rev-parse", "FETCH_HEAD^{commit}") if r.returncode == 0 else None
    if not commit: raise Fail("tag-remote", tag, f"tag {tag} does not resolve to a commit")
    ver = pv(tag[len(a.tag_prefix):]) if tag.startswith(a.tag_prefix) else None
    if ver is None: raise Fail("tag-version", tag, f"tag suffix after {a.tag_prefix} is not a dotted version")
    if a.derived_version: print(f"skip leg=version-match binding={a.tag_prefix} reason=derived-version")
    else:
        d = version_at(a.repo, commit, a.version_file_pattern, tag)
        if d != ver: raise Fail("version-match", tag, f"declared {fv(d)} at tagged commit != tag {fv(ver)}")
    if git(a.repo, "merge-base", "--is-ancestor", commit, ref).returncode: raise Fail("ancestry", tag, f"tagged commit {commit} not ancestor of origin/{branch}")
    print(f"OK check-tag binding={a.tag_prefix} tag={tag} commit={commit} branch={branch}"); return 0
def main(argv=None):
    p = argparse.ArgumentParser(prog="check_release_tag.py")
    p.add_argument("--repo", default="."); p.add_argument("--tag-prefix", required=True)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--version-file-pattern"); g.add_argument("--derived-version", action="store_true")
    p.add_argument("--default-branch"); p.add_argument("--bump", choices=["patch", "minor", "major"])
    p.add_argument("--preflight", action="store_true"); p.add_argument("--check-tag", dest="check_tag")
    a = p.parse_args(argv); a.repo = Path(a.repo)
    if bool(a.preflight) == bool(a.check_tag): p.error("exactly one of --preflight and --check-tag is required")
    if a.preflight and not a.bump: p.error("--bump is required for --preflight")
    if a.check_tag and a.bump: p.error("--bump is forbidden for --check-tag")
    try: return preflight(a) if a.preflight else check_tag(a)
    except Fail as e:
        print(f"FAIL binding={a.tag_prefix} leg={e.leg} subject={e.subject} {e.detail}", file=sys.stderr); return 1
if __name__ == "__main__": raise SystemExit(main())
