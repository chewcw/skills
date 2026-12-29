#!/usr/bin/env python3
"""Answer which origin release tag contains a commit.

Exit 0 when an answer printed. Exit 2 when the checker cannot run.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys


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


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", default=".")
    parser.add_argument("--commit", default="HEAD")
    parser.add_argument("--tag-prefix", default=None)
    parser.add_argument("--version-file-pattern", default=None)
    parser.add_argument("--release-command", default=None)
    args = parser.parse_args(argv)

    if _git(args.repo, "rev-parse", "--git-dir").returncode != 0:
        print(f"error: not a git repository: {args.repo}", file=sys.stderr)
        return 2
    resolved = _git(args.repo, "rev-parse", "--verify", f"{args.commit}^{{commit}}")
    if resolved.returncode != 0:
        print(f"error: unknown commit: {args.commit}", file=sys.stderr)
        return 2
    commit_sha = resolved.stdout.strip()
    release_text = args.release_command or "none"

    if not args.tag_prefix:
        return print_unknown("no-project-policy", commit_sha, release_text)

    try:
        found = origin_tags(args.repo, args.tag_prefix)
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
    range_commits = len(range_shas)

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
