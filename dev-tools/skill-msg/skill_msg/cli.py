"""Render named message templates for agent skills."""
from __future__ import annotations

import argparse
import pathlib
import re
import sys
from typing import NoReturn

from skill_msg import __version__

TEMPLATES_DIR = pathlib.Path(__file__).resolve().parent / "templates"

PLACEHOLDER_RE = re.compile(r"{{([a-z][a-z0-9_]*)}}")
TYPE_RE = re.compile(r"[a-z0-9-]+")


class Refused(Exception):
    """Raised when a template or supplied value cannot be rendered."""


class Parser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        print(f"error: {message}", file=sys.stderr)
        raise SystemExit(2)


def parse_template(path: pathlib.Path) -> tuple[dict, str]:
    name = path.stem
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise Refused(f"template {name}: cannot read template: {exc}") from exc

    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        raise Refused(f"template {name}: missing opening frontmatter marker")

    close_idx = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            close_idx = idx
            break
    if close_idx is None:
        raise Refused(f"template {name}: missing closing frontmatter marker")

    meta: dict = {"description": "", "values": {}}
    values = meta["values"]
    current: str | None = None
    in_values = False

    for raw in lines[1:close_idx]:
        if not raw.strip():
            continue
        content = raw.lstrip(" ")
        indent = len(raw) - len(content)
        if ":" not in content:
            raise Refused(f"template {name}: bad frontmatter line: {content.strip()}")
        key, _, val = content.partition(":")
        key = key.strip()
        val = val.strip()

        if indent == 0:
            current = None
            if key == "description":
                meta["description"] = val
            elif key == "values":
                in_values = True
            else:
                raise Refused(f"template {name}: unknown key: {key}")
        elif indent == 2:
            if not in_values:
                raise Refused(f"template {name}: value key outside values block")
            current = key
            values.setdefault(current, {})
        elif indent == 4:
            if current is None:
                raise Refused(f"template {name}: field without a value key")
            entry = values[current]
            if key == "description":
                entry["description"] = val
            elif key in ("optional", "list"):
                if val == "true":
                    entry[key] = True
                elif val == "false":
                    entry[key] = False
                else:
                    raise Refused(
                        f"template {name}: {key} must be true or false"
                    )
            else:
                raise Refused(f"template {name}: unknown field: {key}")
        else:
            raise Refused(f"template {name}: wrong indentation")

    for value_name, entry in values.items():
        if not entry.get("description"):
            raise Refused(
                f"template {name}: missing description for {value_name}"
            )

    body_lines = lines[close_idx + 1 :]
    while body_lines and not body_lines[0].strip():
        body_lines.pop(0)

    for line in body_lines:
        for placeholder in PLACEHOLDER_RE.findall(line):
            if placeholder not in values:
                raise Refused(
                    f"template {name}: unknown placeholder: {placeholder}"
                )

    body = "\n".join(body_lines)
    return meta, body


def _substitute(
    line: str,
    values: dict,
    supplied: dict[str, list[str]],
    list_name: str | None,
    list_value: str | None,
) -> str:
    def repl(match: re.Match) -> str:
        name = match.group(1)
        if list_name is not None and name == list_name:
            return list_value or ""
        field = values[name]
        vals = supplied.get(name, [])
        if vals:
            return vals[0]
        if field.get("optional"):
            return "(empty)"
        raise Refused(
            f"missing required value: {name} — {field.get('description', '')}"
        )

    return PLACEHOLDER_RE.sub(repl, line)


def render_template(
    meta: dict, body: str, supplied: dict[str, list[str]]
) -> str:
    values = meta.get("values", {})
    lines = body.split("\n") if body else []
    rendered: list[str] = []

    for line in lines:
        names = PLACEHOLDER_RE.findall(line)
        for name in names:
            if name not in values:
                raise Refused(f"unknown placeholder: {name}")

        list_names = [name for name in names if values[name].get("list")]
        if len(list_names) > 1:
            raise Refused("more than one list placeholder on a line")

        if list_names:
            list_name = list_names[0]
            field = values[list_name]
            vals = supplied.get(list_name, [])
            if vals:
                for item in vals:
                    rendered.append(
                        _substitute(line, values, supplied, list_name, item)
                    )
            elif field.get("optional"):
                rendered.append(
                    _substitute(
                        line, values, supplied, list_name, "(empty)"
                    )
                )
            else:
                raise Refused(
                    f"missing required value: {list_name} — "
                    f"{field.get('description', '')}"
                )
        else:
            rendered.append(_substitute(line, values, supplied, None, None))

    return "\n".join(rendered)


def render_help() -> str:
    lines = [
        "usage: skill-msg render [-h] [--value NAME=VALUE] type",
        "",
        "types:",
    ]
    paths = sorted(TEMPLATES_DIR.glob("*.md"), key=lambda p: p.stem)
    for path in paths:
        meta, _ = parse_template(path)
        lines.append(f"  {path.stem}: {meta.get('description', '')}")
    return "\n".join(lines)


def type_help(name: str) -> str:
    if not TYPE_RE.fullmatch(name):
        raise Refused(f"unknown type: {name}")
    path = TEMPLATES_DIR / f"{name}.md"
    if not path.is_file():
        raise Refused(f"unknown type: {name}")

    meta, _ = parse_template(path)
    lines = [
        f"{name}: {meta.get('description', '')}",
        "",
        "values:",
    ]
    for value_name, field in meta.get("values", {}).items():
        required = "optional" if field.get("optional") else "required"
        kind = "list" if field.get("list") else "scalar"
        lines.append(
            f"  {value_name}  {field.get('description', '')}  "
            f"[{required}, {kind}]"
        )
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = Parser(prog="skill-msg")
    parser.add_argument("--version", action="version", version=__version__)

    sub = parser.add_subparsers(
        dest="command", required=True, parser_class=Parser
    )
    render_p = sub.add_parser("render")
    render_p.add_argument("type")
    render_p.add_argument("--value", action="append", default=[])

    return parser


def main(argv: list[str] | None = None) -> int:
    if argv is None:
        argv = sys.argv[1:]

    if argv and argv[0] == "render" and (
        "-h" in argv[1:] or "--help" in argv[1:]
    ):
        rest = [a for a in argv[1:] if a not in ("-h", "--help")]
        try:
            if not rest:
                sys.stdout.write(render_help() + "\n")
            else:
                sys.stdout.write(type_help(rest[0]) + "\n")
        except Refused as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1
        return 0

    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        type_name = args.type
        if not TYPE_RE.fullmatch(type_name):
            raise Refused(f"unknown type: {type_name}")
        path = TEMPLATES_DIR / f"{type_name}.md"
        if not path.is_file():
            raise Refused(f"unknown type: {type_name}")

        meta, body = parse_template(path)
        values_meta = meta.get("values", {})

        supplied: dict[str, list[str]] = {}
        for raw in args.value:
            if "=" not in raw:
                raise Refused(
                    f"malformed value: {raw} (expected name=value)"
                )
            name, value = raw.split("=", 1)
            if not name.strip():
                raise Refused(
                    f"malformed value: {raw} (expected name=value)"
                )

            if name not in values_meta:
                valid = ", ".join(
                    f"{vn} ({vf.get('description', '')})"
                    for vn, vf in values_meta.items()
                )
                raise Refused(
                    f"unknown value: {name}; valid values: {valid}"
                )

            field = values_meta[name]
            if value.strip() == "":
                raise Refused(
                    f"empty value: {name} — {field.get('description', '')}"
                )

            if not field.get("list") and name in supplied:
                raise Refused(
                    f"duplicate scalar value: {name} — "
                    f"{field.get('description', '')}"
                )

            supplied.setdefault(name, []).append(value)

        text = render_template(meta, body, supplied)
    except Refused as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    # Rendered text may already end in newline from a value or a trailing
    # blank body line; the output contract is exactly one trailing newline.
    sys.stdout.write(text.rstrip("\n") + "\n")
    return 0
