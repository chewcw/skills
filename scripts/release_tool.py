#!/usr/bin/env python3
"""Release one dev-tool by hand steps. Dry-run is the default."""
from __future__ import annotations
import argparse
import json
import os
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

TOOLS = [
    ("ai-path", "ai_path", "chewcw-ai-path", "release-ai-path.yml", "dev-tools/ai-path/ai_path/__init__.py"),
    ("artefact", "artefact", "chewcw-artefact", "release-artefact.yml", "dev-tools/artefact/artefact/__init__.py"),
    ("skill-msg", "skill_msg", "chewcw-skill-msg", "release-skill-msg.yml", "dev-tools/skill-msg/skill_msg/__init__.py"),
    ("ste-lint", "ste_lint", "chewcw-ste-lint", "release-ste-lint.yml", "dev-tools/ste-lint/ste_lint/__init__.py"),
    ("work-queue", "work_queue", "chewcw-work-queue", "release-work-queue.yml", "dev-tools/work-queue/work_queue/__init__.py"),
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


def remote_default_branch(repo):
    r = subprocess.run(
        ["git", "-C", str(repo), "ls-remote", "--symref", "origin", "HEAD"],
        capture_output=True, text=True,
    )
    if r.returncode != 0:
        return None
    for line in r.stdout.splitlines():
        parts = line.split()
        if len(parts) >= 2 and parts[0] == "ref:" and parts[1].startswith("refs/heads/"):
            return parts[1][len("refs/heads/"):]
    return None


def remote_tag_commit(repo, tag):
    r = subprocess.run(
        ["git", "-C", str(repo), "ls-remote", "origin", f"refs/tags/{tag}", f"refs/tags/{tag}^{{}}"],
        capture_output=True, text=True,
    )
    if r.returncode != 0:
        raise RuntimeError(r.stderr.strip() or "git ls-remote failed")
    direct = ""
    peeled = ""
    for line in r.stdout.splitlines():
        parts = line.split()
        if len(parts) < 2:
            continue
        if parts[1].endswith("^{}"):
            peeled = parts[0]
        elif parts[1] == f"refs/tags/{tag}":
            direct = parts[0]
    return peeled or direct


def ensure_candidate_not_on_origin(candidate_tag, origin_names):
    if candidate_tag in origin_names:
        raise ValueError(f"candidate tag already exists on origin: {candidate_tag}")


def version_file(repo, row):
    return Path(repo) / row[4]


def checker_path(repo):
    return Path(repo) / "skills/ship/release/scripts/check_release_tag.py"
def run_checker(repo, row, mode_args):
    checker = checker_path(repo)
    if not checker.is_file():
        print(f"checker not found: {checker}", file=sys.stderr)
        return 2
    r = subprocess.run(
        [sys.executable, str(checker), "--repo", str(repo), "--tag-prefix", f"{row[0]}-v",
         "--version-file-pattern", row[4], *mode_args],
        capture_output=True, text=True,
    )
    if r.returncode != 0:
        print((r.stderr or r.stdout).strip(), file=sys.stderr)
        return 2
    print(r.stdout.strip())
    return 0


def test_file(repo, row):
    return Path(repo) / "dev-tools" / row[0] / "tests" / "test.sh"


def read_tree_version(repo, row):
    text = version_file(repo, row).read_text()
    matches = VERSION_RE.findall(text)
    if len(matches) != 1:
        raise ValueError(
            f"expected one __version__ line in {row[4]}, found {len(matches)}"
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


def gh_bin():
    return os.environ.get("RELEASE_TOOL_GH_BIN") or "gh"


def workflow_run_value(row, repo=None):
    try:
        r = subprocess.run(
            [gh_bin(), "run", "list", "--workflow", row[3], "--limit", "1", "--json", "status,conclusion"],
            capture_output=True, text=True, timeout=30, cwd=str(repo) if repo is not None else None,
        )
        if r.returncode != 0:
            return "unknown"
        data = json.loads(r.stdout)
        if not isinstance(data, list) or not data or not isinstance(data[0], dict):
            return "unknown"
        status = data[0].get("status")
        if not status or not isinstance(status, str):
            return "unknown"
        conclusion = data[0].get("conclusion")
        if conclusion:
            return f"{status}/{conclusion}"
        return status
    except Exception:
        return "unknown"


def pypi_latest_value(dist):
    try:
        template = os.environ.get("RELEASE_TOOL_PYPI_INDEX_URL") or "https://pypi.org/pypi/{dist}/json"
        url = template.replace("{dist}", dist)
        with urllib.request.urlopen(url, timeout=30) as resp:
            data = json.loads(resp.read())
        version = data["info"]["version"]
        if not version or not isinstance(version, str):
            return "unknown"
        return version
    except Exception:
        return "unknown"


def status_lines(repo, row, names=None):
    if names is None:
        names = origin_tag_names(repo)
    prefix = f"{row[0]}-v"
    highest = highest_origin(names, prefix)
    base = highest if highest is not None else (0, 0, 0)
    tree = read_tree_version(repo, row)
    return [
        f"tool: {row[0]}",
        f"version: {format_version(tree)}",
        f"highest-origin-tag: {prefix + format_version(highest) if highest is not None else 'none'}",
        f"next-patch: {prefix}{format_version(bump_version(base, 'patch'))}",
        f"next-minor: {prefix}{format_version(bump_version(base, 'minor'))}",
        f"next-major: {prefix}{format_version(bump_version(base, 'major'))}",
        f"workflow: {row[3]}",
        f"workflow-run: {workflow_run_value(row, repo)}",
        f"pypi-latest: {pypi_latest_value(row[2])}",
    ]


def resolve_issue_commit(issue, repo=None):
    try:
        r = subprocess.run(
            [gh_bin(), "issue", "view", str(issue), "--json", "closedByPullRequestsReferences"],
            capture_output=True, text=True, timeout=30, cwd=str(repo) if repo is not None else None,
        )
        if r.returncode != 0:
            return None, "gh-resolution-failed"
        data = json.loads(r.stdout)
        if not isinstance(data, dict):
            return None, "gh-resolution-failed"
        refs = data.get("closedByPullRequestsReferences")
        if not isinstance(refs, list):
            return None, "gh-resolution-failed"
        if not refs:
            return None, "no-commit-for-issue"
        first = refs[0]
        if not isinstance(first, dict) or first.get("number") is None:
            return None, "gh-resolution-failed"
        number = first["number"]
        r2 = subprocess.run(
            [gh_bin(), "pr", "view", str(number), "--json", "mergeCommit"],
            capture_output=True, text=True, timeout=30, cwd=str(repo) if repo is not None else None,
        )
        if r2.returncode != 0:
            return None, "gh-resolution-failed"
        data2 = json.loads(r2.stdout)
        if not isinstance(data2, dict):
            return None, "gh-resolution-failed"
        merge = data2.get("mergeCommit")
        if merge is None:
            return None, "no-commit-for-issue"
        if not isinstance(merge, dict):
            return None, "gh-resolution-failed"
        oid = merge.get("oid")
        if not oid:
            return None, "no-commit-for-issue"
        return oid, ""
    except Exception:
        return None, "gh-resolution-failed"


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
        f"  {row[4]}",
        f"  dev-tools/{row[0]}/tests/test.sh",
        f"tests: bash dev-tools/{row[0]}/tests/test.sh",
        f"commit: release({row[0]}): v{cand_s}",
        f"mode: {'execute' if execute else 'dry-run'}",
    ]
    print("\n".join(lines))


def restore_pair(init_path, tst_path, saved_init, saved_test):
    try:
        init_path.write_bytes(saved_init)
    except OSError as e:
        print(str(e), file=sys.stderr)
    try:
        tst_path.write_bytes(saved_test)
    except OSError as e:
        print(str(e), file=sys.stderr)


def run_step(repo, *args):
    try:
        r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True)
    except OSError as e:
        raise RuntimeError(f"git {' '.join(args)} failed: {e}") from e
    if r.returncode != 0:
        raise RuntimeError(r.stderr.strip() or f"git {' '.join(args)} failed")
    return r.stdout.strip()


def main(argv=None):
    parser = argparse.ArgumentParser(prog="release_tool.py")
    parser.add_argument("tool", nargs="?", choices=[r[0] for r in TOOLS])
    parser.add_argument("--bump", choices=["patch", "minor", "major"])
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--status", action="store_true")
    parser.add_argument("--for-issue", dest="for_issue", default=None)
    parser.add_argument("--preflight", action="store_true")
    parser.add_argument("--repo", default=str(Path(__file__).resolve().parent.parent))
    args = parser.parse_args(argv)
    repo = Path(args.repo)
    if args.status and args.for_issue is not None:
        parser.error("--status and --for-issue cannot be used together")
    if args.status:
        if args.bump:
            parser.error("--bump cannot be used with --status")
        if args.execute:
            parser.error("--execute cannot be used with --status")
        if args.preflight:
            parser.error("--preflight cannot be used with --status")
        rows = [r for r in TOOLS if r[0] == args.tool] if args.tool else list(TOOLS)
        try:
            names = origin_tag_names(repo)
            blocks = [status_lines(repo, r, names) for r in rows]
        except (RuntimeError, ValueError, OSError) as e:
            print(str(e), file=sys.stderr)
            return 2
        print("\n\n".join("\n".join(block) for block in blocks))
        return 0
    if args.for_issue is not None:
        if args.tool is not None:
            parser.error("--for-issue does not take a tool")
        if args.bump:
            parser.error("--bump cannot be used with --for-issue")
        if args.execute:
            parser.error("--execute cannot be used with --for-issue")
        if args.preflight:
            parser.error("--preflight cannot be used with --for-issue")
        sha, reason = resolve_issue_commit(args.for_issue, repo)
        if sha is None:
            print(f"issue: {args.for_issue}")
            print(f"UNKNOWN {reason}")
            return 0
        checker = repo / "skills/ship/ship/scripts/verify_release.py"
        if not checker.is_file():
            print(f"checker not found: {checker}", file=sys.stderr)
            return 2
        tool_lines = []
        for r in TOOLS:
            cr = subprocess.run(
                [sys.executable, str(checker), "--repo", str(repo), "--commit", sha,
                 "--tag-prefix", f"{r[0]}-v",
                 "--version-file-pattern", f"dev-tools/{r[0]}/*/__init__.py"],
                capture_output=True, text=True,
            )
            if cr.returncode != 0:
                print(cr.stderr.strip() or cr.stdout.strip() or "checker failed", file=sys.stderr)
                return 2
            lines_out = cr.stdout.splitlines()
            if not lines_out:
                print("checker produced no output", file=sys.stderr)
                return 2
            tool_lines.append(f"{r[0]}: {lines_out[0]}")
        print(f"issue: {args.for_issue}")
        print(f"commit: {sha}")
        for line in tool_lines:
            print(line)
        return 0
    if args.tool is None:
        parser.error("tool is required in release mode")
    if not args.bump:
        parser.error("--bump is required in release mode")
    if args.preflight and args.execute:
        parser.error("--preflight cannot be used with --execute")
    row = next(r for r in TOOLS if r[0] == args.tool)
    if run_checker(repo, row, ["--preflight", "--bump", args.bump]) != 0:
        return 2
    if args.preflight:
        return 0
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
    if tree > candidate:
        highest_tag = f"{row[0]}-v{format_version(highest)}" if highest is not None else "none"
        print(f"tree version {format_version(tree)} is ahead of candidate {tag} (highest origin tag: {highest_tag})", file=sys.stderr)
        return 2
    if not args.execute:
        print_plan(row, args.bump, highest, candidate, False)
        return 0
    try:
        status = subprocess.run(
            ["git", "-C", str(repo), "status", "--porcelain"],
            capture_output=True, text=True,
        )
    except OSError as e:
        print(str(e), file=sys.stderr)
        return 2
    if status.returncode != 0:
        print(status.stderr.strip() or "git status failed", file=sys.stderr)
        return 2
    if status.stdout.strip():
        print("dirty tree: refusing to execute with uncommitted changes", file=sys.stderr)
        return 2
    try:
        current_branch = run_step(repo, "rev-parse", "--abbrev-ref", "HEAD")
    except RuntimeError as e:
        print(str(e), file=sys.stderr)
        return 2
    default_branch = remote_default_branch(repo)
    if default_branch is None:
        print("cannot discover remote default branch", file=sys.stderr)
        return 2
    if current_branch != default_branch:
        print(f"refusing to execute: HEAD is on {current_branch}, not remote default branch {default_branch}", file=sys.stderr)
        return 2
    written = False
    saved_init = None
    saved_test = None
    try:
        saved_init = init_path.read_bytes()
        saved_test = tst_path.read_bytes()
        written = True
        init_path.write_text(init_new)
        tst_path.write_text(test_new)
    except OSError as e:
        if written and saved_init is not None and saved_test is not None:
            restore_pair(init_path, tst_path, saved_init, saved_test)
        print(str(e), file=sys.stderr)
        return 2
    try:
        r = subprocess.run(["bash", f"dev-tools/{row[0]}/tests/test.sh"], cwd=str(repo))
    except OSError as e:
        restore_pair(init_path, tst_path, saved_init, saved_test)
        print(str(e), file=sys.stderr)
        return 2
    if r.returncode != 0:
        restore_pair(init_path, tst_path, saved_init, saved_test)
        print(f"tool tests failed: bash dev-tools/{row[0]}/tests/test.sh", file=sys.stderr)
        return 3
    try:
        run_step(repo, "add", str(init_path.relative_to(repo)), str(tst_path.relative_to(repo)))
        run_step(repo, "commit", "-q", "-m", f"release({row[0]}): v{format_version(candidate)}")
        branch = run_step(repo, "rev-parse", "--abbrev-ref", "HEAD")
        if branch == "HEAD":
            raise RuntimeError("detached HEAD: refusing to push a release branch")
        run_step(repo, "push", "origin", branch)
        run_step(repo, "tag", tag)
        commit_hash = run_step(repo, "rev-parse", "HEAD")
        try:
            run_step(repo, "push", "origin", tag)
        except RuntimeError as e:
            print(f"push failed for tag {tag} at commit {commit_hash}: {e}", file=sys.stderr)
            return 2
        remote_sha = remote_tag_commit(repo, tag)
        if remote_sha != commit_hash:
            print(f"remote tag {tag} points at {remote_sha or 'nothing'}, expected {commit_hash}", file=sys.stderr)
            return 2
    except RuntimeError as e:
        print(str(e), file=sys.stderr)
        return 2
    print_plan(row, args.bump, highest, candidate, True)
    try:
        snapshot = status_lines(repo, row)
    except Exception:
        snapshot = [
            f"tool: {row[0]}",
            "version: unknown",
            "highest-origin-tag: unknown",
            "next-patch: unknown",
            "next-minor: unknown",
            "next-major: unknown",
            f"workflow: {row[3]}",
            "workflow-run: unknown",
            "pypi-latest: unknown",
        ]
    print("\n".join(snapshot))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
