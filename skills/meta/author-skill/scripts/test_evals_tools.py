#!/usr/bin/env python3
"""Tests for scripts/validate_evals.py, run_trigger_evals.py, skillforge_evals.py.

Each case builds a throwaway skill tree, runs one tool against it, and asserts on
exit code plus reported finding codes. The trigger-runner scoring cases import
the module and inject a fake model, so nothing here touches the network.

USAGE
    python3 scripts/test_evals_tools.py         exit 0 when every case passes
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Optional

HERE = Path(__file__).resolve().parent
# The repo root that holds the skills being tested. Found, not assumed: these
# tests live in author-skill/scripts, so a fixed number of parents encodes the
# stage layout and breaks silently when a skill moves.
sys.path.insert(0, str(HERE))
from _common import project_root, skill_dirs  # noqa: E402

# Walk up until a level holds MORE than one skill: author-skill's own directory
# holds exactly one (itself), so the repo root is the first ancestor with several.
REPO = HERE.parent.parent
while REPO != REPO.parent and len(skill_dirs(REPO)) < 2:
    REPO = REPO.parent
VALIDATE = HERE / "validate_evals.py"
TRIGGER = HERE / "run_trigger_evals.py"
CONVERT = HERE / "skillforge_evals.py"

sys.path.insert(0, str(HERE))

import _common as common  # noqa: E402
import run_trigger_evals as rte  # noqa: E402


def find(name: str) -> list[Path]:
    """The skill directory for `name`, wherever the layout puts it."""
    hits = [d for d in skill_dirs(REPO) if d.name == name]
    assert hits, f"no skill directory named {name} under {REPO}"
    return hits


def run(script: Path, *args: str, cwd: Optional[str] = None) -> tuple[int, str]:
    proc = subprocess.run(
        [sys.executable, str(script), *args],
        capture_output=True,
        text=True,
        cwd=cwd or str(REPO),
    )
    return proc.returncode, proc.stdout + proc.stderr


def make_skill(root: Path, name: str, *, frontmatter_extra: str = "") -> Path:
    skill = root / name
    (skill / "evals" / "files" / "case-1").mkdir(parents=True)
    (skill / "SKILL.md").write_text(
        "---\n"
        f"name: {name}\n"
        f"description: Use when testing {name}. Trigger words go here.\n"
        f"{frontmatter_extra}"
        "---\n\n# Skill\n",
        encoding="utf-8",
    )
    (skill / "evals" / "files" / "case-1" / "input.txt").write_text("data\n", encoding="utf-8")
    write_evals(skill, name)
    write_triggers(skill)
    return skill


def write_evals(skill: Path, name: str, *, keys: tuple[str, ...] = ("expectations", "assertions"),
                files: list[str] | None = None, prompt: str = "Do the thing.") -> None:
    case = {"id": 1, "prompt": prompt, "expected_output": "The thing is done."}
    if files is None:
        files = ["evals/files/case-1/input.txt"]
    case["files"] = files
    for key in keys:
        case[key] = ["The output names the thing."]
    (skill / "evals" / "evals.json").write_text(
        json.dumps({"skill_name": name, "evals": [case]}, indent=2), encoding="utf-8"
    )


def write_triggers(skill: Path, positives: int = 3, negatives: int = 3) -> None:
    entries = [
        {"query": f"please do the thing number {i}", "should_trigger": True} for i in range(positives)
    ] + [
        {"query": f"unrelated request {i}", "should_trigger": False} for i in range(negatives)
    ]
    (skill / "evals" / "eval_set.json").write_text(json.dumps(entries, indent=2), encoding="utf-8")


CASES = []


def case(name: str):
    def wrap(fn):
        CASES.append((name, fn))
        return fn

    return wrap


# --- validate_evals.py ------------------------------------------------------


@case("clean tree validates")
def _(tmp: Path) -> None:
    skill = make_skill(tmp, "alpha")
    code, out = run(VALIDATE, str(skill))
    assert code == 0, out


@case("hard-coded artefact path in an assertion is an error")
def _(tmp: Path) -> None:
    skill = make_skill(tmp, "alpha")
    path = skill / "evals" / "evals.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    seeded = "The spec file lands under .ai/specs/ with a dated name."
    data["evals"][0]["expectations"] = [seeded]
    data["evals"][0]["assertions"] = [seeded]
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    code, out = run(VALIDATE, str(skill))
    assert code == 1 and out.count("ARTEFACT_PATH_LITERAL") == 2, out


@case("no expectations and no assertions is an error")
def _(tmp: Path) -> None:
    skill = make_skill(tmp, "alpha")
    write_evals(skill, "alpha", keys=())
    code, out = run(VALIDATE, str(skill))
    assert code == 1 and "NO_EXPECTATIONS" in out, out


@case("missing mirror key is a warning by default")
def _(tmp: Path) -> None:
    skill = make_skill(tmp, "alpha")
    write_evals(skill, "alpha", keys=("expectations",))
    code, out = run(VALIDATE, str(skill))
    assert code == 10 and "NO_ASSERTIONS_MIRROR" in out, out


@case("--require-assertions turns the mirror into an error")
def _(tmp: Path) -> None:
    skill = make_skill(tmp, "alpha")
    write_evals(skill, "alpha", keys=("expectations",))
    code, out = run(VALIDATE, "--require-assertions", str(skill))
    assert code == 1 and "NO_ASSERTIONS_MIRROR" in out, out


@case("file path relative to skill root passes")
def _(tmp: Path) -> None:
    skill = make_skill(tmp, "alpha")
    code, out = run(VALIDATE, str(skill))
    assert code == 0 and "FILE_PATH_BASE" not in out, out


@case("evals-relative file path is an error")
def _(tmp: Path) -> None:
    skill = make_skill(tmp, "alpha")
    write_evals(skill, "alpha", files=["files/case-1/input.txt"])
    code, out = run(VALIDATE, str(skill))
    assert code == 1 and "FILE_PATH_BASE" in out, out
    assert "evals/files/case-1/input.txt" in out, out


@case("dangling file reference is an error")
def _(tmp: Path) -> None:
    skill = make_skill(tmp, "alpha")
    write_evals(skill, "alpha", files=["evals/files/nope/missing.txt"])
    code, out = run(VALIDATE, str(skill))
    assert code == 1 and "MISSING_FILE" in out, out


@case("TODO prompts are flagged")
def _(tmp: Path) -> None:
    skill = make_skill(tmp, "alpha")
    write_evals(skill, "alpha", prompt="TODO: write the prompt")
    code, out = run(VALIDATE, str(skill))
    assert code == 10 and "PLACEHOLDER" in out, out


@case("thin trigger set is flagged on both sides")
def _(tmp: Path) -> None:
    skill = make_skill(tmp, "alpha")
    write_triggers(skill, positives=1, negatives=1)
    code, out = run(VALIDATE, str(skill))
    assert code == 10 and "THIN_POSITIVES" in out and "THIN_NEGATIVES" in out, out


@case("malformed evals.json is an error, not a crash")
def _(tmp: Path) -> None:
    skill = make_skill(tmp, "alpha")
    (skill / "evals" / "evals.json").write_text("{not json", encoding="utf-8")
    code, out = run(VALIDATE, str(skill))
    assert code == 1 and "BAD_JSON" in out and "Traceback" not in out, out


@case("json output is parseable")
def _(tmp: Path) -> None:
    skill = make_skill(tmp, "alpha")
    write_evals(skill, "alpha", keys=("expectations",))
    code, out = run(VALIDATE, "--json", str(skill))
    payload = json.loads(out[out.index("{") :])
    codes = {f["code"] for f in payload["findings"]}
    assert code == 10 and "NO_ASSERTIONS_MIRROR" in codes, out


@case("this repo validates with no errors")
def _(tmp: Path) -> None:
    code, out = run(VALIDATE)
    assert code in (0, 10), out
    assert "error(s)" in out and "0 error(s)" in out, out


@case("--ci fails on a missing trigger set")
def _(tmp: Path) -> None:
    skill = make_skill(tmp, "alpha")
    (skill / "evals" / "eval_set.json").unlink()
    code, out = run(VALIDATE, "--ci", str(skill))
    assert code == 1 and "MISSING_TRIGGER_SET" in out, out


@case("--ci fails on an evals-relative fixture path")
def _(tmp: Path) -> None:
    skill = make_skill(tmp, "alpha")
    write_evals(skill, "alpha", files=["files/case-1/input.txt"])
    code, out = run(VALIDATE, "--ci", str(skill))
    assert code == 1 and "FILE_PATH_BASE" in out, out


@case("--ci fails on a placeholder prompt")
def _(tmp: Path) -> None:
    skill = make_skill(tmp, "alpha")
    write_evals(skill, "alpha", prompt="TODO: write the prompt")
    code, out = run(VALIDATE, "--ci", str(skill))
    assert code == 1 and "PLACEHOLDER" in out, out


@case("--ci passes on a missing eval suite and reports it once")
def _(tmp: Path) -> None:
    make_skill(tmp, "alpha")
    bare = tmp / "beta"
    bare.mkdir()
    (bare / "SKILL.md").write_text(
        "---\nname: beta\ndescription: Use when testing beta.\n---\n\n# Skill\n",
        encoding="utf-8",
    )
    code, out = run(VALIDATE, "--all", "--ci", "--root", str(tmp))
    assert code == 0 and out.count("NO_EVAL_SUITE") == 1, out


# --- skillforge_evals.py ----------------------------------------------------


def write_skillforge_evals(skill: Path, *, runs: int = 1) -> None:
    scen = skill / "evals" / "scenarios"
    scen.mkdir(parents=True, exist_ok=True)
    (scen / "01-export.md").write_text(
        "---\n"
        'task: "Add a CSV export endpoint"\n'
        'baseline_failure: "Leaks the raw DB cursor"\n'
        "assertions:\n"
        '  - "Rows are streamed"\n'
        f"runs: {runs}\n"
        "---\n"
        "Repo has app/main.py.\n",
        encoding="utf-8",
    )
    (skill / "evals" / "triggers.json").write_text(
        json.dumps(
            {
                "positive": ["add a csv export", "stream a table as csv"],
                "near_miss": ["fix the login bug", "what does ECONNREFUSED mean", "rename a variable"],
                "holdout": ["export the users table"],
            },
            indent=2,
        ),
        encoding="utf-8",
    )


@case("converter writes both keys and negates the baseline failure")
def _(tmp: Path) -> None:
    skill = make_skill(tmp, "alpha")
    shutil.rmtree(skill / "evals" / "files")
    write_skillforge_evals(skill)
    code, out = run(CONVERT, str(skill))
    assert code == 0, out
    data = json.loads((skill / "evals" / "evals.json").read_text(encoding="utf-8"))
    ev = data["evals"][0]
    assert ev["expectations"] == ev["assertions"], ev
    assert any("does NOT exhibit this baseline failure" in e for e in ev["expectations"]), ev
    assert "baseline failure" not in ev["expected_output"], ev


@case("converter expands runs into sibling cases")
def _(tmp: Path) -> None:
    skill = make_skill(tmp, "alpha")
    shutil.rmtree(skill / "evals" / "files")
    write_skillforge_evals(skill, runs=3)
    code, out = run(CONVERT, str(skill))
    assert code == 0, out
    data = json.loads((skill / "evals" / "evals.json").read_text(encoding="utf-8"))
    assert len(data["evals"]) == 3, data
    assert [c["id"] for c in data["evals"]] == [1, 2, 3], data


@case("converter maps triggers to eval_set.json")
def _(tmp: Path) -> None:
    skill = make_skill(tmp, "alpha")
    shutil.rmtree(skill / "evals" / "files")
    write_skillforge_evals(skill)
    code, out = run(CONVERT, str(skill))
    assert code == 0, out
    entries = json.loads((skill / "evals" / "eval_set.json").read_text(encoding="utf-8"))
    assert len(entries) == 6, entries
    assert sum(1 for e in entries if e["should_trigger"]) == 3, entries
    assert sum(1 for e in entries if not e["should_trigger"]) == 3, entries


@case("converter skips TODO scenarios without crashing")
def _(tmp: Path) -> None:
    skill = make_skill(tmp, "alpha")
    shutil.rmtree(skill / "evals" / "files")
    scen = skill / "evals" / "scenarios"
    scen.mkdir(parents=True, exist_ok=True)
    (scen / "01-todo.md").write_text(
        '---\ntask: "TODO: the prompt"\nbaseline_failure: "TODO"\n'
        'assertions:\n  - "TODO: an assertion"\n---\n',
        encoding="utf-8",
    )
    code, out = run(CONVERT, str(skill))
    assert code == 2, out
    assert "skipped" in out, out


@case("converter refuses a directory with no SkillForge input")
def _(tmp: Path) -> None:
    skill = make_skill(tmp, "alpha")
    code, out = run(CONVERT, str(skill))
    assert code == 1 and "nothing to convert" in out, out


@case("converted output then validates clean")
def _(tmp: Path) -> None:
    skill = make_skill(tmp, "alpha")
    shutil.rmtree(skill / "evals" / "files")
    write_skillforge_evals(skill, runs=2)
    assert run(CONVERT, str(skill))[0] == 0
    code, out = run(VALIDATE, str(skill))
    assert code == 0, out


# --- run_trigger_evals.py --------------------------------------------------


class FakeRoster:
    def render(self) -> str:
        return "- alpha: does alpha things\n- beta: does beta things"

    entries = ["- alpha: a", "- beta: b"]
    auto = ["alpha", "beta"]
    human_only: list[str] = []


@case("scoring marks a missed trigger")
def _(tmp: Path) -> None:
    results = rte.run_queries([("alpha", "do alpha", True)], FakeRoster(), lambda s, q: [], ["alpha", "beta"])
    assert results[0].code == "MISSED_TRIGGER" and not results[0].passed, results


@case("scoring marks an over-trigger on a near miss")
def _(tmp: Path) -> None:
    results = rte.run_queries(
        [("alpha", "do beta", False)], FakeRoster(), lambda s, q: ["alpha"], ["alpha", "beta"]
    )
    assert results[0].code == "OVER_TRIGGER" and not results[0].passed, results


@case("scoring passes the two correct answers")
def _(tmp: Path) -> None:
    picks = {"do alpha": ["alpha"], "do beta": ["beta"]}
    results = rte.run_queries(
        [("alpha", "do alpha", True), ("alpha", "do beta", False)],
        FakeRoster(),
        lambda s, q: picks[q],
        ["alpha", "beta"],
    )
    assert all(r.passed for r in results), results


@case("provider failure is reported, not swallowed")
def _(tmp: Path) -> None:
    def boom(system: str, query: str):
        raise ValueError("no JSON object in reply: 'sorry'")

    results = rte.run_queries([("alpha", "do alpha", True)], FakeRoster(), boom, ["alpha"])
    assert results[0].code == "PROVIDER_ERROR" and "no JSON" in (results[0].error or ""), results


@case("reply parsing tolerates code fences and case")
def _(tmp: Path) -> None:
    picks = rte.parse_picks('```json\n{"load": ["Alpha"]}\n```', ["alpha", "beta"])
    assert picks == ["alpha"], picks


@case("reply parsing tolerates prose around the object")
def _(tmp: Path) -> None:
    picks = rte.parse_picks('I would load: {"load": ["beta"]} — that is all.', ["alpha", "beta"])
    assert picks == ["beta"], picks


@case("dry run needs no model and lists the roster")
def _(tmp: Path) -> None:
    code, out = run(TRIGGER, "--dry-run")
    assert code == 0, out
    assert "roster:" in out and "queries:" in out, out
    assert "human-invoked" in out, out


@case("dry run on a named skill scopes the roster")
def _(tmp: Path) -> None:
    # The positional filter matches a path relative to the root, so it carries the
    # stage folder the skill sits in. A bare name no longer selects anything.
    rel = next(d for d in skill_dirs(REPO) if d.name == "retrospective")
    code, out = run(TRIGGER, "--dry-run", str(rel.relative_to(REPO)))
    assert code == 0, out
    assert "/" in out and "queries:" in out, out


@case("missing model is a usage error, not a crash")
def _(tmp: Path) -> None:
    code, out = run(TRIGGER)
    assert code == 1 and "--model is required" in out and "Traceback" not in out, out


@case("human-only skills are kept out of the model roster")
def _(tmp: Path) -> None:
    roster = rte.build_roster(REPO, find("grill-to-spec") + find("retrospective"))
    assert "grill-to-spec" in roster.human_only, roster.human_only
    assert "grill-to-spec" not in roster.auto, roster.auto
    assert not any("grill-to-spec:" in entry for entry in roster.entries), roster.entries


@case("a skill outside the repo still joins the roster")
def _(tmp: Path) -> None:
    outside = make_skill(tmp, "scratch-skill")
    roster = rte.build_roster(REPO, [outside])
    assert "scratch-skill" in roster.auto, roster.auto
    assert any(entry.startswith("- scratch-skill:") for entry in roster.entries), roster.entries
    # Its positives are winnable, which is the whole reason it has to be there.
    cases, _, _ = rte.collect_cases(REPO, [outside], limit=0)
    assert any(skill == "scratch-skill" for skill, _, _ in cases), cases


@case("human-only positives are not scored, only their near misses")
def _(tmp: Path) -> None:
    cases, notes, _ = rte.collect_cases(REPO, find("grill-to-spec"), limit=0)
    assert cases, "expected the near misses to survive"
    assert all(should is False for _, _, should in cases), cases
    assert all(not any(skill == "grill-to-spec" and should for skill, _, should in cases) for _ in [0])
    assert any("not router-testable" in note for note in notes), notes

@case("a nested skills/ directory is found without --root")
def _(tmp: Path) -> None:
    # The layout this repo uses: <project>/skills/<stage>/<skill>/SKILL.md.
    nested = tmp / "project"
    make_skill(nested / "skills" / "build", "nested-skill")
    code, out = run(TRIGGER, "--dry-run", cwd=str(nested))
    assert code == 0, out
    assert "queries:" in out, out
    assert "no skills with evals found" not in out, out


@case("a skill three levels down is still scanned")
def _(tmp: Path) -> None:
    # Depth 3 is the limit the stage layout needs: skills/<stage>/<skill>.
    nested = tmp / "project"
    make_skill(nested / "skills" / "a" / "b", "deep-skill")
    root = common.find_skill_root(nested)
    names = [d.name for d in common.skill_dirs(root)]
    assert "deep-skill" in names, names


@case("an empty project still reports no skills, without a traceback")
def _(tmp: Path) -> None:
    empty = tmp / "empty"
    empty.mkdir()
    code, out = run(TRIGGER, "--dry-run", cwd=str(empty))
    assert code == 1, out
    assert "no skills with evals found" in out, out
    assert "Traceback" not in out, out


def main() -> int:
    failed = 0
    for name, fn in CASES:
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw)
            try:
                fn(tmp)
            except AssertionError as exc:
                failed += 1
                print(f"FAIL {name}\n     {str(exc)[:600]}")
            except Exception as exc:  # noqa: BLE001 - report, do not abort the suite
                failed += 1
                print(f"ERROR {name}\n      {type(exc).__name__}: {exc}")
            else:
                print(f"ok   {name}")
    print(f"\n{len(CASES) - failed}/{len(CASES)} case(s) passed")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
