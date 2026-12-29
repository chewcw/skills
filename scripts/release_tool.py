#!/usr/bin/env python3
"""Release one dev-tool by hand steps. Dry-run is the default."""
from __future__ import annotations
import argparse
import re
import subprocess
import sys
from pathlib import Path

TOOLS = [
    ("ai-path", "ai_path", "chewcw-ai-path", "release-ai-path.yml"),
    ("artefact", "artefact", "chewcw-artefact", "release-artefact.yml"),
    ("skill-msg", "skill_msg", "chewcw-skill-msg", "release-skill-msg.yml"),
    ("ste-lint", "ste_lint", "chewcw-ste-lint", "release-ste-lint.yml"),
    ("work-queue", "work_queue", "chewcw-work-queue", "release-work-queue.yml"),
]
VERSION_RE = re.compile(r"^__version__\s*=\s*\"([^\"]+)\"", re.MULTILINE)
STRICT_RE = re.compile(r"^(\d+)\.(\d+)\.(\d+)$")


def parse_version(text):
    m = STRICT_RE.match(text)
    if not m:
        raise ValueError(f"bad version: {text!r}")
    return (int(m.group(1)), int(m.group(2)), int(m.group(3)))


def format_version(v):
    return f"{v[0]}.{v[1]}.{v[2]}"


def bump_version(v, kind):
    if kind == "patch":
        return (v[0], v[1], v[2] + 1)
    if kind == "minor":
        return (v[0], v[1] + 1, 0)
    if kind == "major":
        return (v[0] + 1, 0, 0)
    raise ValueError(f"bad bump kind: {kind!r}")


def origin_tag_names(repo):
    r = subprocess.run(
        ["git", "-C", str(repo), "ls-remote", "--tags", "origin"],
        capture_output=True, text=True,
    )
    if r.returncode != 0:
        raise RuntimeError(r.stderr.strip() or "git ls-remote failed")
    names = []
    for line in r.stdout.splitlines():
        parts = line.split()
        if len(parts) < 2:
            continue
        ref = parts[1]
        if ref.startswith("refs/tags/"):
            ref = ref[len("refs/tags/"):]
        if ref.endswith("^{}"):
            ref = ref[:-3]
        if ref and ref not in names:
            names.append(ref)
    return names


def highest_origin(names, prefix):
    best = None
    for name in names:
        if not name.startswith(prefix):
            continue
        suffix = name[len(prefix):]
        m = STRICT_RE.match(suffix)
        if not m:
            continue
        v = (int(m.group(1)), int(m.group(2)), int(m.group(3)))
        if best is None or v > best:
            best = v
    return best


def ensure_candidate_not_on_origin(candidate_tag, origin_names):
    if candidate_tag in origin_names:
        raise ValueError(f"candidate tag already exists on origin: {candidate_tag}")


def version_file(repo, row):
    return Path(repo) / "dev-tools" / row[0] / row[1] / "__init__.py"


def test_file(repo, row):
    return Path(repo) / "dev-tools" / row[0] / "tests" / "test.sh"


def read_tree_version(repo, row):
    text = version_file(repo, row).read_text()
    matches = VERSION_RE.findall(text)
    if len(matches) != 1:
        raise ValueError(
            f"expected one __version__ line in dev-tools/{row[0]}/{row[1]}/__init__.py, found {len(matches)}"
        )
    return parse_version(matches[0])


def rewritten_init(old_text, tree, candidate):
    new, n = VERSION_RE.subn(
        lambda m: m.group(0).replace(f'"{format_version(tree)}"', f'"{format_version(candidate)}"'),
        old_text, count=1,
    )
    if n != 1:
        raise ValueError("could not rewrite __version__")
    return new


def rewritten_test(old_text, tree, candidate):
    tree_s = f'"{format_version(tree)}"'
    cand_s = f'"{format_version(candidate)}"'
    out = []
    for line in old_text.splitlines(keepends=True):
        if "version" in line.lower():
            line = line.replace(tree_s, cand_s)
        out.append(line)
    return "".join(out)


def print_plan(row, bump, highest, candidate, execute):
    prefix = f"{row[0]}-v"
    cand_s = format_version(candidate)
    tag = f"{prefix}{cand_s}"
    lines = [
        f"tool: {row[0]}",
        f"bump: {bump}",
        f"from: {prefix + format_version(highest) if highest is not None else 'none'}",
        f"to: {tag}",
        f"version-from: {format_version(highest) if highest is not None else '0.0.0'}",
        f"version-to: {cand_s}",
        f"tag: {tag}",
        "files:",
        f"  dev-tools/{row[0]}/{row[1]}/__init__.py",
        f"  dev-tools/{row[0]}/tests/test.sh",
        f"tests: bash dev-tools/{row[0]}/tests/test.sh",
        f"commit: release({row[0]}): v{cand_s}",
        f"mode: {'execute' if execute else 'dry-run'}",
    ]
    print("\n".join(lines))


def run_step(repo, *args):
    r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(r.stderr.strip() or f"git {' '.join(args)} failed")
    return r.stdout.strip()


def main(argv=None):
    parser = argparse.ArgumentParser(prog="release_tool.py")
    parser.add_argument("tool", choices=[r[0] for r in TOOLS])
    parser.add_argument("--bump", required=True, choices=["patch", "minor", "major"])
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--repo", default=str(Path(__file__).resolve().parent.parent))
    args = parser.parse_args(argv)
    repo = Path(args.repo)
    row = next(r for r in TOOLS if r[0] == args.tool)
    try:
        names = origin_tag_names(repo)
        highest = highest_origin(names, f"{row[0]}-v")
        base = highest if highest is not None else (0, 0, 0)
        candidate = bump_version(base, args.bump)
        tree = read_tree_version(repo, row)
        init_path = version_file(repo, row)
        tst_path = test_file(repo, row)
        init_old = init_path.read_text()
        test_old = tst_path.read_text()
        init_new = rewritten_init(init_old, tree, candidate)
        test_new = rewritten_test(test_old, tree, candidate)
    except (RuntimeError, ValueError, OSError) as e:
        print(str(e), file=sys.stderr)
        return 2
    tag = f"{row[0]}-v{format_version(candidate)}"
    try:
        ensure_candidate_not_on_origin(tag, names)
    except ValueError as e:
        print(str(e), file=sys.stderr)
        return 2
    if not args.execute:
        print_plan(row, args.bump, highest, candidate, False)
        return 0
    status = subprocess.run(
        ["git", "-C", str(repo), "status", "--porcelain"],
        capture_output=True, text=True,
    )
    if status.returncode != 0:
        print(status.stderr.strip() or "git status failed", file=sys.stderr)
        return 2
    if status.stdout.strip():
        print("dirty tree: refusing to execute with uncommitted changes", file=sys.stderr)
        return 2
    if tree > candidate:
        highest_tag = f"{row[0]}-v{format_version(highest)}" if highest is not None else "none"
        print(f"tree version {format_version(tree)} is ahead of candidate {tag} (highest origin tag: {highest_tag})", file=sys.stderr)
        return 2
    init_written = False
    try:
        saved_init = init_path.read_bytes()
        saved_test = tst_path.read_bytes()
        init_path.write_text(init_new)
        init_written = True
        tst_path.write_text(test_new)
    except OSError as e:
        if init_written:
            try:
                init_path.write_bytes(saved_init)
            except OSError as restore_e:
                print(str(restore_e), file=sys.stderr)
        print(str(e), file=sys.stderr)
        return 2
    r = subprocess.run(["bash", f"dev-tools/{row[0]}/tests/test.sh"], cwd=str(repo))
    if r.returncode != 0:
        try:
            init_path.write_bytes(saved_init)
            tst_path.write_bytes(saved_test)
        except OSError as e:
            print(str(e), file=sys.stderr)
        print(f"tool tests failed: bash dev-tools/{row[0]}/tests/test.sh", file=sys.stderr)
        return 3
    try:
        run_step(repo, "add", str(init_path.relative_to(repo)), str(tst_path.relative_to(repo)))
        run_step(repo, "commit", "-q", "-m", f"release({row[0]}): v{format_version(candidate)}")
        existing = run_step(repo, "tag", "--list", tag)
        if existing:
            run_step(repo, "tag", "-d", tag)
        run_step(repo, "tag", tag)
        commit_hash = run_step(repo, "rev-parse", "HEAD")
        try:
            run_step(repo, "push", "origin", tag)
        except RuntimeError as e:
            print(f"push failed for tag {tag} at commit {commit_hash}: {e}", file=sys.stderr)
            return 2
    except RuntimeError as e:
        print(str(e), file=sys.stderr)
        return 2
    print_plan(row, args.bump, highest, candidate, True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
