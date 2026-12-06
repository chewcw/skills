"""The command line: one kind in, one absolute directory out."""

import os
import sys

from . import __version__, paths

USAGE = """usage: ai-path <kind>
       ai-path docs
       ai-path --version

Kinds are listed by `ai-path docs`."""


def die(msg, code=1):
    print(f"error: {msg}", file=sys.stderr)
    return code


def cmd_docs():
    for kind in paths.kind_names():
        default, writer, reader = paths.KINDS[kind]
        print(f"{kind}\t{default}\t{writer}\t{reader}")
    return 0


def cmd_kind(kind, args):
    if args:
        return die(f"unknown option: {args[0]}")
    if kind not in paths.KINDS:
        return die(f"unknown kind: {kind}. Run `ai-path docs` to see them.")
    root = ""
    if kind != "scratch":
        found = paths.git_root()
        if not found:
            return die("not a git repository; run this inside a checkout", 2)
        root = os.path.realpath(found)
    directory = paths.directory(root, kind)
    directory.mkdir(parents=True, exist_ok=True)
    print(directory.as_posix())
    return 0


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    if not args:
        print(USAGE, file=sys.stderr)
        return 1
    if args[0] in ("-h", "--help"):
        print(USAGE)
        return 0
    if args[0] == "--version":
        print(__version__)
        return 0
    sub = args[0]
    rest = args[1:]
    if sub == "docs":
        return cmd_docs()
    return cmd_kind(sub, rest)
