#!/usr/bin/env python3
"""Validate every skill's evals against this repo's convention.

The convention is the skill-creator shape, which is what every skill here uses:

    evals/evals.json    {"skill_name": str,
                         "evals": [{"id": int, "prompt": str,
                                    "expected_output": str, "files": [str],
                                    "expectations": [str]}]}
    evals/eval_set.json [{"query": str, "should_trigger": bool}]

`assertions` is accepted as a synonym for `expectations` and is checked the same
way. This file also reports when only one of the two keys is present, because
external runners read `assertions` from the same path and a missing key there
grades nothing.

USAGE
    python3 scripts/validate_evals.py                 every skill that has evals/
    python3 scripts/validate_evals.py retrospective    named skills only
    python3 scripts/validate_evals.py --require-assertions
    python3 scripts/validate_evals.py --all            also report skills with no evals/
    python3 scripts/validate_evals.py --all --ci       fail on every finding except a missing eval suite

EXIT CODES
    0  no findings
    1  one or more errors
    10 warnings only
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _common import (  # noqa: E402
    is_placeholder,
    load_json,
    read_skill,
    project_root,
    skill_dirs,
)

ERROR = "error"
WARN = "warn"

MIN_TRIGGERS_PER_SIDE = 3

ARTEFACT_LITERAL_RE = re.compile(r"\.ai/[a-z][a-z0-9-]*")


class Findings:
    def __init__(self) -> None:
        self.items: List[Tuple[str, str, str, str]] = []

    def add(self, level: str, skill: str, code: str, message: str) -> None:
        self.items.append((level, skill, code, message))

    def has_errors(self) -> bool:
        return any(level == ERROR for level, *_ in self.items)


def check_evals_json(skill: str, skill_dir: Path, f: Findings) -> None:
    path = skill_dir / "evals" / "evals.json"
    data, err = load_json(path)
    if err == "missing":
        f.add(WARN, skill, "MISSING_EVALS", "no evals/evals.json")
        return
    if err:
        f.add(ERROR, skill, "BAD_JSON", f"evals/evals.json: {err}")
        return

    if not isinstance(data, dict):
        f.add(ERROR, skill, "BAD_SHAPE", "evals.json must be an object")
        return

    declared = data.get("skill_name")
    if declared != skill:
        f.add(
            WARN,
            skill,
            "NAME_MISMATCH",
            f'skill_name is {declared!r}, directory is {skill!r}',
        )

    cases = data.get("evals")
    if not isinstance(cases, list) or not cases:
        f.add(ERROR, skill, "NO_CASES", "evals.json has no non-empty 'evals' list")
        return

    files_dir = skill_dir / "evals" / "files"
    mirror_only: List[str] = []

    for index, case in enumerate(cases):
        where = f"evals[{index}]"
        if not isinstance(case, dict):
            f.add(ERROR, skill, "BAD_CASE", f"{where} is not an object")
            continue

        if not isinstance(case.get("id"), int):
            f.add(ERROR, skill, "BAD_ID", f"{where}.id must be an integer")
        prompt = case.get("prompt")
        if not isinstance(prompt, str) or not prompt.strip():
            f.add(ERROR, skill, "EMPTY_PROMPT", f"{where}.prompt must be a non-empty string")
        elif is_placeholder(prompt):
            f.add(WARN, skill, "PLACEHOLDER", f"{where}.prompt is still a TODO")

        expected = case.get("expected_output")
        if not isinstance(expected, str) or not expected.strip():
            f.add(
                ERROR,
                skill,
                "EMPTY_EXPECTED",
                f"{where}.expected_output must be a non-empty string",
            )
        elif ARTEFACT_LITERAL_RE.search(expected):
            f.add(
                ERROR,
                skill,
                "ARTEFACT_PATH_LITERAL",
                f"{where}.expected_output hard-codes an artefact path; name the ai-path kind instead",
            )

        files = case.get("files", [])
        if not isinstance(files, list):
            f.add(ERROR, skill, "BAD_FILES", f"{where}.files must be a list")
        else:
            for ref in files:
                if not isinstance(ref, str):
                    f.add(ERROR, skill, "BAD_FILES", f"{where}.files entries must be strings")
                    continue
                # The documented convention is skill-root-relative
                # ("evals/files/x"). Only that form is accepted. An
                # evals-relative reference ("files/x") is an error.
                at_root = (skill_dir / ref).exists()
                at_evals = (skill_dir / "evals" / ref).exists()
                if not at_root and not at_evals:
                    f.add(
                        ERROR,
                        skill,
                        "MISSING_FILE",
                        f"{where}.files references {ref!r}, which resolves under "
                        f"neither the skill root nor evals/",
                    )
                elif at_evals and not at_root:
                    f.add(
                        ERROR,
                        skill,
                        "FILE_PATH_BASE",
                        f"{where}.files uses evals-relative {ref!r}; the schema says "
                        f"skill-root-relative ({'evals/' + ref!r})",
                    )
            if files and not files_dir.exists():
                f.add(WARN, skill, "NO_FILES_DIR", f"{where}.files set but evals/files/ is absent")

        expectations = case.get("expectations")
        assertions = case.get("assertions")

        for key, value in (("expectations", expectations), ("assertions", assertions)):
            if value is None:
                continue
            if not isinstance(value, list) or not value:
                f.add(ERROR, skill, "NO_EXPECTATIONS", f"{where}.{key} must be a non-empty list")
                continue
            for item in value:
                if not isinstance(item, str) or not item.strip():
                    f.add(ERROR, skill, "BAD_EXPECTATION", f"{where}.{key} has an empty entry")
                elif is_placeholder(item):
                    f.add(WARN, skill, "PLACEHOLDER", f"{where}.{key} is still a TODO")
                if isinstance(item, str) and ARTEFACT_LITERAL_RE.search(item):
                    f.add(
                        ERROR,
                        skill,
                        "ARTEFACT_PATH_LITERAL",
                        f"{where}.{key} hard-codes an artefact path; name the ai-path kind instead",
                    )

        if expectations is None and assertions is None:
            f.add(
                ERROR,
                skill,
                "NO_EXPECTATIONS",
                f"{where} has neither 'expectations' nor 'assertions'",
            )
        elif expectations is None or assertions is None:
            mirror_only.append(where)

    if mirror_only:
        present = "expectations"
        f.add(
            WARN,
            skill,
            "NO_ASSERTIONS_MIRROR",
            f"{len(mirror_only)} case(s) carry {present!r} only; external runners "
            f"read the other key from the same evals/evals.json and grade nothing",
        )


def check_eval_set(skill: str, skill_dir: Path, f: Findings) -> None:
    path = skill_dir / "evals" / "eval_set.json"
    data, err = load_json(path)
    if err == "missing":
        f.add(WARN, skill, "MISSING_TRIGGER_SET", "no evals/eval_set.json")
        return
    if err:
        f.add(ERROR, skill, "BAD_JSON", f"evals/eval_set.json: {err}")
        return
    if not isinstance(data, list):
        f.add(ERROR, skill, "BAD_SHAPE", "eval_set.json must be a list")
        return

    fires = 0
    quiet = 0
    seen: Dict[str, bool] = {}
    for index, entry in enumerate(data):
        where = f"eval_set[{index}]"
        if not isinstance(entry, dict):
            f.add(ERROR, skill, "BAD_ENTRY", f"{where} is not an object")
            continue
        query = entry.get("query")
        if not isinstance(query, str) or not query.strip():
            f.add(ERROR, skill, "EMPTY_QUERY", f"{where}.query must be a non-empty string")
            continue
        if is_placeholder(query):
            f.add(WARN, skill, "PLACEHOLDER", f"{where}.query is still a TODO")
        should = entry.get("should_trigger")
        if not isinstance(should, bool):
            f.add(ERROR, skill, "BAD_FLAG", f"{where}.should_trigger must be true or false")
            continue
        key = query.strip().lower()
        if key in seen:
            f.add(WARN, skill, "DUPLICATE_QUERY", f"{where}.query repeats an earlier query")
        seen[key] = should
        fires += int(should)
        quiet += int(not should)

    if fires < MIN_TRIGGERS_PER_SIDE:
        f.add(
            WARN,
            skill,
            "THIN_POSITIVES",
            f"{fires} should_trigger query/queries; want at least {MIN_TRIGGERS_PER_SIDE}",
        )
    if quiet < MIN_TRIGGERS_PER_SIDE:
        f.add(
            WARN,
            skill,
            "THIN_NEGATIVES",
            f"{quiet} near-miss query/queries; want at least {MIN_TRIGGERS_PER_SIDE}",
        )


def main(argv: List[str]) -> int:
    parser = argparse.ArgumentParser(
        description="Validate skill evals in this repo's convention.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument("skills", nargs="*", help="Skill directories (default: all)")
    parser.add_argument(
        "--all", action="store_true", help="also report skills that have no evals/ at all"
    )
    parser.add_argument(
        "--require-assertions",
        action="store_true",
        help="treat a missing 'assertions' mirror as an error, not a warning",
    )
    parser.add_argument(
        "--ci",
        action="store_true",
        help="treat every finding except a missing eval suite as an error",
    )
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    parser.add_argument(
        "--root",
        help="Project root whose skills are checked (default: the current directory)",
    )
    args = parser.parse_args(argv)

    root = project_root(args.root)
    # A positional that points at an existing skill directory is used as-is, so
    # the tool can check a scratch tree outside the repo. Anything else is a
    # name filter applied under the project root.
    direct: List[Path] = []
    names: List[str] = []
    for entry in args.skills:
        candidate = Path(entry).expanduser()
        if candidate.is_dir() and (candidate / "SKILL.md").exists():
            direct.append(candidate.resolve())
        else:
            names.append(entry)

    if names:
        targets = direct + [
            d for d in skill_dirs(root, names) if d.resolve() not in set(direct)
        ]
    elif direct:
        targets = direct
    else:
        targets = skill_dirs(root)
    if not targets:
        print(f"no SKILL.md found for {args.skills or root}", file=sys.stderr)
        return 1

    findings = Findings()
    checked = 0
    skipped = 0
    for skill_dir in targets:
        meta = read_skill(skill_dir)["meta"]
        name = str(meta.get("name") or skill_dir.name)
        has_evals = (skill_dir / "evals").is_dir()
        if not has_evals:
            if args.all:
                checked += 1
                findings.add(WARN, name, "NO_EVAL_SUITE", "no evals/ directory")
            else:
                skipped += 1
            continue
        checked += 1
        check_evals_json(name, skill_dir, findings)
        check_eval_set(name, skill_dir, findings)

    if args.require_assertions:
        findings.items = [
            (ERROR if code == "NO_ASSERTIONS_MIRROR" else level, skill, code, msg)
            for level, skill, code, msg in findings.items
        ]

    if args.ci:
        suite_codes = {"NO_EVAL_SUITE", "MISSING_EVALS"}
        findings.items = [
            (level if code in suite_codes else ERROR, skill, code, msg)
            for level, skill, code, msg in findings.items
        ]

    findings.items.sort(key=lambda row: (row[0] != ERROR, row[1], row[2]))

    if args.json:
        import json

        print(
            json.dumps(
                {
                    "checked": checked,
                    "skipped": skipped,
                    "findings": [
                        {"level": level, "skill": skill, "code": code, "message": msg}
                        for level, skill, code, msg in findings.items
                    ],
                },
                indent=2,
            )
        )
    else:
        for level, skill, code, message in findings.items:
            print(f"{level.upper():5} {skill}: [{code}] {message}")
        errors = sum(1 for level, *_ in findings.items if level == ERROR)
        warnings = len(findings.items) - errors
        print(
            f"\n{checked} skill(s) checked, {skipped} skipped, "
            f"{errors} error(s), {warnings} warning(s)"
        )

    if findings.has_errors():
        return 1
    if args.ci:
        return 0
    return 10 if findings.items else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
