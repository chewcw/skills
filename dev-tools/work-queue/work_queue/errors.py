"""The exit paths, with the exit codes the README documents.

No tracker import: gate logic and artefact logic refuse through here too.
"""

import sys


def die(msg):
    """A refusal. The caller asked for something the queue will not do. Exit 1."""
    print(f"error: {msg}", file=sys.stderr)
    raise SystemExit(1)


def envfail(msg):
    """The environment cannot serve the request: no tracker, no auth, no repo. Exit 2."""
    print(f"error: {msg}", file=sys.stderr)
    raise SystemExit(2)

def envfail_run(msg, args, result):
    """An exit-2 failure caused by a gh call, keeping gh's own words for the reader."""
    invocation = " ".join(["gh"] + [str(a) for a in args])
    print(f"error: {msg}; `{invocation}` exit status {result.returncode}", file=sys.stderr)
    lines = (result.stderr or "").rstrip("\n").splitlines()
    for line in lines or ["(gh printed nothing on stderr)"]:
        print(f"  {line}", file=sys.stderr)
    raise SystemExit(2)


def drift(msg):
    """A write did not land, or the tracker disagrees with the artefacts. Exit 3."""
    print(f"drift: {msg}", file=sys.stderr)
    raise SystemExit(3)


def warn(msg):
    """Not a refusal. Something is worth printing and the run continues."""
    print(f"warn: {msg}", file=sys.stderr)
