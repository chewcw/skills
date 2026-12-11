"""The command line: one kind in, one absolute directory out."""

import sys
from pathlib import PurePath

from . import __version__, config, paths, project, store, write


def usage():
    return "\n".join(
        [
            "usage: ai-path <kind> [--name NAME] [--root DIR] [--project NAME|PATH]",
            "       ai-path project [--project NAME|PATH] [--root DIR]",
            "       ai-path env",
            "       ai-path docs",
            "       ai-path put <kind> --name NAME [--force] [--project NAME|PATH] [--root DIR]",
            "       ai-path get <kind> --name NAME [--project NAME|PATH] [--root DIR]",
            "       ai-path list <kind> [--project NAME|PATH] [--root DIR]",
            "       ai-path address <kind> [--project NAME|PATH] [--root DIR]",
            "       ai-path ai-write <kind> --name FILE [--field KEY=VALUE]... [--force]",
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


def opts_all(args, name):
    values = []
    i = 0
    while i < len(args):
        if args[i] == name:
            if i + 1 < len(args):
                values.append(args[i + 1])
            i += 2
            continue
        i += 1
    return values


def safe_name(name):
    """One path segment, or empty when the name would leave the directory."""
    if not name or name in (".", ".."):
        return ""
    parts = PurePath(name).parts
    if len(parts) != 1 or PurePath(name).is_absolute():
        return ""
    return name


def resolve_project(args):
    """(project, code). --root is an alias for an absolute --project. Both is refused."""
    explicit = opt(args, "--project", "") or ""
    given_root = opt(args, "--root", "") or ""
    if explicit and given_root:
        return None, die("pass one of --project and --root", 1)
    try:
        return project.resolve(explicit or given_root), 0
    except project.NotFound as failure:
        return None, die(str(failure), 2)


def cmd_project(args):
    explicit = opt(args, "--project", "") or ""
    given_root = opt(args, "--root", "") or ""
    for a in args:
        if a not in {"--project", explicit, "--root", given_root}:
            return die(f"unknown option: {a}")
    record, code = resolve_project(args)
    if code:
        return code
    print(f"name={record.name}")
    print(f"root={record.root}")
    print(f"source={record.source}")
    return 0


def cmd_env(args):
    explicit = opt(args, "--project", "") or ""
    given_root = opt(args, "--root", "") or ""
    for a in args:
        if a not in {"--project", explicit, "--root", given_root}:
            return die(f"unknown option: {a}")
    record, code = resolve_project(args)
    if code:
        return code
    print(f"AI_PATH_PROJECT={record.name}")
    print(f"AI_PATH_ROOT={record.root}")
    for key, variable in config.ENV_KEYS.items():
        if key in paths.KINDS:
            try:
                backend, _name = store.backend_for(record, key)
            except store.Refused as refusal:
                return die(str(refusal))
            if not isinstance(backend, store.FileBackend):
                continue
            print(f"{variable}={backend.directory().as_posix()}")
        elif key == "plan_index":
            print(f"{variable}={config.settings(record).get(key, paths.PLAN_INDEX)}")
        elif key == "seal":
            print(f"{variable}={config.settings(record).get(key, paths.SEAL)}")
    return 0


def cmd_write(rest):
    if not rest:
        return die("usage: ai-path ai-write <kind> --name FILE")
    kind, args = rest[0], rest[1:]
    if kind not in write.DEFAULTS:
        return die(f"ai-write does not write {kind}; it writes: " + ", ".join(sorted(write.DEFAULTS)))
    name = opt(args, "--name", "") or ""
    given_root = opt(args, "--root", "") or ""
    explicit = opt(args, "--project", "") or ""
    pairs = opts_all(args, "--field")
    known = {"--force", "--name", name, "--root", given_root, "--project", explicit, "--field"} | set(pairs)
    for a in args:
        if a not in known:
            return die(f"unknown option: {a}")
    if not name:
        return die("usage: ai-path ai-write <kind> --name FILE")
    safe = safe_name(name)
    if not safe:
        return die(f"--name must be one path segment: {name}")
    allowed = {key for key, _default in write.DEFAULTS[kind]}
    fields = {}
    for pair in pairs:
        key, sep, value = pair.partition("=")
        key = key.strip()
        if not sep or key not in allowed:
            return die(f"--field needs KEY=VALUE with one of {sorted(allowed)}: {pair}")
        fields[key] = value.strip()
    record, code = resolve_project(args)
    if code:
        return code
    body = sys.stdin.read()
    if not body.strip():
        return die("empty body on stdin")
    try:
        backend, _name = store.backend_for(record, kind)
    except store.Refused as refusal:
        return die(str(refusal))
    content = write.frontmatter(kind, safe, body, record.root, fields) + "\n" + body
    try:
        print(backend.put(kind, safe, content, "--force" in args))
    except store.Exists as conflict:
        return die(str(conflict))
    return 0


def cmd_docs():
    for kind in paths.kind_names():
        default, writer, reader = paths.KINDS[kind]
        print(f"{kind}\t{default}\t{writer}\t{reader}")
    return 0


def _backend(record, kind):
    """(backend, name), or (None, "") after printing the refusal."""
    try:
        return store.backend_for(record, kind)
    except store.Refused as refusal:
        die(str(refusal))
        return None, ""


def _named(kind, rest, allow_force=False):
    """(safe name, project record), or None after printing the refusal."""
    name = opt(rest, "--name", "") or ""
    if not name:
        die("usage: the command needs --name NAME")
        return None
    safe = safe_name(name)
    if not safe:
        die(f"--name must be one path segment: {name}")
        return None
    record = None
    if kind != "scratch":
        explicit = opt(rest, "--project", "") or ""
        given_root = opt(rest, "--root", "") or ""
        allowed = {"--name", name, "--project", explicit, "--root", given_root}
        if allow_force:
            allowed.add("--force")
        for a in rest:
            if a not in allowed:
                die(f"unknown option: {a}")
                return None
        record, code = resolve_project(rest)
        if code:
            return None
    return safe, record


def cmd_put(args):
    kind, rest = args[0], args[1:]
    if kind not in paths.KINDS:
        return die(f"unknown kind: {kind}. Run `ai-path docs` to see them.")
    parsed = _named(kind, rest, allow_force=True)
    if parsed is None:
        return 1
    safe, record = parsed
    body = sys.stdin.read()
    if not body.strip():
        return die("empty body on stdin")
    backend, _name = _backend(record, kind)
    if backend is None:
        return 1
    try:
        print(backend.put(kind, safe, body, "--force" in rest))
    except store.Exists as conflict:
        return die(str(conflict))
    return 0


def cmd_get(args):
    kind, rest = args[0], args[1:]
    if kind not in paths.KINDS:
        return die(f"unknown kind: {kind}. Run `ai-path docs` to see them.")
    parsed = _named(kind, rest)
    if parsed is None:
        return 1
    safe, record = parsed
    backend, _name = _backend(record, kind)
    if backend is None:
        return 1
    try:
        body = backend.get(kind, safe)
    except store.Missing as absent:
        return die(str(absent))
    sys.stdout.write(body)
    return 0


def _kind_project(args):
    """(kind, project record) shared by list and address, or None after a refusal."""
    kind = args[0]
    if kind not in paths.KINDS:
        die(f"unknown kind: {kind}. Run `ai-path docs` to see them.")
        return None
    record = None
    if kind != "scratch":
        record, code = resolve_project(args[1:])
        if code:
            return None
    return kind, record


def cmd_list(args):
    parsed = _kind_project(args)
    if parsed is None:
        return 1
    kind, record = parsed
    backend, _name = _backend(record, kind)
    if backend is None:
        return 1
    names = backend.list(kind)
    if names:
        print("\n".join(names))
    return 0


def cmd_address(args):
    parsed = _kind_project(args)
    if parsed is None:
        return 1
    kind, record = parsed
    backend, _name = _backend(record, kind)
    if backend is None:
        return 1
    print(backend.address())
    return 0


def cmd_kind(kind, args):
    name = opt(args, "--name", "") or ""
    given_root = opt(args, "--root", "") or ""
    explicit = opt(args, "--project", "") or ""
    known = {"--name", name, "--root", given_root, "--project", explicit}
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
    record = None
    if kind != "scratch":
        record, code = resolve_project(args)
        if code:
            return code
    try:
        backend, name = store.backend_for(record, kind)
    except store.Refused as refusal:
        return die(str(refusal))
    if not isinstance(backend, store.FileBackend):
        return die(f"kind {kind} is served by {name}; use ai-path get and ai-path list")
    directory = backend.directory(safe)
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
    if sub == "project":
        return cmd_project(rest)
    if sub == "env":
        return cmd_env(rest)
    if sub == "ai-write":
        return cmd_write(rest)
    if sub in ("put", "get", "list", "address") and rest:
        return {"put": cmd_put, "get": cmd_get, "list": cmd_list, "address": cmd_address}[sub](rest)
    return cmd_kind(sub, rest)
