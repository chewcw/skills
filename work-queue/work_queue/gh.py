"""Every call to `gh` goes through this module.

The transport is the `gh` CLI, not the REST API: authentication is already solved
there, and the test suite proves the tool by putting a fake `gh` on PATH.
"""

import json
import os
import shutil
import subprocess
import sys

QUEUE_REPO = os.environ.get("GH_REPO", "")


def die(msg):
    print(f"error: {msg}", file=sys.stderr)
    raise SystemExit(1)


def envfail(msg):
    print(f"error: {msg}", file=sys.stderr)
    raise SystemExit(2)


def drift(msg):
    print(f"drift: {msg}", file=sys.stderr)
    raise SystemExit(3)


def warn(msg):
    print(f"warn: {msg}", file=sys.stderr)


def run(args):
    """Run gh and capture it. Never raises on a non-zero exit; the caller decides."""
    return subprocess.run(["gh"] + [str(a) for a in args], capture_output=True, text=True)


def out(args):
    """Stdout of a successful call, without the trailing newline. Empty on failure."""
    r = run(args)
    if r.returncode != 0:
        return ""
    return r.stdout.rstrip("\n")


def ghm(args, dry):
    """The only path a mutating call takes, so --dry-run cannot be forgotten."""
    if dry:
        print("would: gh " + " ".join(str(a) for a in args), file=sys.stderr)
        return None
    return run(args)


def need_gh():
    global QUEUE_REPO
    if shutil.which("gh") is None:
        envfail("gh is not installed. Write the artefacts only.")
    if run(["auth", "status"]).returncode != 0:
        envfail("gh is not authenticated. Write the artefacts only.")
    if not QUEUE_REPO:
        QUEUE_REPO = out(["repo", "view", "--json", "nameWithOwner", "--jq", ".nameWithOwner"])
        if not QUEUE_REPO:
            envfail("no GitHub repo resolved. Write the artefacts only.")
    return QUEUE_REPO


def json_of(args):
    """Parse a gh call that returns JSON. An empty list on failure, never a traceback."""
    r = run(args)
    if r.returncode != 0:
        return []
    try:
        return json.loads(r.stdout or "[]")
    except ValueError:
        return []
