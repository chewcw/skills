# dev-tools/ai-path/ai_path/project.py
"""Which project a call is for. An explicit answer wins; cwd is the last resort."""

import os
from dataclasses import dataclass
from pathlib import Path

from . import paths


@dataclass
class Project:
    name: str
    root: str
    settings_file: str
    source: str  # flag | env | file | cwd


class NotFound(Exception):
    """No project could be identified. The CLI exits 2 with this message."""


def registry_file():
    home = os.environ.get("AI_PATH_HOME", "~/.config/ai-path")
    return Path(home).expanduser() / "projects.toml"


def resolve(explicit=""):
    """The project record for one call.

    Order: --project or AI_PATH_PROJECT, then AI_PATHS_FILE when it sits outside
    a checkout, then the working directory. When AI_PATHS_FILE is set it always
    names the settings file; it decides the root only from outside a checkout.
    """
    value = explicit or os.environ.get("AI_PATH_PROJECT", "")
    if value:
        return _explicit(value, "flag" if explicit else "env")
    override = os.environ.get("AI_PATHS_FILE", "")
    if override:
        parent = Path(override).expanduser().parent
        if not paths.git_root(str(parent)):
            return Project(parent.name, str(parent), str(Path(override).expanduser()), "file")
    found = paths.git_root()
    if not found:
        raise NotFound("not a git repository; run this inside a checkout, or pass --project")
    root = os.path.realpath(found)
    settings_file = str(Path(override).expanduser()) if override else os.path.join(root, ".ai-paths")
    return Project(Path(root).name, root, settings_file, "cwd")


def _explicit(value, source):
    """A flag or environment value: a directory path, else a registry name."""
    candidate = Path(value).expanduser()
    if candidate.is_dir():
        root = os.path.realpath(candidate)
        override = os.environ.get("AI_PATHS_FILE", "")
        settings_file = str(Path(override).expanduser()) if override else os.path.join(root, ".ai-paths")
        return Project(Path(root).name, root, settings_file, source)
    return _registry_lookup(value, source)


def _registry_lookup(name, source):
    path = registry_file()
    try:
        text = path.read_text()
    except OSError:
        raise NotFound(f"no project registry at {path}")
    entry = _registry_entry(text, name)
    if entry is None:
        raise NotFound(f"no project {name} in {path}")
    if not entry.get("root", ""):
        raise NotFound(f"project {name} in {path} names no root")
    root = os.path.realpath(Path(entry["root"]).expanduser())
    settings = entry.get("settings", "")
    settings_file = str(Path(settings).expanduser()) if settings else os.path.join(root, ".ai-paths")
    return Project(name, root, settings_file, source)


def _registry_entry(text, name):
    """The [projects.<name>] table as a dict. Reads only root and settings.

    A hand-rolled parser: tomllib needs Python 3.11 and pyproject says >=3.9.
    Values are the quoted strings the registry shape allows.
    """
    wanted = f"[projects.{name}]"
    section = None
    entry = {}
    for line in text.splitlines():
        stripped = line.split("#", 1)[0].strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            section = stripped
            continue
        if section != wanted or "=" not in stripped:
            continue
        key, _, value = stripped.partition("=")
        entry[key.strip()] = value.strip().strip('"')
    return entry if wanted in text else None
