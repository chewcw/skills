"""Deterministic question and report blocks for agent skills."""
from __future__ import annotations

import argparse
import sys

from skill_msg import __version__

LETTERS = "ABCDEFGHI"


class Refused(Exception):
    """Raised when a message cannot be rendered."""


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="skill-msg")
    parser.add_argument("--version", action="version", version=__version__)

    sub = parser.add_subparsers(dest="command", required=True)

    pq = sub.add_parser("question")
    pq.add_argument("--id", required=True)
    pq.add_argument("--title", required=True)
    pq.add_argument("--option", action="append", default=[])
    pq.add_argument("--default", action="append", required=True)
    pq.add_argument("--lead", default="")

    pr = sub.add_parser("report")
    pr.add_argument("--title", required=True)
    pr.add_argument("--line", action="append", default=[])

    return parser


def render_question(
    qid: str, title: str, options: list[str], defaults: list[str], lead: str = ""
) -> str:
    if not qid.strip():
        raise Refused("question id must not be empty")
    if not title.strip():
        raise Refused("question title must not be empty")
    if len(options) < 2:
        raise Refused("a question needs at least two options")
    if len(options) > 9:
        raise Refused("a question holds at most nine options")
    if len(defaults) != 1:
        raise Refused("a question needs exactly one default")

    letter = defaults[0].strip().upper()
    valid = LETTERS[: len(options)]
    if letter not in valid:
        raise Refused(f"default <{letter}> is not one of <{valid}>")

    lines: list[str] = []
    if lead:
        lines.append(lead)
        lines.append("")
    lines.append(f"❓ **{qid}** — {title}")
    lines.append("")
    for index, option in enumerate(options):
        line = f"- **{LETTERS[index]}.** {option}"
        if LETTERS[index] == letter:
            line += " [default]"
        lines.append(line)
    lines.append("")
    lines.append(
        f"Reply with the question id and a letter, for example `{qid} {letter}`. "
        "Silence takes the default."
    )
    return "\n".join(lines)


def render_report(title: str, lines: list[str]) -> str:
    if not title.strip():
        raise Refused("report title must not be empty")
    if not lines:
        raise Refused("a report needs at least one line")

    out: list[str] = [f"## {title}"]
    out.extend(f"- {line}" for line in lines)
    return "\n".join(out)


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        if args.command == "question":
            text = render_question(args.id, args.title, args.option, args.default, args.lead)
        else:
            text = render_report(args.title, args.line)
    except Refused as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    print(text)
    return 0
