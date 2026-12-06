"""The command line: one kind in, one absolute directory out."""

import os
import sys
from pathlib import PurePath

from . import __version__, config, paths


def usage():
    return "\n".join(
        [
            "usage: ai-path <kind>",
            "       ai-path env",
            "       ai-path docs",
            "       ai-path --version",
            "",
            "kinds: " + ", ".join(paths.kind_names()),
        ]
    )


def die(msg, code=1):
    print(f"error: {msg}", file=sys.stderr)
    return code


def opt(args, name, default=None):
    value = default
    i = 0
    while i < len(args):
        if args[i] == name:
            value = args[i + 1] if i + 1 < len(args) else None
            i += 2
            continue
        i += 1
    return value


def safe_name(name):
    """One path segment, or empty when the name would leave the directory."""
    if not name or name in (".", ".."):
        return ""
    parts = PurePath(name).parts
    if len(parts) != 1 or PurePath(name).is_absolute():
        return ""
    return name


def cmd_env(args):
    if args:
        return die(f"unknown option: {args[0]}")
    found = paths.git_root()
    if not found:
        return die("not a git repository; run this inside a checkout", 2)
    root = os.path.realpath(found)
    for key, variable in config.ENV_KEYS.items():
        if key in paths.KINDS:
            print(f"{variable}={paths.directory(root, key).as_posix()}")
        elif key == "plan_index":
            print(f"{variable}={config.setting(root, key, paths.PLAN_INDEX)}")
        elif key == "seal":
            print(f"{variable}={config.setting(root, key, paths.SEAL)}")
    return 0


def cmd_docs():
    for kind in paths.kind_names():
        default, writer, reader = paths.KINDS[kind]
        print(f"{kind}\t{default}\t{writer}\t{reader}")
    return 0


def cmd_kind(kind, args):
    name = opt(args, "--name", "") or ""
    given_root = opt(args, "--root", "") or ""
    known = {"--name", name, "--root", given_root}
    for a in args:
        if a not in known:
            return die(f"unknown option: {a}")
    if kind not in paths.KINDS:
        return die(f"unknown kind: {kind}. Run `ai-path docs` to see them.")
    safe = ""
    if name:
        safe = safe_name(name)
        if not safe:
            return die(f"--name must be one path segment: {name}")
    root = ""
    if kind != "scratch":
        if given_root:
            root = os.path.realpath(os.path.expanduser(given_root))
        else:
            found = paths.git_root()
            if not found:
                return die("not a git repository; run this inside a checkout", 2)
            root = os.path.realpath(found)
    directory = paths.directory(root, kind, safe, config.shared(root) if root else True)
    directory.mkdir(parents=True, exist_ok=True)
    print(directory.as_posix())
    return 0


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    if not args:
        print(usage(), file=sys.stderr)
        return 1
    if args[0] in ("-h", "--help"):
        print(usage())
        return 0
    if args[0] == "--version":
        print(__version__)
        return 0
    sub = args[0]
    rest = args[1:]
    if sub == "docs":
        return cmd_docs()
    if sub == "env":
        return cmd_env(rest)
    return cmd_kind(sub, rest)
