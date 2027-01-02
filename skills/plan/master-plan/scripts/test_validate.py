#!/usr/bin/env python3
"""Spec-conformance suite for validate_pack.py.

Each case mutates a clean pack and asserts the exact set of findings, by code and
by count, plus the exit code.

USAGE
    python3 scripts/test_validate.py        exit 0 when every case passes

WHAT IT GUARDS
    - every finding code in references/gate.md is exercised by a passing case
    - every finding code the validator emits is declared in references/gate.md
    - findings name the right document, the right code, and the right count
    - a clean pack stays silent; a plain run writes no file
    - the seal, the freeze, and the version-folder rules
    - ids survive a version: nothing is dropped, a withdrawal states a reason,
      and the changelog keeps resolving
    - no case passes by crashing: a traceback is never a pass
"""

import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
VALIDATOR = HERE / "validate_pack.py"
GATE = HERE.parent / "references" / "gate.md"
FIXTURE = HERE.parent / "evals" / "files" / "clean-pack" / "v1.0"
INI_FIXTURE = HERE.parent / "evals" / "files" / "clean-pack"
MINI_ROOT = (HERE.parent.parent / "pack-to-issues" / "evals" / "files" / "mini-pack"
             / "2026-01-01-000000-invoice-payments")
OVERSIZE_ROOT = (HERE.parent.parent / "pack-to-issues" / "evals" / "files" / "oversize-pack"
                 / "2026-01-01-000000-invoice-payments")

DOCS = [
    "00-index.md", "01-scope-statement.md", "02-requirements.md",
    "03-architecture.md", "04-design.md", "05-phases-wbs.md",
    "06-delegated-and-open.md",
]

FINDING_RE = re.compile(r"^(?P<path>[^\s:][^:]*):(?P<line>\d+): (?P<code>[A-Z][A-Z_]+) ",
                        re.M)
CHECK_RE = re.compile(r"^\| `([A-Z][A-Z_]+)` \|", re.M)

CHECKS = []
ASSERTED = Counter()      # codes asserted by a passing case
FREE_TEXT_ASSERTED = set()  # codes asserted as prose, e.g. FROZEN on stderr


# ---------------------------------------------------------------- plumbing

def run(pack, *flags):
    proc = subprocess.run(
        [sys.executable, str(VALIDATOR), str(pack), *flags],
        capture_output=True, text=True,
    )
    return proc.returncode, proc.stdout + proc.stderr


def findings(out):
    """(path, line, code) for every finding line, in output order."""
    return [(m.group("path"), int(m.group("line")), m.group("code"))
            for m in FINDING_RE.finditer(out)]


def counts(out):
    return Counter(code for _p, _l, code in findings(out))


def fresh(tmp):
    pack = Path(tmp) / "pack"
    shutil.copytree(FIXTURE, pack)
    return pack


def run_args(*args):
    proc = subprocess.run([sys.executable, str(VALIDATOR), *[str(a) for a in args]],
                          capture_output=True, text=True)
    return proc.returncode, proc.stdout + proc.stderr


def sealed_pack(tmp):
    """(initiative root, v1.0 folder) copied from the clean fixture, not yet sealed."""
    root = Path(tmp) / "ini"
    pack = root / "v1.0"
    shutil.copytree(FIXTURE, pack)
    return root, pack


def seal_pack(root, pack):
    code, out = run(pack, "--seal", "--seal-root", str(root))
    assert code == 0, out
    return code, out


def two_sealed(tmp):
    """v1.0 and v1.1 both sealed at one initiative root. Returns the v1.1 folder."""
    root, v10 = sealed_pack(tmp)
    seal_pack(root, v10)
    v11 = root / "v1.1"
    shutil.copytree(v10, v11)
    edit(v11, "00-index.md", "version: 1.0", "version: 1.1")
    edit(v11, "04-design.md", "## Screens", "## Screens\n\nA new screen.")
    seal_pack(root, v11)
    return v11


def handoff_setup(tmp, source=MINI_ROOT):
    """Project with one initiative and a payload roadmap holding every RQ token."""
    proj = Path(tmp) / "proj"
    ini = proj / "docs" / "plan" / "ini"
    shutil.copytree(source, ini)
    road = proj / "docs" / "roadmap" / "payload"
    road.mkdir(parents=True)
    tokens = " ".join(f"RQ-0{n}" for n in range(1, 9))
    (road / "ROADMAP.md").write_text(
        "slug: payload\nrevision: 1\n\n## REL-1 Invoice payments\n\n" + tokens + "\n",
        encoding="utf-8")
    return proj, ini


def report_of(out, name):
    for line in out.splitlines():
        if line.startswith(name + ": "):
            return json.loads(line[len(name) + 2:])
    raise AssertionError(f"no {name} line in output:\n{out}")


def edit(pack, name, old, new):
    path = pack / name
    text = path.read_text(encoding="utf-8")
    assert old in text, f"fixture drift: {old!r} not in {name}"
    path.write_text(text.replace(old, new, 1), encoding="utf-8")


def estimate_defect(pack):
    """Put an effort figure in one acceptance cell: the defect every shared check needs."""
    edit(pack, "05-phases-wbs.md", "| sandbox timeout retried twice then queued |",
         "| sandbox timeout retried twice then queued, 4 dev-days |")
    return pack


def unattach(pack, token):
    """Drop every index pointer to an id the case is about to remove."""
    path = pack / "00-index.md"
    text = path.read_text(encoding="utf-8")
    text = text.replace(f" (`{token}`)", "").replace(f"| {token} |", "| none |")
    path.write_text(text, encoding="utf-8")


def line_of(path, needle):
    for i, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if line.startswith(needle):
            return i
    raise AssertionError(f"fixture drift: no line starts with {needle!r}")


def check(name, asserts=None):
    """A check that asserts inline; `asserts` declares the codes it expects."""
    if asserts:
        ASSERTED.update(asserts)

    def wrap(fn):
        CHECKS.append((name, fn))
        return fn
    return wrap


def case(name, expect, exit_code=1):
    """Assert exact finding counts and exit code after a mutation."""
    ASSERTED.update(expect)

    def wrap(fn):
        def runner(tmp):
            pack = fn(fresh(tmp))
            code, out = run(pack)
            got = counts(out)
            ok = got == Counter(expect) and code == exit_code
            detail = (f"expected {dict(expect) or '{}'} exit={exit_code}\n"
                      f"got      {dict(got) or '{}'} exit={code}")
            if ok:
                return True, ""
            return False, detail + "\n" + out.strip()
        CHECKS.append((name, runner))
        return fn
    return wrap


def report(name, ok, detail):
    if ok:
        print(f"PASS  {name}")
        return 0
    print(f"FAIL  {name}")
    for line in detail.strip().splitlines():
        print(f"      {line}")
    return 1


# ---------------------------------------------------------------- the clean fixture

@case("clean pack", {}, 0)
def _(pack):
    return pack


@check("a clean pack prints nothing")
def _(tmp):
    code, out = run(fresh(tmp))
    return (code == 0 and out.strip() == ""), f"exit={code} output={out!r}"


@check("a plain run writes no file into the pack")
def _(tmp):
    pack = fresh(tmp)
    before = sorted(p.name for p in pack.iterdir())
    run(pack)
    after = sorted(p.name for p in pack.iterdir())
    return before == after, f"added {sorted(set(after) - set(before))}"


# ---------------------------------------------------------------- requirements

@case("requirement with no work package", {"UNCOVERED_REQ": 1})
def _(pack):
    edit(pack, "05-phases-wbs.md", "| R4 |", "| R99 |")
    return pack


@case("non-functional target with no work package", {"UNCOVERED_REQ": 1})
def _(pack):
    edit(pack, "05-phases-wbs.md", "| R1,R2,R20,R21,R22 |", "| R1,R2,R21,R22 |")
    return pack


@case("requirement without a priority", {"REQ_MISSING_FIELD": 1})
def _(pack):
    edit(pack, "02-requirements.md", "| R2 | A line item shows amount, tax, and description | M |",
         "| R2 | A line item shows amount, tax, and description |  |")
    return pack


@case("requirement with a priority outside M/S/C/W", {"REQ_MISSING_FIELD": 1})
def _(pack):
    edit(pack, "02-requirements.md", "| R2 | A line item shows amount, tax, and description | M |",
         "| R2 | A line item shows amount, tax, and description | H |")
    return pack


@case("requirement without an acceptance criterion or a source",
      {"REQ_MISSING_FIELD": 2})
def _(pack):
    edit(pack, "02-requirements.md",
         "| M | GET returns all lines for the month with a stable cursor | PRD 2.1 |",
         "| M |  | PRD 2.1 |")
    edit(pack, "02-requirements.md",
         "| M | response includes the three fields and they match the stored row | PRD 2.2 |",
         "| M | response includes the three fields and they match the stored row |  |")
    return pack


@case("requirement with no verification method", {"NO_VERIFICATION": 1})
def _(pack):
    edit(pack, "02-requirements.md",
         "| M | response includes the three fields and they match the stored row | PRD 2.2 | test |",
         "| M | response includes the three fields and they match the stored row | PRD 2.2 |  |")
    return pack


@case("a quality category with no target and no stated reason", {"NFR_GAP": 1})
def _(pack):
    edit(pack, "02-requirements.md",
         "- `[no target - safety]` — no physical process and no health-related data.",
         "- nothing recorded for that one.")
    return pack


@case("a category excluded with a reason is covered", {}, 0)
def _(pack):
    edit(pack, "02-requirements.md",
         "`[no target - safety]`", "`[no target - safety]` and accessibility")
    return pack


@case("requirement marked won't is exempt from coverage", {}, 0)
def _(pack):
    edit(pack, "02-requirements.md",
         "| R4 | A partner receives a webhook on successful charge | S |",
         "| R4 | A partner receives a webhook on successful charge | W |")
    edit(pack, "05-phases-wbs.md", "| WP-1.2.2 | Webhook receiver | R4 |",
         "| WP-1.2.2 | Webhook receiver | R3 |")
    return pack


# ---------------------------------------------------------------- id allocation

@case("a requirement id with a dash is not an id", {"BAD_ID": 1})
def _(pack):
    edit(pack, "02-requirements.md", "| R4 | A partner receives", "| R-4 | A partner receives")
    return pack


@case("a zero-padded requirement id is not an id", {"BAD_ID": 1})
def _(pack):
    edit(pack, "02-requirements.md", "| R4 | A partner receives", "| R04 | A partner receives")
    return pack


@case("an assumption id with a dash is not an id", {"BAD_ID": 1})
def _(pack):
    edit(pack, "01-scope-statement.md", "| A2 | Partner volume stays", "| A-2 | Partner volume stays")
    return pack


@case("a row that carries content but no id is reported", {"BAD_ID": 1})
def _(pack):
    edit(pack, "01-scope-statement.md",
         "| A2 | Partner volume stays under 50 rps | caching layer becomes required scope | WP-1.1.1 |",
         "| A2 | Partner volume stays under 50 rps | caching layer becomes required scope | WP-1.1.1 |\n"
         "|  | Vendor sandbox is open in December | the integration waits a phase | WP-1.2.1 |")
    return pack


@case("a dash in the id cell is only 'none' when the rest of the row is empty",
      {"BAD_ID": 1})
def _(pack):
    edit(pack, "06-delegated-and-open.md",
         "| O1 | is the sandbox rate limit 10 or 50 rps? | Dana Reyes | 2026-12-01 | WP-1.2.1 throttle and retry policy |",
         "| O1 | is the sandbox rate limit 10 or 50 rps? | Dana Reyes | 2026-12-01 | WP-1.2.1 throttle and retry policy |\n"
         "| — | who signs off the receipt template? | Dana Reyes | 2026-12-01 | P2 |")
    return pack


@case("a delegated id filed in the open table is reported", {"BAD_ID": 1})
def _(pack):
    edit(pack, "06-delegated-and-open.md",
         "| O1 | is the sandbox rate limit 10 or 50 rps? | Dana Reyes | 2026-12-01 | WP-1.2.1 throttle and retry policy |",
         "| O1 | is the sandbox rate limit 10 or 50 rps? | Dana Reyes | 2026-12-01 | WP-1.2.1 throttle and retry policy |\n"
         "| D9 | who chooses the receipt template? | receiving product owner | P2 | none |")
    return pack


@case("a duplicate work package id is reported", {"DUPLICATE_ID": 1})
def _(pack):
    row = ("| WP-2.1.1 | Partner receipt notification | [ENABLER] for WP-1.2.2 | backend dev | "
           "WP-1.2.2 | P2 | one receipt email per successful charge | 04 §Screens | "
           "the verified receipt event, the partner id on the invoice | one receipt email per charge |")
    edit(pack, "05-phases-wbs.md", row, row + "\n" + row.replace("Partner receipt notification", "Partner receipt notification, again"))
    return pack


@case("a duplicate phase id is reported", {"DUPLICATE_ID": 1})
def _(pack):
    edit(pack, "05-phases-wbs.md",
         "| P2 | Receipts arrive automatically | a sandbox charge fires a verified webhook | WP-2.1.1 |",
         "| P2 | Receipts arrive automatically | a sandbox charge fires a verified webhook | WP-2.1.1 |\n"
         "| P2 | Receipts arrive, again | a charge fires | WP-2.1.1 |")
    return pack


@case("a duplicate assumption id is reported", {"DUPLICATE_ID": 1})
def _(pack):
    edit(pack, "01-scope-statement.md",
         "| A1 | Provider supports idempotent charge keys | retry logic needs a local dedupe table | WP-1.2.1 |",
         "| A1 | Provider supports idempotent charge keys | retry logic needs a local dedupe table | WP-1.2.1 |\n"
         "| A1 | Provider sandbox is open in December | the integration waits a phase | WP-1.2.1 |")
    return pack


@case("an id cited outside its registry is not a duplicate", {}, 0)
def _(pack):
    edit(pack, "04-design.md", "| page size | 100 default, 500 max | R1 |",
         "| page size | 100 default, 500 max | R1 |\n| cache ttl | 60 s | R20 |")
    return pack


# ---------------------------------------------------------------- work packages

@case("work package with no trace", {"ORPHAN_WP": 1})
def _(pack):
    edit(pack, "05-phases-wbs.md",
         "| WP-2.1.1 | Partner receipt notification | [ENABLER] for WP-1.2.2 |",
         "| WP-2.1.1 | Partner receipt notification | — |")
    return pack


@case("trace token that is not an R#", {"BAD_ID": 1})
def _(pack):
    edit(pack, "05-phases-wbs.md", "| WP-1.2.2 | Webhook receiver | R4 |",
         "| WP-1.2.2 | Webhook receiver | R4,WP-1.2.1 |")
    return pack


@case("dependency on an id that is not a WP-", {"BAD_ID": 1})
def _(pack):
    edit(pack, "05-phases-wbs.md", "| R1,R2,R5 | backend dev | WP-1.1.1 |",
         "| R1,R2,R5 | backend dev | step-one |")
    return pack


# ---------------------------------------------------------------- no estimates

@case("a dev-day figure in a work package is a finding", {"ESTIMATE_IN_PACK": 1})
def _(pack):
    edit(pack, "05-phases-wbs.md", "| sandbox timeout retried twice then queued |",
         "| sandbox timeout retried twice then queued, about 4 dev-days |")
    return pack


@case("a man-day figure in the scope statement is a finding", {"ESTIMATE_IN_PACK": 1})
def _(pack):
    edit(pack, "01-scope-statement.md",
         "| Multi-currency | Phase 3 commercial decision, not built now |",
         "| Multi-currency | Phase 3; roughly 10 man-days |")
    return pack


@case("a table with an effort column is a finding", {"ESTIMATE_IN_PACK": 1})
def _(pack):
    edit(pack, "05-phases-wbs.md", "## Sequence",
         "## Delivery notes\n\n| Phase | Work packages | Effort |\n|---|---|---|\n"
         "| P1 | 4 | medium |\n\n## Sequence")
    return pack


@case("a section promising an estimate is a finding", {"ESTIMATE_IN_PACK": 1})
def _(pack):
    edit(pack, "05-phases-wbs.md", "## Sequence",
         "## Estimate summary\n\nNone: the number is the receiver's.\n\n## Sequence")
    return pack


@case("dev-days in the index trace summary are a finding", {"ESTIMATE_IN_PACK": 1})
def _(pack):
    edit(pack, "00-index.md", "- Work packages: 4 · enablers: 1",
         "- Work packages: 4 · enablers: 1 · 12 dev-days")
    return pack


@check("the estimate finding puts sizing in later planning")
def _(tmp):
    pack = fresh(tmp)
    estimate_defect(pack)
    _code, out = run(pack)
    return (
        "sizing belongs to later planning" in out
        and "receiving " + "team" not in out
    ), out.strip()


@case("capacity in a limit is not an estimate", {}, 0)
def _(pack):
    edit(pack, "04-design.md", "| page size | 100 default, 500 max | R1 |",
         "| page size | 100 default, 500 max | R1 |\n| backfill volume | 2.1M rows | R21 |")
    return pack


@case("a duration in a technical limit is not an estimate", {}, 0)
def _(pack):
    edit(pack, "04-design.md", "| page size | 100 default, 500 max | R1 |",
         "| page size | 100 default, 500 max | R1 |\n| token validity | 24 hours | R1 |")
    return pack


@case("elapsed days in the problem statement are not an estimate", {}, 0)
def _(pack):
    edit(pack, "01-scope-statement.md",
         "so reconciliation takes three days and two emails per partner.",
         "so reconciliation takes three days, two emails per partner, and four staff.")
    return pack


@case("work package with an empty field", {"WP_MISSING_FIELD": 1})
def _(pack):
    edit(pack, "05-phases-wbs.md", "| R4 | backend dev | WP-1.2.1 |", "| R4 |  | WP-1.2.1 |")
    return pack


@case("a work package with an empty depends-on cell", {"WP_MISSING_FIELD": 1})
def _(pack):
    edit(pack, "05-phases-wbs.md", "| R1,R2,R5 | backend dev | WP-1.1.1 | P1 |",
         "| R1,R2,R5 | backend dev |  | P1 |")
    return pack


@case("two empty cells in one work package", {"WP_MISSING_FIELD": 2})
def _(pack):
    edit(pack, "05-phases-wbs.md",
         "| WP-2.1.1 | Partner receipt notification |", "| WP-2.1.1 |  |")
    edit(pack, "05-phases-wbs.md",
         "| P2 | one receipt email per successful charge |", "| P2 |  |")
    return pack


@case("phase cell that is not a P#", {"WP_NO_PHASE": 1, "PHASE_MEMBERSHIP": 1})
def _(pack):
    edit(pack, "05-phases-wbs.md", "| WP-1.2.1 | P1 |", "| WP-1.2.1 | Phase 1 |")
    return pack


@case("phase cell that names no phase row", {"WP_NO_PHASE": 1, "PHASE_MEMBERSHIP": 1})
def _(pack):
    edit(pack, "05-phases-wbs.md", "| WP-1.2.1 | P1 |", "| WP-1.2.1 | P9 |")
    return pack


@case("dependency cycle", {"PHASE_CYCLE": 1})
def _(pack):
    edit(pack, "05-phases-wbs.md", "| R1,R2,R20,R21,R22 | backend dev | — | P1 |",
         "| R1,R2,R20,R21,R22 | backend dev | WP-2.1.1 | P1 |")
    return pack


@case("self dependency", {"PHASE_CYCLE": 1})
def _(pack):
    edit(pack, "05-phases-wbs.md", "| R1,R2,R5 | backend dev | WP-1.1.1 |",
         "| R1,R2,R5 | backend dev | WP-1.1.2 |")
    return pack


@case("dependency on a missing package", {"WP_BAD_DEP": 1})
def _(pack):
    edit(pack, "05-phases-wbs.md",
         "| R4 | backend dev | WP-1.2.1 | P1 |",
         "| R4 | backend dev | WP-9.9.9 | P1 |")
    return pack


@case("trace range expands to every id it spans", {}, 0)
def _(pack):
    edit(pack, "05-phases-wbs.md", "| R1,R2,R20,R21,R22 |", "| R1-R4,R20-R22 |")
    return pack


@case("lowercase [enabler] with no target traces nothing and is not an orphan", {}, 0)
def _(pack):
    edit(pack, "05-phases-wbs.md",
         "| WP-2.1.1 | Partner receipt notification | [ENABLER] for WP-1.2.2 |",
         "| WP-2.1.1 | Partner receipt notification | [enabler] |")
    return pack


# ---------------------------------------------------------------- phases

@case("phase without exit criteria", {"PHASE_NO_EXIT": 1})
def _(pack):
    edit(pack, "05-phases-wbs.md", "| a sandbox charge fires a verified webhook |", "|  |")
    return pack


@case("phase whose exit criteria is TBD is flagged twice",
      {"PHASE_NO_EXIT": 1, "TBD_WITHOUT_OPEN": 1})
def _(pack):
    edit(pack, "05-phases-wbs.md", "| a sandbox charge fires a verified webhook |", "| TBD |")
    return pack


# ---------------------------------------------------------------- scope, architecture, placeholders

@case("empty out of scope", {"EMPTY_OUT_OF_SCOPE": 1})
def _(pack):
    text = (pack / "01-scope-statement.md").read_text(encoding="utf-8")
    head, _, _ = text.partition("## Out of scope")
    rest = text[len(head):].split("## Deferred", 1)[1]
    (pack / "01-scope-statement.md").write_text(
        head + "\n## Out of scope\n\n## Deferred" + rest, encoding="utf-8")
    return pack


@case("out of scope section absent entirely", {"EMPTY_OUT_OF_SCOPE": 1})
def _(pack):
    path = pack / "01-scope-statement.md"
    text = path.read_text(encoding="utf-8")
    start = text.index("## Out of scope")
    end = text.index("## Deferred")
    path.write_text(text[:start] + text[end:], encoding="utf-8")
    return pack


@case("a scope statement with no current-state baseline", {"BASELINE_MISSING": 1})
def _(pack):
    path = pack / "01-scope-statement.md"
    text = path.read_text(encoding="utf-8")
    path.write_text(text[:text.index("## Current state")] + text[text.index("## In scope"):],
                    encoding="utf-8")
    return pack


@case("an architecture with no known-limitations list", {"LIMITATION_MISSING": 1})
def _(pack):
    path = pack / "03-architecture.md"
    text = path.read_text(encoding="utf-8")
    path.write_text(text[:text.index("## Known limitations")] + text[text.index("## Delegated"):],
                    encoding="utf-8")
    return pack


@case("an external dependency with no owner", {"DEP_MISSING_FIELD": 1})
def _(pack):
    edit(pack, "06-delegated-and-open.md",
         "| Acme Pay sandbox account and key | access | Sam Okafor | P1 |",
         "| Acme Pay sandbox account and key | access |  | P1 |")
    return pack


@case("an external dependency that names no phase", {"DEP_MISSING_FIELD": 1})
def _(pack):
    edit(pack, "06-delegated-and-open.md",
         "| Twelve months of archived invoices for the backfill rehearsal | data | Sam Okafor | P1 |",
         "| Twelve months of archived invoices for the backfill rehearsal | data | Sam Okafor |  |")
    return pack


@case("a work package that consumes nothing but says so", {}, 0)
def _(pack):
    edit(pack, "05-phases-wbs.md",
         "| the billing store rows as they are | the line-item read endpoint and its cursor format |",
         "| — | the line-item read endpoint and its cursor format |")
    return pack


@case("pinned decision without a source", {"PIN_NO_SOURCE": 1})
def _(pack):
    edit(pack, "03-architecture.md", "| Cursor pagination, not offset | R1 |",
         "| Cursor pagination, not offset |  |")
    return pack


@case("pinned decisions table without a Source column", {"PIN_NO_SOURCE": 1})
def _(pack):
    edit(pack, "03-architecture.md", "| Decision | Source |", "| Decision | Basis |")
    return pack


@case("placeholder with no open question", {"TBD_WITHOUT_OPEN": 1})
def _(pack):
    edit(pack, "04-design.md", "## Screens", "## Screens\n\nTBD by the implementer.")
    return pack


@case("TODO is a placeholder too", {"TBD_WITHOUT_OPEN": 1})
def _(pack):
    edit(pack, "04-design.md", "[N/A - no UI surface]", "TODO: decide the screens")
    return pack


@case("a placeholder that cites an O# is allowed", {}, 0)
def _(pack):
    edit(pack, "04-design.md", "[N/A - no UI surface]", "TBD until O1 is answered")
    return pack


# ---------------------------------------------------------------- design-list ids

@case("a state row with no ST id", {"BAD_ID": 1})
def _(pack):
    edit(pack, "04-design.md", "| ST1 | issued |", "| issued |")
    return pack


@case("a duplicated ST id", {"DUPLICATE_ID": 1})
def _(pack):
    edit(pack, "04-design.md",
         "| ST2 | received | provider webhook verified | none | internal |",
         "| ST2 | received | provider webhook verified | none | internal |\n"
         "| ST1 | issued twice | never | none | internal |")
    return pack


@case("a states row keyed like a requirement", {"BAD_ID": 1})
def _(pack):
    edit(pack, "04-design.md", "| ST2 | received |", "| R1 | received |")
    return pack


@case("a screens table with no SC id column", {"BAD_ID": 2})
def _(pack):
    edit(pack, "04-design.md", "[N/A - no UI surface]",
         "| Screen | Purpose |\n|---|---|\n| Invoice list | find and open an invoice |\n"
         "| Receipt page | show the charge result |")
    return pack


@case("a flow heading with no F# id", {"BAD_ID": 1})
def _(pack):
    edit(pack, "04-design.md", "### F1 - list line items", "### list line items")
    edit(pack, "00-index.md", "Its spec is 04 §F1 and 03 §External contracts.",
         "Its spec is 03 §External contracts.")
    return pack


@case("a flow heading keyed like a state", {"BAD_ID": 1})
def _(pack):
    edit(pack, "04-design.md", "### F1 - list line items", "### ST1 - list line items")
    edit(pack, "00-index.md", "Its spec is 04 §F1 and 03 §External contracts.",
         "Its spec is 03 §External contracts.")
    return pack


@case("a duplicated flow id", {"DUPLICATE_ID": 1})
def _(pack):
    edit(pack, "04-design.md", "## States",
         "### F1 - a second flow\n\nsingle step, stated.\n\n## States")
    return pack


@case("an edge-case bullet with no E# id", {"BAD_ID": 1})
def _(pack):
    edit(pack, "04-design.md", "- **E1 — Duplicate submit.**", "- **Duplicate submit.**")
    return pack


@case("a duplicated edge-case id", {"DUPLICATE_ID": 1})
def _(pack):
    edit(pack, "04-design.md", "- **E2 — Zero line items.**",
         "- **E2 — Zero line items.**\n- **E1 — A second zero case.** nothing to show")
    return pack


@case("a work package tracing a flow that exists", {}, 0)
def _(pack):
    edit(pack, "05-phases-wbs.md", "| R1,R2,R20,R21,R22 |", "| R1,R2,R20,R21,R22,F1 |")
    return pack


@case("a work package tracing a flow that does not exist", {"DANGLING_REF": 1})
def _(pack):
    edit(pack, "05-phases-wbs.md", "| R1,R2,R20,R21,R22 |", "| R1,R2,R20,R21,R22,F9 |")
    return pack


@case("an index citing a flow that does not exist", {"INDEX_DANGLING": 1})
def _(pack):
    edit(pack, "00-index.md", "04 §F1", "04 §F9")
    return pack


@check("a flow renumbered across sealed versions is caught",
       asserts={"ID_DROPPED": 1})
def _(tmp):
    def mutate(pack):
        edit(pack, "04-design.md", "### F1 - list line items", "### F2 - list line items")
        edit(pack, "00-index.md", "04 §F1", "04 §F2")

    pack = two_versions(tmp, mutate)
    code, out = run(pack)
    ok = code == 1 and counts(out) == Counter({"ID_DROPPED": 1})
    return ok, f"exit={code}\n{out.strip()}"


@check("a tombstoned flow keeps its id resolving", asserts={})
def _(tmp):
    def mutate(pack):
        edit(pack, "04-design.md", "### F1 - list line items",
             "### F1 - list line items\n\n[removed — folded into F2, which carries the read path]")

    pack = two_versions(tmp, mutate)
    code, out = run(pack)
    return code == 0, f"exit={code}\n{out.strip()}"


# ---------------------------------------------------------------- diagram and index shape

def drop_block(pack, name, marker):
    """Remove the fenced block whose opening fence contains `marker`."""
    path = pack / name
    text = path.read_text(encoding="utf-8")
    start = text.index(marker)
    end = text.index("```", start + 3) + 3
    path.write_text(text[:start] + text[end:].lstrip("\n"), encoding="utf-8")
    return pack


@case("an index with no decisions table", {"NO_DECISIONS": 1})
def _(pack):
    edit(pack, "00-index.md", "## Decisions", "## Notes")
    return pack


@case("the index points at a decision that does not exist", {"INDEX_DANGLING": 1})
def _(pack):
    edit(pack, "00-index.md", "(`D1`)", "(`D9`)")
    return pack


@case("the index points at an assumption that does not exist", {"INDEX_DANGLING": 1})
def _(pack):
    edit(pack, "00-index.md", "| A1 |", "| A7 |")
    return pack


@case("wbs dictionary without a spec column", {"WP_NO_SPEC": 1})
def _(pack):
    edit(pack, "05-phases-wbs.md", "| Acceptance | Spec |", "| Acceptance | Ref |")
    return pack


@case("work package with no spec link", {"WP_NO_SPEC": 1})
def _(pack):
    edit(pack, "05-phases-wbs.md", "| 04 §F1, 03 §Auth |", "|  |")
    return pack


@case("architecture with components but no picture", {"DIAGRAM_MISSING": 1})
def _(pack):
    return drop_block(pack, "03-architecture.md", "```mermaid")


@case("an architecture picture that omits a component", {"DIAGRAM_DRIFT": 2})
def _(pack):
    # Both directions fire: the component the block lost, and the label the block invented.
    edit(pack, "03-architecture.md", "store[(billing store)]", "store[(ledger)]")
    return pack


@case("a sequence section with no picture", {"DIAGRAM_MISSING": 1})
def _(pack):
    return drop_block(pack, "05-phases-wbs.md", "```mermaid")


@case("a dependency picture that omits a work package", {"DIAGRAM_DRIFT": 1})
def _(pack):
    edit(pack, "05-phases-wbs.md", '  C --> D["WP-1.2.2"]\n', "")
    return pack


@case("a runtime picture the prose never mentions", {"DIAGRAM_DRIFT": 1})
def _(pack):
    edit(pack, "03-architecture.md", "  participant Q as queue",
         "  participant Q as queue\n  participant L as ledger")
    return pack


@case("a runtime section naming three components with no picture", {"DIAGRAM_MISSING": 1})
def _(pack):
    # The prose names all three components; the block under Runtime loses its fence.
    edit(pack, "03-architecture.md",
         "The partner posts a charge to the invoices api, which writes the charge row and enqueues the job, answering 202.",
         "The partner posts a charge to the invoices api, which writes the charge row to the billing store and hands the job to the payment client, answering 202.")
    edit(pack, "03-architecture.md", "```mermaid\nsequenceDiagram\n  participant P as",
         "```text\nsequenceDiagram\n  participant P as")
    return pack


@case("an auth lane the prose never mentions", {"DIAGRAM_DRIFT": 1})
def _(pack):
    edit(pack, "03-architecture.md", "  participant A as invoices-api",
         "  participant A as invoices-api\n  participant L as ledger proxy")
    return pack


@case("a deployment with two environments and no topology", {"DIAGRAM_MISSING": 1})
def _(pack):
    edit(pack, "03-architecture.md", "```mermaid\nflowchart LR\n  gateway",
         "```text\nflowchart LR\n  gateway")
    return pack


@case("a context with two components and no picture", {"DIAGRAM_MISSING": 1})
def _(pack):
    # Two components already have an arrow between them, so the lowered bar fires.
    edit(pack, "03-architecture.md",
         "| billing store | invoice and line-item rows | Invoice, LineItem | existing |\n", "")
    return drop_block(pack, "03-architecture.md", "```mermaid")


@case("an auth section naming two parties with no picture", {"DIAGRAM_MISSING": 1})
def _(pack):
    edit(pack, "03-architecture.md", "```mermaid\nsequenceDiagram\n  participant C as partner client",
         "```text\nsequenceDiagram\n  participant C as partner client")
    return pack


@case("a flow with two steps and no picture", {"DIAGRAM_MISSING": 1})
def _(pack):
    edit(pack, "04-design.md", "```mermaid\nflowchart LR\n  partner[partner]",
         "```text\nflowchart LR\n  partner[partner]")
    return pack


@case("a state set with two states and no picture", {"DIAGRAM_MISSING": 1})
def _(pack):
    edit(pack, "04-design.md", "```mermaid\nstateDiagram-v2",
         "```text\nstateDiagram-v2")
    return pack


@case("an entity marked new with no shapes section", {"SHAPE_MISSING": 1})
def _(pack):
    edit(pack, "03-architecture.md",
         "| LineItem | billing store | id, invoice_id, amount, tax, description | 7 years | no | existing |",
         "| LineItem | billing store | id, invoice_id, amount, tax, description | 7 years | no | new |")
    path = pack / "04-design.md"
    text = path.read_text(encoding="utf-8")
    start = text.index("## Data shapes")
    end = text.index("## Failure and empty states")
    path.write_text(text[:start] + text[end:], encoding="utf-8")
    return pack


@case("an entity marked new that the shapes section never names", {"SHAPE_MISSING": 1})
def _(pack):
    edit(pack, "03-architecture.md",
         "| LineItem | billing store | id, invoice_id, amount, tax, description | 7 years | no | existing |",
         "| LineItem | billing store | id, invoice_id, amount, tax, description | 7 years | no | new |")
    path = pack / "04-design.md"
    text = path.read_text(encoding="utf-8")
    text = text.replace(
        "LineItem is the entity the read path implements against, and the three columns the backfill\n"
        "copies into it are what the shape settles.\n\n"
        "| Entity | Field | Type | Null | Unique / index | Notes |\n"
        "|---|---|---|---|---|---|\n"
        "| LineItem | amount | decimal(12,2) | no | index on (invoice_id) | reconciles to the cent with the archive row |\n"
        "| LineItem | tax | decimal(12,2) | no | — | carried from the archive row |\n"
        "| LineItem | description | varchar(500) | no | — | truncated, never wrapped |",
        "The shapes this delivery settles.\n\n"
        "| Entity | Field | Type | Null | Unique / index | Notes |\n"
        "|---|---|---|---|---|---|")
    path.write_text(text, encoding="utf-8")
    return pack


@case("a migration with no cutover", {"MIGRATION_NO_CUTOVER": 1})
def _(pack):
    edit(pack, "04-design.md",
         "- **Cutover.** The read path switches to LineItem only when the counts and the sample both pass. "
         "Sam Okafor calls go. The api switches first, then the queue worker. The archive table stops "
         "taking writes at the switch.\n", "")
    edit(pack, "04-design.md", "until cutover.", "until the switch.")
    return pack


@case("a release with no rollback trigger", {"RELEASE_NO_TRIGGER": 1})
def _(pack):
    edit(pack, "04-design.md",
         "- **Rollback trigger.** A partner-facing p95 above 800 ms for ten minutes, or a failed smoke "
         "check on the read endpoint, reverses the release; the on-call engineer calls it.\n", "")
    return pack


@case("a consume that nothing supplies", {"DANGLING_ARTIFACT": 1})
def _(pack):
    edit(pack, "05-phases-wbs.md", "| the line-item endpoint |",
         "| a grapefruit calendar |")
    return pack


@case("cross-cutting concepts with no metrics bullet", {"NO_METRICS": 1})
def _(pack):
    edit(pack, "03-architecture.md",
         "- **Metrics and alerts.** Charge latency and queue depth on the partner dashboard, an alert "
         "when the dead-letter queue holds a job for more than an hour, and a page when p95 passes "
         "800 ms. A delivery nobody measures fails in a caller's log.\n", "")
    return pack


@case("a pinned decision with no alternative recorded", {"ALT_MISSING": 1})
def _(pack):
    path = pack / "03-architecture.md"
    text = path.read_text(encoding="utf-8")
    start = text.index("## Alternatives considered")
    end = text.index("## Pinned decisions")
    path.write_text(text[:start] + "## Alternatives considered\n\n" + text[end:],
                    encoding="utf-8")
    return pack


@case("a pack with one pinned decision needs no alternatives section", {}, 0)
def _(pack):
    path = pack / "03-architecture.md"
    text = path.read_text(encoding="utf-8")
    start = text.index("## Alternatives considered")
    end = text.index("## Pinned decisions")
    text = text[:start] + text[end:]
    for row in ("| Hosted fields, no card data stored | PRD 5.1 |",
                "| Provider is Acme Pay | contract signed 2026-10-14 |"):
        text = text.replace(row + "\n", "")
    path.write_text(text, encoding="utf-8")
    return pack


@case("existing entities with no migration section", {"MIGRATION_UNDECLARED": 1})
def _(pack):
    path = pack / "04-design.md"
    text = path.read_text(encoding="utf-8")
    start = text.index("## Migration")
    end = text.index("## Release and rollback")
    path.write_text(text[:start] + text[end:], encoding="utf-8")
    return pack


@case("a data table with no state column", {"DATA_STATE_MISSING": 1})
def _(pack):
    path = pack / "03-architecture.md"
    text = path.read_text(encoding="utf-8")
    text = text.replace(" | New or existing |", " |").replace(" | existing |\n", " |\n")
    path.write_text(text, encoding="utf-8")
    return pack


@case("a release section that never says how the change comes back out",
      {"ROLLBACK_UNDECLARED": 1})
def _(pack):
    edit(pack, "04-design.md",
         "Release path: one cutover per service, api first, then the queue worker. Reversed by redeploying the previous release. No step in this delivery is irreversible, because the archive table is never dropped.",
         "Release path: the new read path ships with the api, api first, then the queue worker.")
    return pack


# ---------------------------------------------------------------- delegated and open

@case("a risk with no mitigation", {"RISK_MISSING_FIELD": 1})
def _(pack):
    edit(pack, "06-delegated-and-open.md",
         "| measure once against the sandbox, then set the retry budget from the measurement |",
         "|  |")
    return pack


@case("a risk whose mitigation lands in a phase that does not exist", {"RISK_NO_PHASE": 1})
def _(pack):
    edit(pack, "06-delegated-and-open.md",
         "| Dana Reyes | P1 |", "| Dana Reyes | P9 |")
    return pack


@case("a ready pack with no proof of handoff exercises", {"NO_PROOF": 1})
def _(pack):
    path = pack / "06-delegated-and-open.md"
    text = path.read_text(encoding="utf-8")
    path.write_text(text[:text.index("## Proof of handoff")] + "## Proof of handoff\n",
                    encoding="utf-8")
    return pack


@case("a draft pack needs no proof of handoff", {}, 0)
def _(pack):
    path = pack / "06-delegated-and-open.md"
    text = path.read_text(encoding="utf-8")
    path.write_text(text[:text.index("## Proof of handoff")] + "## Proof of handoff\n",
                    encoding="utf-8")
    edit(pack, "00-index.md", "status: ready", "status: draft")
    return pack


@case("a proof row with no pass condition", {"PROOF_NO_EVIDENCE": 1})
def _(pack):
    edit(pack, "06-delegated-and-open.md",
         "| the documented command produces the staging image with no uncommitted file |",
         "|  |")
    return pack


@case("open question without an owner", {"OPEN_NO_OWNER": 1})
def _(pack):
    edit(pack, "06-delegated-and-open.md", "| Dana Reyes | 2026-12-01 |", "|  | 2026-12-01 |")
    return pack


@case("open question without a needed-by date",
      {"OPEN_NO_OWNER": 1})
def _(pack):
    edit(pack, "06-delegated-and-open.md", "| Dana Reyes | 2026-12-01 |", "| Dana Reyes |  |")
    return pack


@case("ready pack that delegates nothing", {"NO_DELEGATED": 1})
def _(pack):
    edit(pack, "06-delegated-and-open.md",
         "| D1 | module and file layout | builder architect | internal, cheap to change | P1 | contained in one phase | active | - | - |\n"
         "| D2 | test strategy, fixtures, and coverage floor | builder QA lead | their quality bar and their CI | P1 | contained in one phase | active | - | - |",
         "| — | — | — | — | — | — | — | — | — |")
    unattach(pack, "D1")
    return pack


@case("handed-off pack that delegates nothing", {"NO_DELEGATED": 1})
def _(pack):
    edit(pack, "00-index.md", "status: ready", "status: handed-off")
    edit(pack, "06-delegated-and-open.md",
         "| D1 | module and file layout | builder architect | internal, cheap to change | P1 | contained in one phase | active | - | - |\n"
         "| D2 | test strategy, fixtures, and coverage floor | builder QA lead | their quality bar and their CI | P1 | contained in one phase | active | - | - |",
         "| — | — | — | — | — | — | — | — | — |")
    unattach(pack, "D1")
    return pack


@case("draft pack that delegates nothing is not flagged", {}, 0)
def _(pack):
    edit(pack, "00-index.md", "status: ready", "status: draft")
    edit(pack, "06-delegated-and-open.md",
         "| D1 | module and file layout | builder architect | internal, cheap to change | P1 | contained in one phase | active | - | - |\n"
         "| D2 | test strategy, fixtures, and coverage floor | builder QA lead | their quality bar and their CI | P1 | contained in one phase | active | - | - |",
         "| — | — | — | — | — | — | — | — | — |")
    unattach(pack, "D1")
    return pack


# ---------------------------------------------------------------- documents and header contract

@case("missing document", {"MISSING_DOC": 1})
def _(pack):
    edit(pack, "00-index.md", "Its spec is 04 §F1 and 03 §External contracts.",
         "Its spec is 03 §External contracts.")
    (pack / "04-design.md").unlink()
    return pack


@case("renaming a contract column fails the gate",
      {"UNCOVERED_REQ": 8, "INDEX_DANGLING": 4}, 1)
def _(pack):
    edit(pack, "05-phases-wbs.md", "| Traces |", "| Covers |")
    return pack


@case("adding a column that is not a sizing column does not fail the gate", {}, 0)
def _(pack):
    edit(pack, "05-phases-wbs.md",
         "| WP | Title | Traces | Owner | Depends on | Phase | Acceptance | Spec | Consumes | Produces |",
         "| WP | Title | Traces | Owner | Depends on | Phase | Acceptance | Spec | Consumes | Produces | Risk |")
    return pack


@check("a finding names the document that holds the defect")
def _(tmp):
    pack = fresh(tmp)
    estimate_defect(pack)
    code, out = run(pack)
    got = {p for p, _l, _c in findings(out)}
    return got == {"05-phases-wbs.md"}, f"paths={got or '{}'} exit={code}"


@check("findings point at the offending line, not the table header or line 0")
def _(tmp):
    pack = fresh(tmp)
    estimate_defect(pack)
    edit(pack, "02-requirements.md",
         "| R2 | A line item shows amount, tax, and description | M |",
         "| R2 | A line item shows amount, tax, and description | H |")
    want = {
        ("05-phases-wbs.md", "ESTIMATE_IN_PACK"): line_of(pack / "05-phases-wbs.md", "| WP-1.2.1 |"),
        ("02-requirements.md", "REQ_MISSING_FIELD"): line_of(pack / "02-requirements.md", "| R2 |"),
    }
    _code, out = run(pack)
    got = {(path, code): line for path, line, code in findings(out)}
    bad = [f"{path} {code}: wanted line {line}, got {got.get((path, code))}"
           for (path, code), line in want.items() if got.get((path, code)) != line]
    return not bad, "\n".join(bad) + "\n" + out.strip()


@check("two runs on the same pack print the same findings")
def _(tmp):
    pack = fresh(tmp)
    estimate_defect(pack)
    edit(pack, "05-phases-wbs.md", "| Traces |", "| Covers |")
    first, second = run(pack)[1], run(pack)[1]
    return first == second, f"run 1:\n{first}\nrun 2:\n{second}"


@check("usage without a path exits 2")
def _(tmp):
    proc = subprocess.run([sys.executable, str(VALIDATOR)],
                          capture_output=True, text=True)
    return proc.returncode == 2, f"exit={proc.returncode}\n{proc.stdout}{proc.stderr}"


@check("a path that is not a directory exits 2")
def _(tmp):
    code, out = run(Path(tmp) / "absent")
    return code == 2, f"exit={code}\n{out}"


@check("--quiet drops the summary line")
def _(tmp):
    pack = fresh(tmp)
    estimate_defect(pack)
    loud = run(pack)[1]
    quiet = run(pack, "--quiet")[1]
    return ("finding(s)" in loud and "finding(s)" not in quiet
            and "ESTIMATE_IN_PACK" in quiet), f"loud={loud!r}\nquiet={quiet!r}"


@check("a document that is not utf-8 is reported, not crashed on",
       asserts={"UNREADABLE_DOC": 1})
def _(tmp):
    pack = fresh(tmp)
    (pack / "04-design.md").write_bytes(b"# Design\n\ncaf\xe9\n")
    code, out = run(pack)
    ok = ("Traceback" not in out and code == 1
          and counts(out) == Counter({"UNREADABLE_DOC": 1}))
    return ok, f"exit={code}\n{out.strip()}"


@check("a duplicate requirement id is reported", asserts={"DUPLICATE_ID": 1})
def _(tmp):
    pack = fresh(tmp)
    path = pack / "02-requirements.md"
    path.write_text(path.read_text(encoding="utf-8").replace(
        "| R4 | A partner receives a webhook on successful charge |",
        "| R4 | A second, different requirement | M | x | y | test |\n"
        "| R4 | A partner receives a webhook on successful charge |"), encoding="utf-8")
    code, out = run(pack)
    ok = code == 1 and counts(out) == Counter({"DUPLICATE_ID": 1})
    return ok, f"exit={code} findings={dict(counts(out))}\n{out.strip()}"


# ---------------------------------------------------------------- seal and freeze

@case("--seal refuses while findings stand", {"ESTIMATE_IN_PACK": 1}, 1)
def _(pack):
    estimate_defect(pack)
    _code, out = run(pack, "--seal", "--seal-root", str(pack.parent))
    assert "refusing to seal" in out, out
    assert not (pack.parent / "pack.sha256").exists(), "seal written despite findings"
    assert not pack.joinpath("SEAL.sha256").exists(), "inside seal written"
    return pack


@check("sealing with findings adds SEALED_WITH_FINDINGS and writes nothing",
       asserts={"SEALED_WITH_FINDINGS": 1})
def _(tmp):
    root, pack = sealed_pack(tmp)
    estimate_defect(pack)
    code, out = run(pack, "--seal", "--seal-root", str(root))
    ok = (code == 1 and counts(out) == Counter({"ESTIMATE_IN_PACK": 1, "SEALED_WITH_FINDINGS": 1})
          and not (root / "v1.0.sha256").exists() and not (root / "CURRENT").exists())
    return ok, f"exit={code}\n{out.strip()}"


@check("--force is rejected and writes nothing", asserts={"FORCE_REJECTED": 1})
def _(tmp):
    root, pack = sealed_pack(tmp)
    code, out = run(pack, "--seal", "--seal-root", str(root), "--force")
    ok = (code == 1 and counts(out) == Counter({"FORCE_REJECTED": 1})
          and not (root / "v1.0.sha256").exists() and not (root / "CURRENT").exists())
    return ok, f"exit={code}\n{out.strip()}"


@check("--seal without --seal-root is rejected", asserts={"SEAL_ROOT_REQUIRED": 1})
def _(tmp):
    root, pack = sealed_pack(tmp)
    code, out = run(pack, "--seal")
    ok = (code == 1 and counts(out) == Counter({"SEAL_ROOT_REQUIRED": 1})
          and not (root / "v1.0.sha256").exists())
    return ok, f"exit={code}\n{out.strip()}"


@check("--seal-root away from the initiative root is a mismatch",
       asserts={"SEAL_MISMATCH": 1})
def _(tmp):
    root, pack = sealed_pack(tmp)
    other = Path(tmp) / "other"
    code, out = run(pack, "--seal", "--seal-root", str(other))
    ok = (code == 1 and counts(out) == Counter({"SEAL_MISMATCH": 1})
          and not (other / "v1.0.sha256").exists())
    return ok, f"exit={code}\n{out.strip()}"


@check("--seal writes a root seal and CURRENT that sha256sum verifies")
def _(tmp):
    root, pack = sealed_pack(tmp)
    code, out = run(pack, "--seal", "--seal-root", str(root))
    seal = root / "v1.0.sha256"
    verify = subprocess.run(["sha256sum", "-c", seal.name, "--quiet"],
                            cwd=root, capture_output=True, text=True)
    names = [l.split("  ", 1)[1] for l in seal.read_text().splitlines()]
    current = (root / "CURRENT").read_text(encoding="utf-8").splitlines() if (root / "CURRENT").exists() else []
    digest = hashlib.sha256(seal.read_bytes()).hexdigest() if seal.exists() else ""
    inside = [p.name for p in pack.glob("*.sha256")]
    ok = (code == 0 and verify.returncode == 0 and seal.exists()
          and all(n.startswith("v1.0/") for n in names)
          and "pack.json" not in names
          and current[:2] == ["current: v1.0", f"seal: {digest}"]
          and not inside)
    return ok, f"exit={code} entries={names} current={current}\n{out}{verify.stderr}"


@check("an edit to a sealed pack is stale, not a usage error",
       asserts={"SEAL_STALE": 1})
def _(tmp):
    root, pack = sealed_pack(tmp)
    seal_pack(root, pack)
    (pack / "04-design.md").write_text(
        (pack / "04-design.md").read_text(encoding="utf-8") + "\nEdited after seal.\n",
        encoding="utf-8")
    code, out = run(pack)
    return (code == 1 and counts(out) == Counter({"SEAL_STALE": 1})), \
        f"exit={code}\n{out.strip()}"


@check("sealed pack refuses a re-seal")
def _(tmp):
    root, pack = sealed_pack(tmp)
    seal_pack(root, pack)
    (pack / "05-phases-wbs.md").write_text(
        (pack / "05-phases-wbs.md").read_text(encoding="utf-8") + "\nEdited after seal.\n",
        encoding="utf-8")
    code, out = run(pack, "--seal", "--seal-root", str(root))
    ok = code == 3 and "SEAL_STALE" in out and "FROZEN" in out
    if ok:
        FREE_TEXT_ASSERTED.add("FROZEN")
    return ok, f"exit={code}\n{out.strip()}"


@check("a root seal with bare names is a mismatch",
       asserts={"SEAL_MISMATCH": len(DOCS)})
def _(tmp):
    root, pack = sealed_pack(tmp)
    seal_pack(root, pack)
    seal = root / "v1.0.sha256"
    seal.write_text("".join(f"{d}  {n[len('v1.0/'):]}\n" for d, n in
                            (l.split("  ", 1) for l in seal.read_text().splitlines())),
                    encoding="utf-8")
    digest = hashlib.sha256(seal.read_bytes()).hexdigest()
    (root / "CURRENT").write_text(f"current: v1.0\nseal: {digest}\n", encoding="utf-8")
    code, out = run(pack)
    return (code == 1 and counts(out) == Counter({"SEAL_MISMATCH": len(DOCS)})), \
        f"exit={code}\n{out.strip()}"


@check("a file added to a sealed pack is a seal mismatch",
       asserts={"SEAL_MISMATCH": 1})
def _(tmp):
    root, pack = sealed_pack(tmp)
    seal_pack(root, pack)
    (pack / "07-extra.md").write_text("# Extra\n", encoding="utf-8")
    code, out = run(pack)
    return (code == 1 and counts(out) == Counter({"SEAL_MISMATCH": 1})), \
        f"exit={code}\n{out.strip()}"


@check("a seal inside the version folder is rejected",
       asserts={"SEAL_INSIDE_FOLDER": 1})
def _(tmp):
    root, pack = sealed_pack(tmp)
    (pack / "SEAL.sha256").write_text("0" * 64 + "  00-index.md\n", encoding="utf-8")
    code, out = run(pack)
    return (code == 1 and counts(out) == Counter({"SEAL_INSIDE_FOLDER": 1})), \
        f"exit={code}\n{out.strip()}"


@check("--emit writes pack.json and nothing else")
def _(tmp):
    pack = fresh(tmp)
    (pack / "pack.json").unlink(missing_ok=True)
    before = set(p.name for p in pack.iterdir())
    code, out = run(pack, "--emit")
    after = set(p.name for p in pack.iterdir())
    return (code == 0 and after - before == {"pack.json"}), \
        f"exit={code} added={sorted(after - before)}\n{out.strip()}"


@check("--emit writes a complete pack.json")
def _(tmp):
    pack = fresh(tmp)
    code, out = run(pack, "--emit")
    if code != 0:
        return False, f"exit={code}\n{out}"
    data = json.loads((pack / "pack.json").read_text(encoding="utf-8"))

    def bad(label, got, want):
        return None if got == want else f"{label}: got {got!r}, wanted {want!r}"

    by_id = {w["id"]: w for w in data["work_packages"]}
    reqs = {r["id"]: r for r in data["requirements"]}
    problems = [
        bad("requirements", len(data["requirements"]), 5),
        bad("non_functional", len(data["non_functional"]), 3),
        bad("work_packages", len(data["work_packages"]), 5),
        bad("phases", [p["id"] for p in data["phases"]], ["P1", "P2"]),
        bad("WP-1.1.2 depends_on", by_id["WP-1.1.2"]["depends_on"], ["WP-1.1.1"]),
        bad("enabler traces", by_id["WP-2.1.1"]["traces"], []),
        bad("R1 work_packages", sorted(reqs.get("R1", {}).get("work_packages", [])),
            ["WP-1.1.1", "WP-1.1.2"]),
        bad("R4 work_packages", reqs.get("R4", {}).get("work_packages"),
            ["WP-1.2.2"]),
        bad("R20 in non_functional", sorted(r["id"] for r in data["non_functional"]),
            ["R20", "R21", "R22"]),
        bad("docs", sorted(d["file"] for d in data["docs"]), sorted(DOCS)),
        bad("index version", data["version"], "1.0"),
        bad("work packages carry no estimate", [w for w in data["work_packages"] if "estimate" in w], []),
        bad("provenance roadmap", data.get("provenance", {}).get("roadmap"), "payload"),
        bad("provenance release", data.get("provenance", {}).get("release"), "REL-1"),
        bad("provenance revision", data.get("provenance", {}).get("roadmap_revision"), "1"),
        bad("provenance rules", data.get("provenance", {}).get("rules_version"), "1"),
        bad("provenance sources", [s.get("path") for s in data.get("provenance", {}).get("source_artifacts", [])],
            ["source-prd.md"]),
        bad("provenance id_map targets", [e.get("target") for e in data.get("provenance", {}).get("id_map", [])],
            ["R1", "R2", "R3", "R4", "R5", "R20", "R21", "R22"]),
        bad("delegated register", [(d["id"], d.get("status")) for d in data.get("delegated", [])],
            [("D1", "active"), ("D2", "active")]),
        bad("open register", [(o["id"], o.get("status")) for o in data.get("open", [])],
            [("O1", "active")]),
        bad("assumptions register", [(a["id"], a.get("status")) for a in data.get("assumptions", [])],
            [("A1", "active"), ("A2", "active")]),
    ]
    for doc in data["docs"]:
        digest = hashlib.sha256((pack / doc["file"]).read_bytes()).hexdigest()
        if doc["sha256"] != digest:
            problems.append(f"{doc['file']}: pack.json hash does not match the file")
    problems = [p for p in problems if p]
    return not problems, "\n".join(problems) + "\n" + out.strip()


@check("--emit on a failing pack still writes pack.json and exits 1")
def _(tmp):
    pack = fresh(tmp)
    estimate_defect(pack)
    code, out = run(pack, "--emit")
    ok = code == 1 and (pack / "pack.json").exists() and "ESTIMATE_IN_PACK" in out
    return ok, f"exit={code}\n{out.strip()}"


# ---------------------------------------------------------------- ids across versions

def two_versions(tmp, mutate=None):
    """Sealed v1.0 at <tmp>/ini, plus an unsealed v1.1 that `mutate` edits."""
    root = Path(tmp) / "ini"
    root.mkdir()
    v10 = root / "v1.0"
    shutil.copytree(FIXTURE, v10)
    code, out = run(v10, "--seal", "--seal-root", str(root))
    assert code == 0, out
    v11 = root / "v1.1"
    shutil.copytree(v10, v11)
    edit(v11, "00-index.md", "version: 1.0", "version: 1.1")
    if mutate:
        mutate(v11)
    return v11


def drop_requirement(pack, rid):
    """Delete an R# row and retrace its work package so only the id rule can object."""
    path = pack / "02-requirements.md"
    rows = path.read_text(encoding="utf-8").splitlines()
    path.write_text("\n".join(r for r in rows if not r.startswith(f"| {rid} |")) + "\n",
                    encoding="utf-8")


@check("a requirement deleted in the next version is caught",
       asserts={"REQ_DROPPED": 1})
def _(tmp):
    def mutate(pack):
        drop_requirement(pack, "R3")
        edit(pack, "05-phases-wbs.md", "| WP-1.2.1 | Payment provider client | R3 |",
             "| WP-1.2.1 | Payment provider client | R1 |")

    pack = two_versions(tmp, mutate)
    code, out = run(pack)
    ok = code == 1 and counts(out) == Counter({"REQ_DROPPED": 1}) and "R3" in out
    return ok, f"exit={code}\n{out.strip()}"


@check("a deletion is caught across an unsealed version, from the last sealed one",
       asserts={"REQ_DROPPED": 1})
def _(tmp):
    root = Path(tmp) / "ini"
    v11 = two_versions(tmp, lambda p: drop_requirement(p, "R3"))
    v12 = root / "v1.2"
    shutil.copytree(v11, v12)
    edit(v12, "00-index.md", "version: 1.1", "version: 1.2")
    edit(v12, "04-design.md", "## Screens", "## Screens\n\nA new screen.")
    code, out = run(v12)
    ok = (code == 1 and counts(out) == Counter({"REQ_DROPPED": 1})
          and "v1.0" in out)
    return ok, f"exit={code}\n{out.strip()}"


@check("a requirement withdrawn with a reason passes", asserts={})
def _(tmp):
    def mutate(pack):
        edit(pack, "02-requirements.md",
             "| R4 | A partner receives a webhook on successful charge | S | signature verified, replay rejected | PRD 5.3 |",
             "| R4 | A partner receives a webhook on successful charge | W | signature verified, replay rejected | PRD 5.3; withdrawn 2026-12-02, partner contract dropped webhooks |")
        edit(pack, "05-phases-wbs.md", "| WP-1.2.2 | Webhook receiver | R4 |",
             "| WP-1.2.2 | Webhook receiver | R3 |")

    code, out = run(two_versions(tmp, mutate))
    return code == 0, f"exit={code}\n{out.strip()}"


@check("a requirement withdrawn with an unchanged Source is caught",
       asserts={"W_NO_REASON": 1})
def _(tmp):
    def mutate(pack):
        edit(pack, "02-requirements.md",
             "| R4 | A partner receives a webhook on successful charge | S |",
             "| R4 | A partner receives a webhook on successful charge | W |")
        edit(pack, "05-phases-wbs.md", "| WP-1.2.2 | Webhook receiver | R4 |",
             "| WP-1.2.2 | Webhook receiver | R3 |")

    code, out = run(two_versions(tmp, mutate))
    ok = code == 1 and counts(out) == Counter({"W_NO_REASON": 1})
    return ok, f"exit={code}\n{out.strip()}"


@check("a requirement that stays withdrawn is not asked for a second reason", asserts={})
def _(tmp):
    def mutate(pack):
        edit(pack, "02-requirements.md",
             "| R4 | A partner receives a webhook on successful charge | S | signature verified, replay rejected | PRD 5.3 |",
             "| R4 | A partner receives a webhook on successful charge | W | signature verified, replay rejected | PRD 5.3; withdrawn 2026-12-02 |")
        edit(pack, "05-phases-wbs.md", "| WP-1.2.2 | Webhook receiver | R4 |",
             "| WP-1.2.2 | Webhook receiver | R3 |")

    root = Path(tmp) / "ini"
    v11 = two_versions(tmp, mutate)
    code, out = run(v11, "--seal", "--seal-root", str(root))
    assert code == 0, out
    v12 = root / "v1.2"
    shutil.copytree(v11, v12)
    edit(v12, "00-index.md", "version: 1.1", "version: 1.2")
    edit(v12, "04-design.md", "## Screens", "## Screens\n\nA new screen.")
    code, out = run(v12)
    return code == 0, f"exit={code}\n{out.strip()}"


@check("a work package deleted while its requirement is live is caught",
       asserts={"WP_DROPPED": 1, "UNCOVERED_REQ": 1, "DIAGRAM_DRIFT": 1,
                "INDEX_DANGLING": 1, "DANGLING_ARTIFACT": 1})
def _(tmp):
    def mutate(pack):
        path = pack / "05-phases-wbs.md"
        rows = path.read_text(encoding="utf-8").splitlines()
        path.write_text("\n".join(r for r in rows if not r.startswith("| WP-1.2.2 |")) + "\n",
                        encoding="utf-8")
        edit(pack, "05-phases-wbs.md", "| WP-1.1.1, WP-1.2.1, WP-1.2.2 |",
             "| WP-1.1.1, WP-1.2.1 |")
        edit(pack, "05-phases-wbs.md",
             "| WP-2.1.1 | Partner receipt notification | [ENABLER] for WP-1.2.2 | backend dev | WP-1.2.2 |",
             "| WP-2.1.1 | Partner receipt notification | [ENABLER] for WP-1.2.1 | backend dev | WP-1.2.1 |")

    code, out = run(two_versions(tmp, mutate))
    got = counts(out)
    ok = code == 1 and got == Counter({"WP_DROPPED": 1, "UNCOVERED_REQ": 1,
                                       "DIAGRAM_DRIFT": 1, "INDEX_DANGLING": 1,
                                       "DANGLING_ARTIFACT": 1})
    return ok, f"exit={code}\n{out.strip()}"


@check("a deleted work package still drawn in the sequence picture is drift",
       asserts={"DIAGRAM_DRIFT": 1})
def _(tmp):
    path = fresh(tmp) / "05-phases-wbs.md"
    rows = path.read_text(encoding="utf-8").splitlines()
    rows = [r for r in rows if not r.startswith("| WP-1.1.2 |")]
    # R5 was traced by the deleted package; hand it to a survivor so the only defect is the
    # picture that still draws the deleted box.
    rows = [r.replace("| R1,R2,R20,R21,R22 |", "| R1,R2,R5,R20,R21,R22 |") for r in rows]
    path.write_text("\n".join(rows) + "\n", encoding="utf-8")
    code, out = run(path.parent)
    ok = (code == 1 and counts(out) == Counter({"DIAGRAM_DRIFT": 1})
          and "WP-1.1.2" in out)
    return ok, f"exit={code}\n{out.strip()}"


@check("a work package folded into another is not flagged", asserts={})
def _(tmp):
    def mutate(pack):
        path = pack / "05-phases-wbs.md"
        rows = path.read_text(encoding="utf-8").splitlines()
        path.write_text("\n".join(r for r in rows if not r.startswith("| WP-1.1.2 |")) + "\n",
                        encoding="utf-8")
        edit(pack, "05-phases-wbs.md", '  A["WP-1.1.1"] --> B["WP-1.1.2"]', '  A["WP-1.1.1"]')
        edit(pack, "05-phases-wbs.md", "| WP-1.1.1 | Line-item API and cursor | R1,R2,R20,R21,R22 |",
             "| WP-1.1.1 | Line-item API and cursor | R1,R2,R5,R20,R21,R22 |")
        edit(pack, "05-phases-wbs.md", "| WP-1.1.1, WP-1.2.1, WP-1.2.2 |",
             "| WP-1.1.1, WP-1.2.1, WP-1.2.2 |")

    code, out = run(two_versions(tmp, mutate))
    return code == 0, f"exit={code}\n{out.strip()}"


@check("a changelog citing an id that does not resolve is caught",
       asserts={"CHANGELOG_DANGLING": 1})
def _(tmp):
    pack = two_versions(tmp, lambda p: edit(p, "04-design.md", "## Screens",
                                            "## Screens\n\nA new screen."))
    (pack.parent / "CHANGELOG.md").write_text(
        "# Changelog\n\nR4 gains a hint.\nR99 also changes.\n", encoding="utf-8")
    code, out = run(pack)
    got = findings(out)
    ok = (code == 1 and counts(out) == Counter({"CHANGELOG_DANGLING": 1})
          and got[0][0] == "CHANGELOG.md" and got[0][1] == 4)
    return ok, f"exit={code} findings={got}\n{out.strip()}"


@check("a changelog citing live ids passes", asserts={})
def _(tmp):
    pack = two_versions(tmp, lambda p: edit(p, "04-design.md", "## Screens",
                                            "## Screens\n\nA new screen."))
    (pack.parent / "CHANGELOG.md").write_text(
        "# Changelog\n\nR4 and WP-1.1.1 are unchanged. R20 still holds.\n",
        encoding="utf-8")
    code, out = run(pack)
    return code == 0, f"exit={code}\n{out.strip()}"


@check("a frozen older version is not told its successor's changelog dangles", asserts={})
def _(tmp):
    pack = two_versions(tmp, lambda p: edit(p, "04-design.md", "## Screens",
                                            "## Screens\n\nA new screen."))
    (pack.parent / "CHANGELOG.md").write_text(
        "# Changelog\n\nR99 is introduced in v1.1.\n", encoding="utf-8")
    code, out = run(pack.parent / "v1.0")
    return code == 0, f"exit={code}\n{out.strip()}"


# ---------------------------------------------------------------- version folders

@check("version folders: seal at the root, diff required, freeze holds",
       asserts={"VERSION_NO_DIFF": 1, "SEAL_STALE": 1, "SEAL_MISMATCH": 1})
def _(tmp):
    results = []
    root = Path(tmp) / "initiative"
    root.mkdir()
    v10 = root / "v1.0"
    shutil.copytree(FIXTURE, v10)
    code, out = run(v10, "--seal", "--seal-root", str(root))
    results.append(("version seals to a root seal",
                    code == 0 and (root / "v1.0.sha256").exists()
                    and not (v10 / "SEAL.sha256").exists()
                    and not (v10 / "v1.0.sha256").exists(), out))

    v11 = root / "v1.1"
    shutil.copytree(v10, v11)
    code, out = run(v11)
    results.append(("copied version with no diff is flagged",
                    code == 1 and "VERSION_NO_DIFF" in out, out))

    edit(v11, "00-index.md", "version: 1.0", "version: 1.1")
    edit(v11, "00-index.md", "date: 2026-11-25", "date: 2026-12-11")
    code, out = run(v11)
    results.append(("a version-and-date bump alone is still no-diff",
                    code == 1 and "VERSION_NO_DIFF" in out, out))

    edit(v11, "02-requirements.md",
         "| R4 | A partner receives a webhook on successful charge | S | signature verified, replay rejected | PRD 5.3 | test |",
         "| R4 | A partner receives a webhook on successful charge | S | signature verified, replay rejected | PRD 5.3 | test |\n"
         "| R99 | An audit log export covers the last 90 days | M | a 91-day request returns 400 | changelog | test |")
    code, out = run(v11)
    results.append(("new requirement is gated, not ignored",
                    code == 1 and "UNCOVERED_REQ R99" in out, out))

    q = v11 / "05-phases-wbs.md"
    q.write_text(
        q.read_text(encoding="utf-8").replace(
            "| WP-2.1.1 | Partner receipt notification |",
            "| WP-3.1.1 | Audit export query | R99 | backend dev | — | P1 | 90 days returned; 91 rejected | 04 §F1 | the LineItem row | the export query |\n"
            "| WP-2.1.1 | Partner receipt notification |").replace(
            '  A --> C["WP-1.2.1"]',
            '  A --> C["WP-1.2.1"]\n  A --> F["WP-3.1.1"]'),
        encoding="utf-8")
    edit(v11, "00-index.md", "questions_asked: 6",
         "  - source: RQ-09\n    target: R99\nquestions_asked: 6")
    code, out = run(v11, "--seal", "--seal-root", str(root))
    results.append(("changed version validates and seals clean",
                    code == 0 and (root / "v1.1.sha256").exists(), out))

    verify = subprocess.run(["sha256sum", "-c", "v1.1.sha256", "--quiet"],
                            cwd=root, capture_output=True, text=True)
    results.append(("root seal verifies without git", verify.returncode == 0,
                    verify.stdout + verify.stderr))

    (v11 / "04-design.md").write_text(
        (v11 / "04-design.md").read_text(encoding="utf-8") + "\nEdited after seal.\n",
        encoding="utf-8")
    code, out = run(v11)
    results.append(("edit to a sealed version is stale, not a no-diff",
                    code == 1 and "SEAL_STALE" in out and "VERSION_NO_DIFF" not in out, out))

    v12 = root / "v1.2"
    shutil.copytree(v11, v12)
    shutil.copy(root / "v1.1.sha256", root / "v1.2.sha256")
    edit(v12, "04-design.md", "## Screens", "## Screens\n\nA new screen.")
    code, out = run(v12)
    results.append(("a seal copied to the next version is a mismatch, not silent",
                    code == 1 and "SEAL_MISMATCH" in out, out))

    v13 = root / "v1.3"
    shutil.copytree(v12, v13)
    edit(v13, "00-index.md", "version: 1.1", "version: 1.3")
    edit(v13, "04-design.md", "## Screens", "## Screens\n\nA third screen.")
    code, out = run(v13, "--seal", "--seal-root", str(root))
    results.append(("a fresh version carries no inherited seal",
                    code == 0 and (root / "v1.3.sha256").exists()
                    and not (v13 / "SEAL.sha256").exists(), out))
    return [(label, ok, detail) for label, ok, detail in results]


# ---------------------------------------------------------------- lifecycle and CURRENT

@check("missing CURRENT on the highest sealed version", asserts={"CURRENT_MISSING": 1})
def _(tmp):
    root, pack = sealed_pack(tmp)
    seal_pack(root, pack)
    (root / "CURRENT").unlink()
    code, out = run(pack)
    return (code == 1 and counts(out) == Counter({"CURRENT_MISSING": 1})), f"exit={code}\n{out.strip()}"


@check("CURRENT naming a seal digest that does not hold", asserts={"CURRENT_MISMATCH": 1})
def _(tmp):
    root, pack = sealed_pack(tmp)
    seal_pack(root, pack)
    (root / "CURRENT").write_text("current: v1.0\nseal: " + "0" * 64 + "\n", encoding="utf-8")
    code, out = run(pack)
    return (code == 1 and counts(out) == Counter({"CURRENT_MISMATCH": 1})), f"exit={code}\n{out.strip()}"


@check("CURRENT pointing at an older sealed version is stale",
       asserts={"STALE_CURRENT": 1, "CHANGELOG_MISSING": 1, "CHANGELOG_DIFF_MISSING": 1})
def _(tmp):
    pack = two_sealed(tmp)
    root = pack.parent
    (root / "CHANGELOG.diff").unlink(missing_ok=True)
    digest = hashlib.sha256((root / "v1.0.sha256").read_bytes()).hexdigest()
    (root / "CURRENT").write_text(f"current: v1.0\nseal: {digest}\n", encoding="utf-8")
    code, out = run(pack)
    want = Counter({"STALE_CURRENT": 1, "CHANGELOG_MISSING": 1, "CHANGELOG_DIFF_MISSING": 1})
    return (code == 1 and counts(out) == want), f"exit={code}\n{out.strip()}"


@check("a diff that never names both sealed versions is stale",
       asserts={"CHANGELOG_DIFF_STALE": 1})
def _(tmp):
    pack = two_sealed(tmp)
    root = pack.parent
    (root / "CHANGELOG.md").write_text("Changed the screen wording.\n", encoding="utf-8")
    (root / "CHANGELOG.diff").write_text("diff for v1.0 only\n", encoding="utf-8")
    code, out = run(pack)
    return (code == 1 and counts(out) == Counter({"CHANGELOG_DIFF_STALE": 1})), f"exit={code}\n{out.strip()}"


@check("a one-line diff naming both versions is stale",
       asserts={"CHANGELOG_DIFF_STALE": 1})
def _(tmp):
    pack = two_sealed(tmp)
    root = pack.parent
    (root / "CHANGELOG.md").write_text("Changed the screen wording.\n", encoding="utf-8")
    (root / "CHANGELOG.diff").write_text("v1.0 v1.1\n", encoding="utf-8")
    code, out = run(pack)
    return (code == 1 and counts(out) == Counter({"CHANGELOG_DIFF_STALE": 1})), f"exit={code}\n{out.strip()}"


@check("sealing a second version writes a diff that validates clean")
def _(tmp):
    pack = two_sealed(tmp)
    root = pack.parent
    (root / "CHANGELOG.md").write_text("Changed the screen wording.\n", encoding="utf-8")
    code, out = run(pack)
    ok = (code == 0 and (root / "CHANGELOG.diff").exists())
    return ok, f"exit={code}\n{out.strip()}"


@check("the sealed diff shows the changed line")
def _(tmp):
    pack = two_sealed(tmp)
    text = (pack.parent / "CHANGELOG.diff").read_text(encoding="utf-8")
    return "A new screen." in text, repr(text[:400])


@check("a first-version seal writes no diff and still validates")
def _(tmp):
    root, pack = sealed_pack(tmp)
    seal_pack(root, pack)
    code, out = run(pack)
    ok = code == 0 and not (root / "CHANGELOG.diff").exists()
    return ok, f"exit={code}\n{out.strip()}"


@check("frontmatter version differing from the folder", asserts={"VERSION_MISMATCH": 1})
def _(tmp):
    root = Path(tmp) / "ini"
    pack = root / "v1.1"
    shutil.copytree(FIXTURE, pack)
    code, out = run(pack)
    return (code == 1 and counts(out) == Counter({"VERSION_MISMATCH": 1})), f"exit={code}\n{out.strip()}"


@case("unknown status", {"STATUS_UNKNOWN": 1})
def _(pack):
    edit(pack, "00-index.md", "status: ready", "status: pending")
    return pack


@check("an older version folder with no seal beside a newer sealed one",
       asserts={"VERSION_UNSEALED": 1})
def _(tmp):
    root = Path(tmp) / "ini"
    root.mkdir()
    v11 = root / "v1.1"
    shutil.copytree(FIXTURE, v11)
    edit(v11, "00-index.md", "version: 1.0", "version: 1.1")
    seal_pack(root, v11)
    v10 = root / "v1.0"
    shutil.copytree(FIXTURE, v10)
    code, out = run(v10)
    return (code == 1 and counts(out) == Counter({"VERSION_UNSEALED": 1})), f"exit={code}\n{out.strip()}"


# ---------------------------------------------------------------- provenance and registers

@case("missing roadmap field", {"PROVENANCE_MISSING": 1})
def _(pack):
    edit(pack, "00-index.md", "roadmap: payload\n", "")
    return pack


@case("unstructured source artifacts", {"SOURCE_ARTIFACTS_UNSTRUCTURED": 1})
def _(pack):
    path = pack / "00-index.md"
    lines = path.read_text(encoding="utf-8").splitlines()
    start = lines.index("source_artifacts:")
    end = lines.index("id_map:")
    lines[start:end] = ["source_artifacts:", "  - PRD v3 sections 2 and 5"]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return pack


@case("missing rules version", {"RULE_VERSION_MISSING": 1})
def _(pack):
    edit(pack, "00-index.md", "rules_version: 1\n", "")
    return pack


@case("a requirement missing from the id map", {"UNTRACED_REQUIREMENT": 1})
def _(pack):
    edit(pack, "00-index.md", "  - source: RQ-04\n    target: R4\n", "")
    return pack


@case("a register table missing its lifecycle columns", {"PACK_RECORD_MISSING_REGISTER": 1})
def _(pack):
    edit(pack, "06-delegated-and-open.md", "| Status | Superseded by | Reopened by |", "|")
    return pack


@case("a resolved row still active in a register", {"PACK_RESOLVED_ITEM_ACTIVE": 1})
def _(pack):
    edit(pack, "06-delegated-and-open.md", "| active | - | - |", "| superseded | - | - |")
    return pack


@case("a superseded-by token that resolves nowhere", {"PACK_SUPERSESSION_DANGLING": 1})
def _(pack):
    edit(pack, "06-delegated-and-open.md", "| active | - | - |", "| active | D9 | - |")
    return pack


@case("a phase including a work package from another phase", {"PHASE_MEMBERSHIP": 1})
def _(pack):
    edit(pack, "05-phases-wbs.md", "| WP-1.1.1, WP-1.2.1, WP-1.2.2 |",
         "| WP-1.1.1, WP-1.2.1, WP-1.2.2, WP-2.1.1 |")
    return pack


# ---------------------------------------------------------------- handoff

def write_tracker(tmp, issues):
    path = Path(tmp) / "tracker.json"
    path.write_text(json.dumps(issues), encoding="utf-8")
    return path


@check("handoff of a clean handed-off pack passes with fit and actions")
def _(tmp):
    _proj, ini = handoff_setup(tmp)
    code, out = run_args(ini, "--handoff")
    fit = report_of(out, "fit_report")
    report = report_of(out, "handoff_report")
    actions = report.get("actions", [])
    ok = (code == 0 and report.get("version") == "v1.0"
          and report.get("status") == "handed-off"
          and "create-epic" in actions
          and "create-story WP-1.1.1" in actions
          and "create-proof P1" in actions and "create-proof P2" in actions
          and all(w.get("park_reason") is None for w in fit.get("work_packages", [])))
    return ok, f"exit={code}\n{out.strip()}"


@check("handoff without a root seal is unsealed and not handed off",
       asserts={"VERSION_UNSEALED": 1, "HANDOFF_NOT_SEALED": 1, "CURRENT_MISMATCH": 1})
def _(tmp):
    _proj, ini = handoff_setup(tmp)
    (ini / "v1.0.sha256").unlink()
    code, out = run_args(ini, "--handoff")
    got = counts(out)
    ok = code == 1 and got.get("VERSION_UNSEALED") == 1 and got.get("HANDOFF_NOT_SEALED") == 1
    return ok, f"exit={code} findings={dict(got)}\n{out.strip()}"


@check("handoff of a ready pack is not handed off", asserts={"HANDOFF_NOT_SEALED": 1})
def _(tmp):
    _proj, ini = handoff_setup(tmp)
    pack = ini / "v1.0"
    edit(pack, "00-index.md", "status: handed-off", "status: ready")
    (ini / "v1.0.sha256").unlink()
    seal_pack(ini, pack)
    code, out = run_args(ini, "--handoff")
    return (code == 1 and counts(out) == Counter({"HANDOFF_NOT_SEALED": 1})), f"exit={code}\n{out.strip()}"


@check("handoff catches a source artifact whose hash moved",
       asserts={"PROVENANCE_MISMATCH": 1})
def _(tmp):
    _proj, ini = handoff_setup(tmp)
    (ini / "source-prd.md").write_text("Changed after the pack was written.\n", encoding="utf-8")
    code, out = run_args(ini, "--handoff")
    return (code == 1 and counts(out) == Counter({"PROVENANCE_MISMATCH": 1})), f"exit={code}\n{out.strip()}"


@check("handoff catches a roadmap that cannot be found",
       asserts={"PROVENANCE_MISMATCH": 1})
def _(tmp):
    proj, ini = handoff_setup(tmp)
    shutil.rmtree(proj / "docs" / "roadmap")
    code, out = run_args(ini, "--handoff")
    return (code == 1 and counts(out) == Counter({"PROVENANCE_MISMATCH": 1})), f"exit={code}\n{out.strip()}"


@check("handoff without an id map misses provenance", asserts={"PROVENANCE_MISSING": 1})
def _(tmp):
    _proj, ini = handoff_setup(tmp)
    pack = ini / "v1.0"
    path = pack / "00-index.md"
    lines = path.read_text(encoding="utf-8").splitlines()
    start = lines.index("id_map:")
    end = lines.index("questions_asked: 6")
    del lines[start:end]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    code, out = run_args(ini, "--handoff")
    got = counts(out)
    return (code == 1 and got.get("PROVENANCE_MISSING", 0) >= 1), f"exit={code} findings={dict(got)}\n{out.strip()}"


@check("handoff under newer rules than the pack records",
       asserts={"RULE_VERSION_MISMATCH": 1, "SEALED_UNDER_OLD_RULES": 1})
def _(tmp):
    _proj, ini = handoff_setup(tmp)
    code, out = run_args(ini, "--handoff", "--rules-version", "2")
    want = Counter({"RULE_VERSION_MISMATCH": 1, "SEALED_UNDER_OLD_RULES": 1})
    return (code == 1 and counts(out) == want), f"exit={code}\n{out.strip()}"


@check("fit parks an oversize work package with the slicing reason",
       asserts={"WP_OVERSIZE": 1})
def _(tmp):
    _proj, ini = handoff_setup(tmp, OVERSIZE_ROOT)
    code, out = run_args(ini, "--handoff")
    ok = (code == 1 and counts(out) == Counter({"WP_OVERSIZE": 1})
          and "too big for one spec: WP-1.1.1 needs slicing" in out)
    return ok, f"exit={code}\n{out.strip()}"


@check("handoff adopts open epic and story markers from the tracker")
def _(tmp):
    _proj, ini = handoff_setup(tmp)
    tracker = write_tracker(tmp, [
        {"number": 10, "state": "open", "body": "pack-epic: invoice-rework@v1.0"},
        {"number": 11, "state": "open", "body": "pack: invoice-rework@v1.0 WP-1.1.1"},
    ])
    code, out = run_args(ini, "--handoff", "--tracker", str(tracker))
    actions = report_of(out, "handoff_report").get("actions", [])
    ok = (code == 0 and "adopt-epic #10" in actions
          and "adopt-story WP-1.1.1 #11" in actions
          and "create-story WP-1.1.2" in actions)
    return ok, f"exit={code} actions={actions}\n{out.strip()}"


@check("tracker markers do not capture provenance tokens as targets")
def _(tmp):
    import importlib.util
    spec = importlib.util.spec_from_file_location("validate_pack", VALIDATOR)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    markers = module.tracker_markers([
        {"number": 10, "state": "open", "body": "pack-epic: invoice-rework@v1.0 roadmap:payload release:REL-1"},
        {"number": 11, "state": "open", "body": "pack: invoice-rework@v1.0 WP-1.1.1 roadmap:payload release:REL-1"},
    ])
    ok = (len(markers) == 2 and markers[0]["target"] is None
          and markers[1]["target"] == "WP-1.1.1")
    return ok, repr(markers)


@check("handoff adopts an open epic with a full provenance marker")
def _(tmp):
    _proj, ini = handoff_setup(tmp)
    tracker = write_tracker(tmp, [
        {"number": 10, "state": "open", "body": "pack-epic: invoice-rework@v1.0 roadmap:payload release:REL-1"},
    ])
    code, out = run_args(ini, "--handoff", "--tracker", str(tracker))
    actions = report_of(out, "handoff_report").get("actions", [])
    return (code == 0 and "adopt-epic #10" in actions), f"exit={code} actions={actions}\n{out.strip()}"


@check("handoff reports a closed epic instead of recreating it")
def _(tmp):
    _proj, ini = handoff_setup(tmp)
    tracker = write_tracker(tmp, [
        {"number": 9, "state": "closed", "body": "pack-epic: invoice-rework@v1.0"},
    ])
    code, out = run_args(ini, "--handoff", "--tracker", str(tracker))
    actions = report_of(out, "handoff_report").get("actions", [])
    return (code == 0 and "report-closed-epic" in actions), f"exit={code} actions={actions}\n{out.strip()}"


@check("an open epic for an older version blocks handoff",
       asserts={"TRACKER_OLD_VERSION_OPEN": 1})
def _(tmp):
    _proj, ini = handoff_setup(tmp)
    tracker = write_tracker(tmp, [
        {"number": 10, "state": "open", "body": "pack-epic: invoice-rework@v0.9"},
    ])
    code, out = run_args(ini, "--handoff", "--tracker", str(tracker))
    return (code == 1 and counts(out).get("TRACKER_OLD_VERSION_OPEN") == 1), f"exit={code}\n{out.strip()}"


@check("two open epics for the current version are ambiguous",
       asserts={"TRACKER_AMBIGUOUS_OPEN": 1})
def _(tmp):
    _proj, ini = handoff_setup(tmp)
    tracker = write_tracker(tmp, [
        {"number": 10, "state": "open", "body": "pack-epic: invoice-rework@v1.0"},
        {"number": 12, "state": "open", "body": "pack-epic: invoice-rework@v1.0"},
    ])
    code, out = run_args(ini, "--handoff", "--tracker", str(tracker))
    return (code == 1 and counts(out).get("TRACKER_AMBIGUOUS_OPEN") == 1), f"exit={code}\n{out.strip()}"


@check("an open pack marker with no version provenance is ambiguous",
       asserts={"TRACKER_AMBIGUOUS_OPEN": 1})
def _(tmp):
    _proj, ini = handoff_setup(tmp)
    tracker = write_tracker(tmp, [
        {"number": 13, "state": "open", "body": "pack: invoice-rework"},
    ])
    code, out = run_args(ini, "--handoff", "--tracker", str(tracker))
    return (code == 1 and counts(out).get("TRACKER_AMBIGUOUS_OPEN") == 1), f"exit={code}\n{out.strip()}"


# ---------------------------------------------------------------- resume

def resume_setup(tmp, source=None):
    proj = Path(tmp) / "proj"
    ini = proj / "docs" / "plan" / "ini"
    shutil.copytree(source or MINI_ROOT, ini)
    return proj, ini


@check("resume of a handed-off sealed pack points at pack-to-issues")
def _(tmp):
    proj, _ini = resume_setup(tmp)
    code, out = run_args("--resume", str(proj))
    return (code == 0 and "next_action: pack-to-issues" in out), f"exit={code}\n{out.strip()}"


@check("resume of a ready pack points at master-plan phases")
def _(tmp):
    proj, _ini = resume_setup(tmp, INI_FIXTURE)
    code, out = run_args("--resume", str(proj))
    return (code == 0 and "next_action: master-plan Phase 5/6" in out), f"exit={code}\n{out.strip()}"


@check("resume with no initiative stops", asserts={"NO_INITIATIVE": 1})
def _(tmp):
    proj = Path(tmp) / "proj"
    proj.mkdir()
    code, out = run_args("--resume", str(proj))
    ok = code == 1 and "NO_INITIATIVE" in out and "next_action: stop" in out
    return ok, f"exit={code}\n{out.strip()}"


@check("resume with two initiatives stops", asserts={"MULTIPLE_INITIATIVES": 1})
def _(tmp):
    proj, _ini = resume_setup(tmp)
    shutil.copytree(MINI_ROOT, proj / "docs" / "plan" / "other")
    code, out = run_args("--resume", str(proj))
    ok = code == 1 and "MULTIPLE_INITIATIVES" in out and "next_action: stop" in out
    return ok, f"exit={code}\n{out.strip()}"


@check("resume names an unsealed draft version", asserts={"UNSEALED_DRAFT_VERSION": 1})
def _(tmp):
    proj, ini = resume_setup(tmp)
    shutil.copytree(ini / "v1.0", ini / "v1.1")
    code, out = run_args("--resume", str(proj))
    ok = (code == 1 and counts(out).get("UNSEALED_DRAFT_VERSION") == 1
          and "next_action: master-plan Phase 5/6" in out)
    return ok, f"exit={code}\n{out.strip()}"


@check("resume lists tracker epics and flags an old open epic",
       asserts={"TRACKER_OLD_VERSION_OPEN": 1})
def _(tmp):
    proj, _ini = resume_setup(tmp)
    tracker = write_tracker(tmp, [
        {"number": 21, "state": "open", "body": "pack-epic: invoice-rework@v0.9"},
    ])
    code, out = run_args("--resume", str(proj), "--tracker", str(tracker))
    ok = (code == 1 and counts(out).get("TRACKER_OLD_VERSION_OPEN") == 1 and "21" in out)
    return ok, f"exit={code}\n{out.strip()}"


# ---------------------------------------------------------------- spec parity

def declared_codes():
    return set(CHECK_RE.findall(GATE.read_text(encoding="utf-8")))


def emitted_codes():
    """Every all-caps string literal in the validator, minus the two known non-codes."""
    literals = set(re.findall(r'"([A-Z][A-Z_]{3,})"', VALIDATOR.read_text(encoding="utf-8")))
    return literals - {"TODO", "TBD"}


def spec_parity():
    declared = declared_codes()
    emitted = emitted_codes()
    checks = []

    missing_from_spec = sorted(emitted - declared)
    checks.append(("every finding code the validator emits is declared in gate.md",
                   not missing_from_spec, f"undeclared: {missing_from_spec}"))

    never_emitted = sorted(declared - emitted - FREE_TEXT_ASSERTED)
    checks.append(("every code declared in gate.md is emitted by the validator",
                   not never_emitted, f"declared but never emitted: {never_emitted}"))

    never_asserted = sorted(declared - set(ASSERTED) - set(FREE_TEXT_ASSERTED))
    checks.append(("every declared code is asserted by a passing case",
                   not never_asserted,
                   f"no passing expectation or free-text check contains: {never_asserted}"))
    return checks


def main():
    failures = 0
    with tempfile.TemporaryDirectory() as tmp:
        for i, (name, fn) in enumerate(CHECKS):
            sub = Path(tmp) / f"check{i}"
            sub.mkdir()
            try:
                result = fn(sub)
            except AssertionError as exc:
                failures += report(name, False, f"setup failed: {exc}")
                continue
            except Exception as exc:  # a crashing check is a defect in the suite
                failures += report(name, False, f"crashed: {exc!r}")
                continue
            if isinstance(result, tuple):
                result = [(name, result[0], result[1])]
            for label, ok, detail in result:
                failures += report(label, ok, detail)

    parity = spec_parity()
    for name, ok, detail in parity:
        failures += report(name, ok, detail)

    print(f"\n{failures} failure(s) across {len(CHECKS)} check(s) + {len(parity)} parity check(s)")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
