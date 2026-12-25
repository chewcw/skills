"""Render named message templates for agent skills."""
from __future__ import annotations

import argparse
import json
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
            elif key in ("optional", "list", "allow_blank"):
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


def _chain_supplied(state: dict) -> dict[str, list[str]]:
    supplied: dict[str, list[str]] = {}
    raw = state.get("values") or {}
    if isinstance(raw, dict):
        for name, value in raw.items():
            if isinstance(value, list):
                supplied[str(name)] = [str(v) for v in value]
            elif value is None:
                supplied[str(name)] = []
            else:
                supplied[str(name)] = [str(value)]
    return supplied


def _print_text(text: str) -> None:
    sys.stdout.write(text.rstrip("\n") + "\n")


def load_chain_map(path) -> dict:
    map_path = pathlib.Path(path)
    try:
        text = map_path.read_text(encoding="utf-8")
    except OSError as exc:
        raise Refused(f"chain map not found: {path}") from exc
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise Refused(f"chain map {path}: invalid JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise Refused(f"chain map {path}: expected a JSON object")
    for key in ("id", "start", "links"):
        if key not in data:
            raise Refused(f"chain map {path}: missing {key}")
    links = data["links"]
    if not isinstance(links, dict) or not links:
        raise Refused(f"chain map {path}: links must be a non-empty object")
    if not isinstance(data["start"], str) or data["start"] not in links:
        raise Refused(f"chain map start names missing link: {data['start']}")
    for link_id, link in links.items():
        if not isinstance(link, dict):
            raise Refused(f"chain link {link_id}: expected an object")
        kind = link.get("kind")
        if kind == "question":
            template = link.get("template")
            if not isinstance(template, str) or not TYPE_RE.fullmatch(template):
                raise Refused(f"chain link {link_id}: unknown template: {template}")
            template_path = TEMPLATES_DIR / f"{template}.md"
            if not template_path.is_file():
                raise Refused(f"chain link {link_id}: unknown template: {template}")
            parse_template(template_path)
            next_map = link.get("next")
            if not isinstance(next_map, dict) or not next_map:
                raise Refused(f"chain link {link_id}: missing next")
            if "default" not in link:
                raise Refused(f"chain link {link_id}: missing default")
            if not isinstance(link["default"], str) or link["default"] not in next_map:
                raise Refused(
                    f"chain link {link_id}: default {link['default']} not in next"
                )
            for letter, target in next_map.items():
                if target is not None and (not isinstance(target, str) or target not in links):
                    raise Refused(
                        f"chain link {link_id}: next {letter} names missing link: {target}"
                    )
        elif kind == "decision":
            if not isinstance(link.get("text"), str):
                raise Refused(f"chain link {link_id}: missing text")
        else:
            raise Refused(f"chain link {link_id}: unknown kind: {kind}")
    return data


def load_chain_state(path) -> dict:
    state_path = pathlib.Path(path)
    if not state_path.is_file():
        raise Refused(f"state file not found: {path}")
    try:
        text = state_path.read_text(encoding="utf-8")
    except OSError as exc:
        raise Refused(f"state file not found: {path}") from exc
    try:
        state = json.loads(text)
    except json.JSONDecodeError as exc:
        raise Refused(f"state file {path}: invalid JSON: {exc}") from exc
    if not isinstance(state, dict):
        raise Refused(f"state file {path}: expected a JSON object")
    state.setdefault("pending", None)
    state.setdefault("shown", [])
    state.setdefault("answers", {})
    state.setdefault("assumed", [])
    state.setdefault("values", {})
    if not isinstance(state["shown"], list):
        raise Refused(f"state file {path}: shown must be a list")
    if not isinstance(state["answers"], dict):
        raise Refused(f"state file {path}: answers must be an object")
    if not isinstance(state["assumed"], list):
        raise Refused(f"state file {path}: assumed must be a list")
    return state


def save_chain_state(path, state: dict) -> None:
    try:
        pathlib.Path(path).write_text(
            json.dumps(state, indent=2) + "\n", encoding="utf-8"
        )
    except OSError as exc:
        raise Refused(f"cannot write state file {path}: {exc}") from exc


def _remove_chain_state(path) -> None:
    try:
        pathlib.Path(path).unlink(missing_ok=True)
    except OSError as exc:
        raise Refused(f"cannot remove state file {path}: {exc}") from exc


def _parse_chain_values(raw_values) -> dict[str, list[str]]:
    supplied: dict[str, list[str]] = {}
    for raw in raw_values or []:
        if "=" not in raw:
            raise Refused(f"malformed value: {raw} (expected name=value)")
        name, value = raw.split("=", 1)
        if not name.strip():
            raise Refused(f"malformed value: {raw} (expected name=value)")
        if value.strip() == "":
            raise Refused(f"empty value: {name}")
        supplied.setdefault(name, []).append(value)
    return supplied


def render_chain_link(map_data: dict, link: dict, state: dict) -> str:
    supplied = _chain_supplied(state)
    kind = link.get("kind")
    if kind == "question":
        template = link.get("template")
        if not isinstance(template, str) or not TYPE_RE.fullmatch(template):
            raise Refused(f"unknown type: {template}")
        path = TEMPLATES_DIR / f"{template}.md"
        if not path.is_file():
            raise Refused(f"unknown type: {template}")
        meta, body = parse_template(path)
        return render_template(meta, body, supplied)
    if kind == "decision":
        text = link.get("text")
        if not isinstance(text, str):
            raise Refused("decision link missing text")

        def repl(match: re.Match) -> str:
            name = match.group(1)
            vals = supplied.get(name, [])
            if not vals:
                raise Refused(f"missing required value: {name}")
            return vals[0]

        return PLACEHOLDER_RE.sub(repl, text)
    raise Refused(f"unknown kind: {kind}")


def _chain_map_for_state(state: dict) -> dict:
    map_path = state.get("map")
    if not map_path:
        raise Refused("state file missing map")
    return load_chain_map(map_path)


def cmd_chain_start(args) -> int:
    map_data = load_chain_map(args.map)
    supplied = _parse_chain_values(args.value)
    start = map_data["start"]
    link = map_data["links"][start]
    state: dict = {
        "map": args.map,
        "pending": start,
        "shown": [],
        "answers": {},
        "assumed": [],
        "values": supplied,
    }
    text = render_chain_link(map_data, link, state)
    if link.get("kind") == "question":
        state["shown"].append(start)
    save_chain_state(args.state, state)
    _print_text(text)
    return 0


def cmd_chain_answer(args) -> int:
    state = load_chain_state(args.state)
    map_data = _chain_map_for_state(state)
    pending = state.get("pending")
    if not isinstance(pending, str) or pending.lower() != args.id.lower():
        raise Refused(f"pending question is {pending}, not {args.id}")
    if pending not in state["shown"]:
        raise Refused(f"question not shown: {args.id}")
    link = map_data["links"].get(pending)
    if link is None:
        raise Refused(f"unknown link: {pending}")
    if link.get("kind") != "question":
        raise Refused(f"link {pending} is not a question")
    next_map = link.get("next") or {}
    if args.letter not in next_map:
        raise Refused(f"bad letter {args.letter}")
    state["answers"][pending] = args.letter
    state["pending"] = next_map[args.letter]
    save_chain_state(args.state, state)
    return 0


def cmd_chain_next(args) -> int:
    state = load_chain_state(args.state)
    map_data = _chain_map_for_state(state)
    links = map_data["links"]
    for _ in range(1000):
        pending = state.get("pending")
        if pending is None:
            _remove_chain_state(args.state)
            return 0
        link = links.get(pending)
        if link is None:
            raise Refused(f"unknown link: {pending}")
        if link.get("kind") == "decision":
            text = render_chain_link(map_data, link, state)
            _remove_chain_state(args.state)
            _print_text(text)
            return 0
        if link.get("kind") != "question":
            raise Refused(f"unknown kind: {link.get('kind')}")
        if pending not in state["shown"]:
            text = render_chain_link(map_data, link, state)
            state["shown"].append(pending)
            save_chain_state(args.state, state)
            _print_text(text)
            return 0
        if pending not in state["answers"]:
            default = link.get("default")
            next_map = link.get("next") or {}
            if default not in next_map:
                raise Refused(f"chain link {pending}: default {default} not in next")
            state["answers"][pending] = default
            state["assumed"].append(pending)
            state["pending"] = next_map[default]
            save_chain_state(args.state, state)
            continue
        letter = state["answers"][pending]
        next_map = link.get("next") or {}
        if letter not in next_map:
            raise Refused(f"bad letter {letter}")
        state["pending"] = next_map[letter]
        save_chain_state(args.state, state)
    raise Refused("chain did not terminate")


def build_parser() -> argparse.ArgumentParser:
    parser = Parser(prog="skill-msg")
    parser.add_argument("--version", action="version", version=__version__)

    sub = parser.add_subparsers(
        dest="command", required=True, parser_class=Parser
    )
    render_p = sub.add_parser("render")
    render_p.add_argument("type")
    render_p.add_argument("--value", action="append", default=[])

    chain_p = sub.add_parser("chain")
    chain_sub = chain_p.add_subparsers(
        dest="chain_command", required=True, parser_class=Parser
    )
    chain_start_p = chain_sub.add_parser("start")
    chain_start_p.add_argument("--map", required=True)
    chain_start_p.add_argument("--state", required=True)
    chain_start_p.add_argument("--value", action="append", default=[])
    chain_answer_p = chain_sub.add_parser("answer")
    chain_answer_p.add_argument("--state", required=True)
    chain_answer_p.add_argument("--id", required=True)
    chain_answer_p.add_argument("--letter", required=True)
    chain_next_p = chain_sub.add_parser("next")
    chain_next_p.add_argument("--state", required=True)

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

    if argv and argv[0] == "chain" and (
        "-h" in argv[1:] or "--help" in argv[1:]
    ):
        sys.stdout.write("usage: skill-msg chain <start|answer|next> ...\n")
        return 0

    parser = build_parser()
    args = parser.parse_args(argv)

    if getattr(args, "command", None) == "chain":
        try:
            if args.chain_command == "start":
                return cmd_chain_start(args)
            if args.chain_command == "answer":
                return cmd_chain_answer(args)
            if args.chain_command == "next":
                return cmd_chain_next(args)
        except Refused as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1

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
            if value.strip() == "" and not field.get("allow_blank"):
                raise Refused(
                    f"empty value: {name} — {field.get('description', '')}"
                )

            if not field.get("list") and name in supplied:
                raise Refused(
                    f"duplicate scalar value: {name} — "
                    f"{field.get('description', '')}"
                )

            supplied.setdefault(name, []).append(
                "" if value.strip() == "" else value
            )

        text = render_template(meta, body, supplied)
    except Refused as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    # Rendered text may already end in newline from a value or a trailing
    # blank body line; the output contract is exactly one trailing newline.
    sys.stdout.write(text.rstrip("\n") + "\n")
    return 0
