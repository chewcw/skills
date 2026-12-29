#!/usr/bin/env python3
"""Answer which origin release tag contains a commit.

Exit 0 when an answer printed. Exit 2 when the checker cannot run.
"""

from __future__ import annotations

import argparse
import fnmatch
import json
import re
import subprocess
import sys
from pathlib import Path


def _git(repo, *args):
    return subprocess.run(
        ["git", "-C", str(repo), *args], capture_output=True, text=True
    )


def version_key(version):
    return tuple(int(run) for run in re.findall(r"\d+", version))


def print_unknown(reason, commit_sha=None, release_text="none", tag=None,
                  version=None, range_commits=None):
    print(f"UNKNOWN {reason}")
    if tag is not None:
        print(f"tag: {tag}")
    if version is not None:
        print(f"version: {version}")
    if commit_sha is not None:
        print(f"commit: {commit_sha}")
    if range_commits is not None:
        print(f"range-commits: {range_commits}")
    print(f"release-command: {release_text}")
    return 0


def origin_tags(repo, prefix):
    result = _git(repo, "ls-remote", "--tags", "origin")
    if result.returncode != 0:
        return None
    tags = {}
    for line in result.stdout.splitlines():
        sha, tab, ref = line.partition("\t")
        if not tab or not ref.startswith("refs/tags/"):
            continue
        name = ref[len("refs/tags/"):]
        peeled = name.endswith("^{}")
        if peeled:
            name = name[:-3]
        if not name.startswith(prefix):
            continue
        if peeled or name not in tags:
            tags[name] = {
                "tag": name,
                "version": name[len(prefix):],
                "sha": sha.strip(),
            }
    return list(tags.values())


def ensure_object(repo, tag, sha):
    spec = f"{sha}^{{commit}}"
    if _git(repo, "cat-file", "-e", spec).returncode == 0:
        return True
    _git(repo, "fetch", "-q", "origin", f"refs/tags/{tag}")
    return _git(repo, "cat-file", "-e", spec).returncode == 0


def is_ancestor(repo, ancestor, descendant):
    result = _git(repo, "merge-base", "--is-ancestor", ancestor, descendant)
    if result.returncode == 0:
        return True
    if result.returncode == 1:
        return False
    raise RuntimeError(
        f"git merge-base --is-ancestor failed: {result.stderr.strip()}"
    )


def rev_count(repo, spec):
    result = _git(repo, "rev-list", "--count", spec)
    if result.returncode != 0:
        raise RuntimeError(f"git rev-list --count {spec} failed: {result.stderr.strip()}")
    return int(result.stdout.strip())


def _pick(candidates):
    smallest = min(item[0] for item in candidates)
    tied = [item for item in candidates if item[0] == smallest]
    return max(tied, key=lambda item: (item[1], item[2]["tag"]))


def load_policy(path):
    try:
        data = json.loads(Path(path).read_text())
    except (OSError, ValueError):
        data = None
    keys = ("tag_prefix", "version_file_pattern", "release_command")
    if not isinstance(data, dict) or any(k in data and not isinstance(data[k], str) for k in keys):
        print(f"error: invalid policy file: {path}", file=sys.stderr)
        return None
    return data


def matches(path, pattern):
    return fnmatch.fnmatch(path, pattern) or fnmatch.fnmatch(path, "*/" + pattern) or fnmatch.fnmatch(Path(path).name, pattern)


def version_at(repo, commit_sha, pattern):
    r = _git(repo, "ls-tree", "-r", "--name-only", commit_sha)
    hits = sorted(p for p in r.stdout.splitlines() if matches(p, pattern)) if r.returncode == 0 else []
    if not hits:
        return None
    shown = _git(repo, "show", f"{commit_sha}:{hits[0]}")
    found = re.search(r"\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.-]+)?|\d+\.\d+", shown.stdout) if shown.returncode == 0 else None
    return found.group(0) if found else None


def changed_files(repo, commit_sha):
    parents = _git(repo, "rev-list", "--parents", "-n", "1", commit_sha).stdout.split()
    if len(parents) < 2:
        r = _git(repo, "ls-tree", "-r", "--name-only", commit_sha)
    else:
        r = _git(repo, "diff", "--name-only", parents[1], commit_sha)
    return r.stdout.splitlines() if r.returncode == 0 else []


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", default=".")
    parser.add_argument("--commit", default="HEAD")
    parser.add_argument("--tag-prefix", default=None)
    parser.add_argument("--version-file-pattern", default=None)
    parser.add_argument("--release-command", default=None)
    parser.add_argument("--policy", default=None)
    args = parser.parse_args(argv)

    policy = {}
    if args.policy:
        loaded = load_policy(args.policy)
        if loaded is None:
            return 2
        policy = loaded
    tag_prefix = args.tag_prefix if args.tag_prefix is not None else policy.get("tag_prefix")
    pattern = args.version_file_pattern if args.version_file_pattern is not None else policy.get("version_file_pattern")
    release_command = args.release_command if args.release_command is not None else policy.get("release_command")

    if _git(args.repo, "rev-parse", "--git-dir").returncode != 0:
        print(f"error: not a git repository: {args.repo}", file=sys.stderr)
        return 2
    resolved = _git(args.repo, "rev-parse", "--verify", f"{args.commit}^{{commit}}")
    if resolved.returncode != 0:
        print(f"error: unknown commit: {args.commit}", file=sys.stderr)
        return 2
    commit_sha = resolved.stdout.strip()
    release_text = release_command or "none"

    if not tag_prefix:
        return print_unknown("no-project-policy", commit_sha, release_text)

    try:
        found = origin_tags(args.repo, tag_prefix)
        if found is None:
            return print_unknown("no-origin", commit_sha, release_text)
        kept = [
            entry for entry in found
            if ensure_object(args.repo, entry["tag"], entry["sha"])
        ]

        candidates = []
        for entry in kept:
            if is_ancestor(args.repo, commit_sha, entry["sha"]):
                count = rev_count(args.repo, f"{commit_sha}..{entry['sha']}")
                candidates.append((count, version_key(entry["version"]), entry))
        if not candidates:
            return print_unknown("no-matching-origin-tag", commit_sha, release_text)
        _, _, candidate = _pick(candidates)
        if pattern and version_at(args.repo, candidate["sha"], pattern) != candidate["version"]:
            return print_unknown("version-file-mismatch", commit_sha, release_text)

        previous = []
        for entry in kept:
            if entry["tag"] == candidate["tag"]:
                continue
            if is_ancestor(args.repo, entry["sha"], candidate["sha"]):
                count = rev_count(args.repo, f"{entry['sha']}..{candidate['sha']}")
                if count > 0:
                    previous.append((count, version_key(entry["version"]), entry))
        prev_tag = _pick(previous)[2] if previous else None
    except RuntimeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if prev_tag is not None:
        range_spec = f"{prev_tag['sha']}..{candidate['sha']}"
    else:
        range_spec = candidate["sha"]
    listing = _git(args.repo, "rev-list", "--first-parent", range_spec)
    if listing.returncode != 0:
        print(
            f"error: git rev-list --first-parent {range_spec} failed: "
            f"{listing.stderr.strip()}",
            file=sys.stderr,
        )
        return 2
    range_shas = [
        sha for sha in listing.stdout.split()
        if sha != candidate["sha"]
    ]
    counted = []
    for sha in range_shas:
        if sha == candidate["sha"]:
            continue
        if pattern:
            files = changed_files(args.repo, sha)
            if files and all(matches(p, pattern) for p in files):
                continue
        counted.append(sha)
    range_commits = len(counted)

    if range_commits == 0:
        return print_unknown(
            "no-work-commits-in-release", commit_sha, release_text,
            tag=candidate["tag"], version=candidate["version"],
            range_commits=range_commits,
        )
    verdict = "DEDICATED" if range_commits == 1 else "BUNDLED"
    print(f"{verdict} {candidate['tag']} {candidate['version']}")
    print(f"tag: {candidate['tag']}")
    print(f"version: {candidate['version']}")
    print(f"commit: {commit_sha}")
    print(f"range-commits: {range_commits}")
    print(f"release-command: {release_text}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
