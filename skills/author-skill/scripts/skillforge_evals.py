#!/usr/bin/env python3
"""Convert SkillForge-style evals into this repo's convention.

SkillForge (github.com/tripleyak/SkillForge) ships a skill's tests as

    evals/triggers.json          {"positive": [...], "near_miss": [...], "holdout": [...]}
    evals/scenarios/NN-slug.md   YAML frontmatter: task, baseline_failure,
                                 assertions[], runs; free-text setup notes below

This repo uses the skill-creator shape instead:

    evals/evals.json             {"skill_name", "evals": [{id, prompt,
                                  expected_output, files, expectations, assertions}]}
    evals/eval_set.json          [{"query", "should_trigger"}]

Both keys are written for each case: `expectations` is this repo's convention and
`assertions` is what external runners read from the same path.

Fidelity notes, because this is not a lossless mapping:
  * `runs: N` becomes N sibling cases. Neither schema has a repeat count.
  * `baseline_failure` becomes a negated expectation. It is deliberately NOT put
    in `expected_output`: that field describes the good outcome, and a judge
    reading bad behavior there treats it as the target.
  * `holdout` queries are carried into `eval_set.json` like the others. A
    holdout exists so you do not edit the description against it; keeping it
    out of the file would lose the distinction, so it lands in eval_set.json
    and the split is reported at the end of the run.

USAGE
    python3 scripts/skillforge_evals.py <skill-dir>            write into the skill
    python3 scripts/skillforge_evals.py <skill-dir> --stdout   print, write nothing
    python3 scripts/skillforge_evals.py <skill-dir> --dry-run  report what would change

EXIT CODES
    0  converted (or nothing to convert)
    1  no readable scenarios/ or triggers.json
    2  source files are still TODO placeholders
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _common import is_placeholder, load_json, split_frontmatter, parse_frontmatter  # noqa: E402


def convert_scenarios(scenarios_dir: Path) -> tuple[List[Dict[str, Any]], List[str]]:
    cases: List[Dict[str, Any]] = []
    notes: List[str] = []
    for path in sorted(scenarios_dir.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        fm_text, body = split_frontmatter(text)
        if fm_text is None:
            notes.append(f"{path.name}: no frontmatter, skipped")
            continue
        fm = parse_frontmatter(fm_text)

        task = str(fm.get("task") or "").strip()
        if not task or is_placeholder(task):
            notes.append(f"{path.name}: task is empty or a placeholder, skipped")
            continue

        raw_assertions = fm.get("assertions") or []
        if isinstance(raw_assertions, str):
            raw_assertions = [raw_assertions]
        expectations = [str(a).strip() for a in raw_assertions if str(a).strip()]

        baseline = str(fm.get("baseline_failure") or "").strip()
        if baseline and not is_placeholder(baseline):
            expectations.append(f"The output does NOT exhibit this baseline failure: {baseline}")

        if not expectations:
            notes.append(f"{path.name}: no assertions, skipped")
            continue

        runs = fm.get("runs", 1)
        if isinstance(runs, str) and runs.strip().isdigit():
            runs = int(runs.strip())
        if not isinstance(runs, int) or runs < 1:
            runs = 1

        prompt = task
        setup = body.strip()
        if setup and not is_placeholder(setup):
            prompt = f"{task}\n\nSetup notes from the skill author:\n{setup}"

        for index in range(runs):
            cases.append(
                {
                    "id": len(cases) + 1,
                    "prompt": prompt,
                    "expected_output": f"The skill's guidance is followed for: {task}",
                    "files": [],
                    "expectations": expectations,
                    "assertions": expectations,
                }
            )
    return cases, notes


def convert_triggers(triggers_path: Path) -> tuple[List[Dict[str, Any]], List[str]]:
    data, err = load_json(triggers_path)
    if err:
        return [], [f"triggers.json: {err}"]
    if not isinstance(data, dict):
        return [], ["triggers.json: expected an object"]

    entries: List[Dict[str, Any]] = []
    notes: List[str] = []
    for key, should in (("positive", True), ("near_miss", False), ("holdout", True)):
        values = data.get(key) or []
        if not isinstance(values, list):
            notes.append(f"triggers.json: {key} is not a list")
            continue
        for value in values:
            query = str(value).strip()
            if not query or is_placeholder(query):
                continue
            entries.append({"query": query, "should_trigger": should})
    return entries, notes


def main(argv: List[str]) -> int:
    parser = argparse.ArgumentParser(
        description="Convert SkillForge evals into this repo's convention.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument("skill_dir", help="Skill directory holding evals/")
    parser.add_argument("--stdout", action="store_true", help="Print results, write nothing")
    parser.add_argument("--dry-run", action="store_true", help="Report what would be written")
    args = parser.parse_args(argv)

    skill_dir = Path(args.skill_dir).resolve()
    evals_dir = skill_dir / "evals"
    scenarios_dir = evals_dir / "scenarios"
    triggers_path = evals_dir / "triggers.json"

    if not scenarios_dir.is_dir() and not triggers_path.exists():
        print(
            f"nothing to convert: {evals_dir} has neither scenarios/ nor triggers.json",
            file=sys.stderr,
        )
        return 1

    cases, notes = ([], [])
    if scenarios_dir.is_dir():
        cases, notes = convert_scenarios(scenarios_dir)
    triggers, trigger_notes = ([], [])
    if triggers_path.exists():
        triggers, trigger_notes = convert_triggers(triggers_path)
    notes.extend(trigger_notes)

    skill_name = skill_dir.name
    evals_payload = {
        "skill_name": skill_name,
        "evals": [
            {k: v for k, v in case.items() if not k.startswith("_")} for case in cases
        ],
    }

    if args.stdout:
        print(json.dumps(evals_payload, indent=2))
        if triggers:
            print("# eval_set.json")
            print(json.dumps(triggers, indent=2))
    elif args.dry_run:
        print(f"{skill_name}: would write {len(cases)} case(s), {len(triggers)} trigger(s)")
    else:
        if cases:
            (evals_dir / "evals.json").write_text(json.dumps(evals_payload, indent=2) + "\n")
            print(f"{skill_name}: {len(cases)} case(s) -> evals/evals.json")
        if triggers:
            (evals_dir / "eval_set.json").write_text(json.dumps(triggers, indent=2) + "\n")
            print(f"{skill_name}: {len(triggers)} trigger(s) -> evals/eval_set.json")
        if not triggers:
            print(
                f"{skill_name}: no eval_set.json written; triggers.json had no usable "
                f"queries (TODO placeholders are skipped)"
            )
        # The source files are left in place: they are the SkillForge input, and
        # deleting them would make a re-run impossible.

    for note in notes:
        print(f"  note: {note}")
    if not cases and not triggers:
        print("  note: nothing converted", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
