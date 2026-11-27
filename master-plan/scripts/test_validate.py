#!/usr/bin/env python3
"""Tests for validate_pack.py. Each case mutates a clean pack and asserts one finding.

USAGE
    python3 scripts/test_validate.py        exit 0 when every case passes
"""

import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
VALIDATOR = HERE / "validate_pack.py"
FIXTURE = HERE.parent / "evals" / "files" / "clean-pack"

DOCS = [
    "00-index.md", "01-scope-statement.md", "02-requirements.md",
    "03-architecture.md", "04-design.md", "05-phases-wbs.md",
    "06-delegated-and-open.md",
]


def run(pack, *flags):
    proc = subprocess.run(
        [sys.executable, str(VALIDATOR), str(pack), *flags],
        capture_output=True, text=True,
    )
    return proc.returncode, proc.stdout + proc.stderr


def codes(output):
    return set(re.findall(r":\s([A-Z][A-Z_]+)\s", output))


def fresh(tmp):
    pack = Path(tmp) / "pack"
    shutil.copytree(FIXTURE, pack)
    return pack


def edit(pack, name, old, new):
    path = pack / name
    text = path.read_text(encoding="utf-8")
    assert old in text, f"fixture drift: {old!r} not in {name}"
    path.write_text(text.replace(old, new, 1), encoding="utf-8")


CASES = []


def case(name, expect, exit_code=1):
    def wrap(fn):
        CASES.append((name, expect, exit_code, fn))
        return fn
    return wrap


@case("clean pack", set(), 0)
def _(pack):
    return pack


@case("requirement with no work package", {"UNCOVERED_REQ"})
def _(pack):
    edit(pack, "05-phases-wbs.md", "| R4 |", "| R99 |")
    return pack


@case("work package with no trace", {"ORPHAN_WP"})
def _(pack):
    edit(pack, "05-phases-wbs.md",
         "| WP-2.1.1 | Partner receipt notification | [ENABLER] for WP-1.2.2 |",
         "| WP-2.1.1 | Partner receipt notification | — |")
    return pack


@case("work package over five days", {"WP_TOO_BIG"})
def _(pack):
    edit(pack, "05-phases-wbs.md", "| R3 | backend dev | 4 |", "| R3 | backend dev | 9 |")
    return pack


@case("work package with an empty field", {"WP_MISSING_FIELD"})
def _(pack):
    edit(pack, "05-phases-wbs.md", "| R4 | backend dev | 2 |", "| R4 |  | 2 |")
    return pack


@case("dependency on a missing package", {"WP_BAD_DEP"})
def _(pack):
    edit(pack, "05-phases-wbs.md", "| 4 | WP-1.1.1 | P1 |", "| 4 | WP-9.9.9 | P1 |")
    return pack


@case("dependency cycle", {"PHASE_CYCLE"})
def _(pack):
    edit(pack, "05-phases-wbs.md",
         "| R1,R2,R20,R21 | backend dev | 4 | — | P1 |",
         "| R1,R2,R20,R21 | backend dev | 4 | WP-2.1.1 | P1 |")
    return pack


@case("phase without exit criteria", {"PHASE_NO_EXIT"})
def _(pack):
    edit(pack, "05-phases-wbs.md",
         "| a sandbox charge fires a verified webhook |", "|  |")
    return pack


@case("open question without an owner", {"OPEN_NO_OWNER"})
def _(pack):
    edit(pack, "06-delegated-and-open.md", "| Dana Reyes | 2026-12-01 |", "|  | 2026-12-01 |")
    return pack


@case("pinned decision without a source", {"PIN_NO_SOURCE"})
def _(pack):
    edit(pack, "03-architecture.md", "| Cursor pagination, not offset | R1 |",
         "| Cursor pagination, not offset |  |")
    return pack


@case("empty out of scope", {"EMPTY_OUT_OF_SCOPE"})
def _(pack):
    text = (pack / "01-scope-statement.md").read_text(encoding="utf-8")
    head, _, _ = text.partition("## Out of scope")
    rest = text[len(head):].split("## Deferred", 1)[1]
    (pack / "01-scope-statement.md").write_text(
        head + "\n## Out of scope\n\n## Deferred" + rest, encoding="utf-8")
    return pack


@case("placeholder with no open question", {"TBD_WITHOUT_OPEN"})
def _(pack):
    edit(pack, "04-design.md", "## Screens", "## Screens\n\nTBD by the implementer.")
    return pack


@case("ready pack that delegates nothing", {"NO_DELEGATED"})
def _(pack):
    edit(pack, "06-delegated-and-open.md",
         "| D1 | module and file layout | receiving architect | internal, cheap to change | P1 | contained in one phase |",
         "| — | — | — | — | — | — |")
    return pack


@case("missing document", {"MISSING_DOC"})
def _(pack):
    (pack / "04-design.md").unlink()
    return pack


@case("requirement without a priority", {"REQ_MISSING_FIELD"})
def _(pack):
    edit(pack, "02-requirements.md", "| R2 | A line item shows amount, tax, and description | M |",
         "| R2 | A line item shows amount, tax, and description |  |")
    return pack


def sealed_then_edited(tmp):
    pack = fresh(tmp)
    code, out = run(pack, "--seal")
    assert code == 0, out
    (pack / "05-phases-wbs.md").write_text(
        (pack / "05-phases-wbs.md").read_text(encoding="utf-8") + "\nEdited after seal.\n",
        encoding="utf-8")
    return pack


def emit_writes_json(tmp):
    pack = fresh(tmp)
    code, out = run(pack, "--emit")
    assert code == 0, out
    data = json.loads((pack / "pack.json").read_text(encoding="utf-8"))
    assert len(data["requirements"]) == 4, data["requirements"]
    assert len(data["non_functional"]) == 2, data["non_functional"]
    assert len(data["work_packages"]) == 5, data["work_packages"]
    covered = {r for wp in data["work_packages"] for r in wp["traces"]}
    assert "R20" in covered, covered
    return pack


def main():
    failures = 0
    with tempfile.TemporaryDirectory() as tmp:
        for i, (name, expect, exit_code, fn) in enumerate(CASES):
            sub = Path(tmp) / f"case{i}"
            sub.mkdir()
            pack = fn(fresh(sub))
            code, out = run(pack)
            got = codes(out)
            ok = got == expect and code == exit_code
            print(f"{'PASS' if ok else 'FAIL'}  {name}")
            if not ok:
                failures += 1
                print(f"      expected codes={expect or '{}'} exit={exit_code}")
                print(f"      got      codes={got or '{}'} exit={code}")
                for line in out.strip().splitlines():
                    print(f"      {line}")

        sub = Path(tmp) / "sealed"
        sub.mkdir()
        pack = sealed_then_edited(sub)
        code, out = run(pack, "--seal")
        ok = code == 3 and "SEAL_STALE" in out and "FROZEN" in out
        print(f"{'PASS' if ok else 'FAIL'}  sealed pack refuses a re-seal")
        if not ok:
            failures += 1
            print(f"      exit={code}\n{out}")

        sub = Path(tmp) / "emit"
        sub.mkdir()
        try:
            emit_writes_json(sub)
            print("PASS  --emit writes a complete pack.json")
        except AssertionError as exc:
            failures += 1
            print(f"FAIL  --emit writes a complete pack.json: {exc}")

    total = len(CASES) + 2
    print(f"\n{total - failures}/{total} passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
