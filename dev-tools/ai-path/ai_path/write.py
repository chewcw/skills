"""The frontmatter a kind must carry, written for the caller.

A slug and a date are the caller's judgement. The keys, their order, and their
defaults are not, because a gate reads them.
"""

import subprocess
from datetime import date

# kind -> ordered (key, value). A value of None means derive it.
DEFAULTS = {
    "specs": [("topic", None), ("status", "draft"), ("repo", None), ("issue", "0"), ("spec_in", "body")],
    "inbox": [("status", "local-only"), ("captured", None), ("title", None), ("kind", "task")],
    "intent": [("slug", None), ("revision", "1"), ("updated", None), ("epic", "0"), ("triage", "open")],
    "inline": [("topic", None), ("status", "draft"), ("repo", None), ("date", None)],
}


def slug_of(name):
    """Drop a leading YYYY-MM-DD-HHMMSS- or YYYY-MM-DD-, a trailing -design, then the extension."""
    stem = name[:-3] if name.endswith(".md") else name
    for prefix_len in (18, 11):
        if (
            len(stem) > prefix_len
            and stem[4:5] == "-"
            and stem[7:8] == "-"
            and stem[10:11] == "-"
            and (prefix_len == 11 or (stem[11:17].isdigit() and stem[17:18] == "-"))
        ):
            stem = stem[prefix_len:]
            break
    if stem.endswith("-design"):
        stem = stem[: -len("-design")]
    return stem


def repo_of(root):
    """owner/name from origin, or empty when the remote names nothing usable."""
    result = subprocess.run(
        ["git", "-C", str(root), "remote", "get-url", "origin"],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        return ""
    url = result.stdout.strip()
    if ":" in url and "//" not in url:
        url = url.split(":", 1)[1]
    url = url.removesuffix(".git")
    parts = [p for p in url.split("/") if p]
    return "/".join(parts[-2:]) if len(parts) >= 2 else ""


def derive(key, name, body, root):
    """The value for a None in DEFAULTS."""
    if key in ("topic", "slug"):
        return slug_of(name)
    if key in ("captured", "updated", "date"):
        return date.today().isoformat()
    if key == "repo":
        return repo_of(root)
    if key == "title":
        for line in body.splitlines():
            if line.startswith("# "):
                return line[2:].strip()
        return slug_of(name)
    return ""


def frontmatter(kind, name, body, root, fields):
    lines = ["---"]
    for key, default in DEFAULTS[kind]:
        if key in fields and fields[key] == "":
            continue
        value = fields.get(key) or (default if default is not None else derive(key, name, body, root))
        lines.append(f"{key}: {value}".rstrip())
    lines.append("---")
    return "\n".join(lines) + "\n"
