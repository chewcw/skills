# dev-tools/ai-path/ai_path/store.py
"""Where artefact bytes live: one interface, one shipped backend, one factory.

A backend owns every Path, mkdir and worktree-sharing decision for its kinds.
The factory reads the project's store keys and refuses an unknown name, so no
artefact is written somewhere the configuration did not name.
"""

import os
import subprocess
from pathlib import Path

from . import config, paths


class Refused(Exception):
    """The CLI prints this as `error: ...` and exits 1."""


class Exists(Refused):
    """put without --force on a name that is already there."""


class Missing(Exception):
    """get on a name the backend does not hold."""


class FileBackend:
    """The filesystem. The only backend that ships."""

    def __init__(self, project, kind):
        self.project = project
        self.kind = kind

    def directory(self, name=""):
        shared = True
        if self.project is not None:
            value = config.settings(self.project).get("shared", "true").strip().lower()
            shared = value not in ("false", "no", "0")
        return directory(self.project, self.kind, name, shared)

    def put(self, kind, name, body, force=False):
        target = self.directory(name)
        if target.exists() and not force:
            raise Exists(f"{target.as_posix()} exists; pass --force")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(body)
        return target.as_posix()

    def get(self, kind, name):
        try:
            return self.directory(name).read_text()
        except OSError:
            raise Missing(f"no such artefact: {kind}/{name}")

    def list(self, kind):
        base = self.directory()
        if not base.is_dir():
            return []
        return sorted(item.name for item in base.iterdir() if item.is_file())

    def address(self):
        return f"fs:{self.directory().as_posix()}"


BACKENDS = {"fs": FileBackend}


def backend_for(project, kind):
    """(backend, name) for a kind. Refused for an unknown or dead configuration."""
    if kind == "scratch":
        return FileBackend(None, kind), "fs"
    resolved = config.settings(project)
    name = resolved.get(f"store.{kind}", "") or resolved.get("store", "") or "fs"
    if name not in BACKENDS:
        raise Refused(
            f"unknown store backend: {name}; known backends: " + ", ".join(sorted(BACKENDS))
        )
    if name != "fs" and resolved.explicit(kind):
        raise Refused(
            f"kind {kind} names backend {name}; its location setting would be dead"
            " configuration; remove it"
        )
    return BACKENDS[name](project, kind), name


def main_worktree(root):
    """The main checkout. The first `worktree` line of the porcelain listing."""
    result = subprocess.run(
        ["git", "-C", str(root), "worktree", "list", "--porcelain"],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        return ""
    for line in result.stdout.splitlines():
        if line.startswith("worktree "):
            return line[len("worktree "):].strip()
    return ""


def _is_our_artefact_dir(path):
    """A relative path under .ai/ is gitignored, so one copy serves every worktree."""
    parts = Path(path).parts
    return not Path(path).is_absolute() and parts[:1] == (".ai",)


def directory(project, kind, name="", shared=True):
    """Absolute directory for a kind. Creates nothing. project is None for scratch."""
    if kind == "scratch":
        path = Path(os.environ.get("TMPDIR") or paths.default_dir(kind))
        return path / name if name else path
    configured = config.settings(project).get(kind, paths.default_dir(kind))
    base = Path(project.root) if project is not None else Path.cwd()
    if shared and _is_our_artefact_dir(configured):
        base = Path(main_worktree(project.root) or project.root)
    path = Path(configured)
    path = path if path.is_absolute() else base / path
    return path / name if name else path
