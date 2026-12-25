#!/usr/bin/env python3
"""Tests for validate_roadmap.py.

Fixtures are built in a temporary directory at run time, so the skill folder
ships no test data. Each case breaks one thing and asserts the code that names
that break fires. The clean cases assert zero findings.

    python3 test_validate_roadmap.py
"""

import sys
import tempfile
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from validate_roadmap import validate  # noqa: E402

PROJECT = """# Payload tracking — project definition

status: approved

## Vision
Pallet state comes from the scanners, not from paper.

## Users and today's process
| User | Today | Wants |
|---|---|---|
| Operator | Paper traveller per pallet | Log a stop in one tap |

## In scope
Pallet status and stop reasons for the pilot line.

## Out of scope
- RQ-04 — supplier quality: SAP owns it.

## Success
- The weekly meeting runs from the report.

## Never
- Machine control: this system reads signals and never commands a line.

## Binding constraints
| Constraint | Effect |
|---|---|
| Two in-house IT people | slow |

## Assumptions
| Id | Assumption | Owner | Confirm by |
|---|---|---|---|
| A-1 | A pilot line can be chosen | plant manager | REL-1 |

## Open questions
| Id | Question | Owner | By |
|---|---|---|---|
| O-1 | Which plant is the pilot? | director | REL-1 |
"""

REQUIREMENTS = """# Requirements

## Functional
| Id | Requirement | Acceptance criterion | Source | Release |
|---|---|---|---|---|
| RQ-01 | See the current state of a scanner | A tile changes within 5s | concept note | 1 |
| RQ-02 | Record a stop reason | One reason from a fixed list | concept note | 1 |
| RQ-03 | Produce the weekly report | Matches the shift records | plant manager | 2 |
| RQ-04 | Track supplier quality | A defect reaches the queue | quality engineer |  |

## Non-functional
| Id | Target | Value |
|---|---|---|
| N-01 | Signal freshness | 5s at p95 |

## Capability map
| Id | Capability | Makes possible | Requirements |
|---|---|---|---|
| C-01 | Status board | One screen that reflects the line | RQ-01 |
| C-02 | Stop capture | Stops attributed | RQ-02 |
| C-03 | Weekly report | The meeting runs from data | RQ-03 |
"""

ROADMAP = """# Roadmap

slug: payload
revision: 1
status: draft

## Foundations
| Id | Foundation | Unblocks | Home |
|---|---|---|---|
| F-01 | Scanner signal intake | C-01, C-02 | inside REL-1 |

## REL-1 — The line is visible
**Objective** An operator sees the pallets that are moving.
**Delivers** C-01, C-02; F-01.
**Depends on** O-1 (pilot named), F-01 signal audit, A-1 confirmed.
**Exit criteria**
- Every scanner appears with a state that changes.
- A stop appears with the reason an operator chose.
**Not in this release** Reporting, a second site.

## REL-2 — Numbers we trust
**Objective** The weekly report comes from captured events.
**Delivers** C-03.
**Depends on** REL-1.
**Exit criteria**
- The report matches the shift records for a test week.
**Not in this release** The quality loop.

## Sequence rationale
REL-1 first because the undocumented registers are the one real unknown.

## Parallel tracks
The report template can be specified while REL-1 is built.

## Changelog
### Revision 1 — approved
First approval.
"""

DECISIONS = """# Decisions

## Deferred
| Id | Decision | Owner | Settle by | Constraint carried |
|---|---|---|---|---|
| D-1 | Build or buy a commercial product | steering group | REL-1 | Custom is assumed |

## Settled
| Id | Decision | Date | Source |
|---|---|---|---|
| — | SAP stays the master | — | project definition |
"""

CLOSED_ROADMAP = """# Roadmap

slug: payload
revision: 4
status: approved

## Foundations
| Id | Foundation | Unblocks | Home |
|---|---|---|---|
| F-01 | Scanner signal intake | C-01, C-02 | inside REL-1 |

## REL-1 — The line is visible
**Objective** An operator sees the pallets that are moving.
**Delivers** C-01, C-02; F-01.
**Depends on** O-1 (pilot named), F-01 signal audit, A-1 confirmed.
**Exit criteria**
- Every scanner appears with a state that changes.
- A stop appears with the reason an operator chose.
**Not in this release** Reporting, a second site.
**As built** 2026-01-12 — the board and stop capture shipped. Exit criterion 2 failed.
**Disposition** C-02 — re-homed to REL-2, with the report that gives it a reason.

## REL-2 — Numbers we trust
**Objective** The weekly report comes from captured events.
**Delivers** C-02, C-03.
**Depends on** REL-1.
**Exit criteria**
- The report matches the shift records for a test week.
**Not in this release** The quality loop.

## Sequence rationale
REL-1 first because the undocumented registers are the one real unknown.

## Parallel tracks
The report template can be specified while REL-1 is built.

## Changelog
### Revision 4 — approved
REL-1 shipped without exit criterion 2. C-02 re-homed to REL-2. Affects REL-1, REL-2.
### Revision 3 — approved
Earlier revision.
### Revision 2 — approved
Earlier revision.
### Revision 1 — approved
First approval.
"""


def base():
    return {"PROJECT.md": PROJECT, "REQUIREMENTS.md": REQUIREMENTS,
            "ROADMAP.md": ROADMAP, "DECISIONS.md": DECISIONS}


def closed():
    files = base()
    files["ROADMAP.md"] = CLOSED_ROADMAP
    files["history/rev-01.md"] = ROADMAP
    files["history/rev-02.md"] = ROADMAP.replace("revision: 1", "revision: 2")
    files["history/rev-03.md"] = ROADMAP.replace("revision: 1", "revision: 3")
    files["history/rev-04.md"] = CLOSED_ROADMAP
    return files


def sync(files):
    """Keep rev-04 equal to the live file, as a real approval would."""
    if "history/rev-04.md" in files:
        files["history/rev-04.md"] = files["ROADMAP.md"]
    return files


def run(files):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / "payload"
        root.mkdir()
        for name, text in files.items():
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        _, findings = validate(root)
        return {f.code for f in findings}, findings


def mutate(name, old, new):
    files = base()
    assert old in files[name], f"{old!r} not in {name}"
    files[name] = files[name].replace(old, new, 1)
    return files


CASES = []


def case(fn):
    CASES.append(fn)
    return fn


# ---------------------------------------------------------------- clean

@case
def clean_open_roadmap():
    return base(), set()


@case
def clean_closed_roadmap():
    return closed(), set()


@case
def clean_second_disposition_appended():
    files = closed()
    files["ROADMAP.md"] = CLOSED_ROADMAP.replace(
        "**Disposition** C-02 — re-homed to REL-2, with the report that gives it a reason.",
        "**Disposition** C-02 — re-homed to REL-2, with the report that gives it a reason.\n"
        "**Disposition** C-01 — merged into C-02.")
    return sync(files), set()


@case
def hidden_working_folder_is_allowed():
    files = base()
    files[".working/notes.md"] = "scratch"
    return files, set()


@case
def extension_suffix_is_allowed():
    return mutate("DECISIONS.md", "## Settled",
                  "## Corrections (extension)\n\n| Id | Fix |\n|---|---|\n| P-01 | x |\n\n"
                  "## Settled"), set()


# ---------------------------------------------------------------- shape

@case
def missing_doc():
    files = base()
    del files["DECISIONS.md"]
    return files, {"MISSING_DOC"}


@case
def unexpected_file():
    files = base()
    files["timeline.html"] = "<html></html>"
    return files, {"UNEXPECTED_FILE"}


@case
def header_missing_slug():
    return mutate("ROADMAP.md", "slug: payload\n", ""), {"HEADER_MISSING"}


@case
def section_missing():
    return mutate("PROJECT.md", "## Success\n- The weekly meeting runs from the report.\n\n",
                  ""), {"SECTION_MISSING"}


@case
def section_unexpected_in_roadmap():
    return mutate("ROADMAP.md", "## Sequence rationale",
                  "## Notes\nSome notes.\n\n## Sequence rationale"), \
        {"SECTION_UNEXPECTED"}


@case
def section_unexpected_in_decisions():
    return mutate("DECISIONS.md", "## Settled",
                  "## How to change this file\nEdit it.\n\n## Settled"), \
        {"SECTION_UNEXPECTED"}


@case
def missing_column():
    files = mutate("PROJECT.md", "| Id | Assumption | Owner | Confirm by |",
                   "| Id | Assumption | Confirm by |")
    files["PROJECT.md"] = files["PROJECT.md"].replace(
        "| A-1 | A pilot line can be chosen | plant manager | REL-1 |",
        "| A-1 | A pilot line can be chosen | REL-1 |")
    return files, {"MISSING_COLUMN"}


@case
def merged_table_rows():
    return mutate("PROJECT.md", "| Two in-house IT people | slow |",
                  "| Two in-house IT people || slow |"), {"TABLE_ROW_ARITY"}


@case
def heading_order():
    return mutate("REQUIREMENTS.md", "## Capability map\n",
                  "## Capability map\n### C-12 two\nx\n### C-11 one\nx\n"), \
        {"HEADING_ORDER"}


@case
def id_gap():
    return mutate("REQUIREMENTS.md", "| N-01 | Signal freshness | 5s at p95 |",
                  "| N-03 | Signal freshness | 5s at p95 |"), {"ID_GAP"}


@case
def bad_id():
    return mutate("REQUIREMENTS.md", "| RQ-03 | Produce the weekly report",
                  "| RQ-3 | Produce the weekly report"), {"BAD_ID"}


@case
def duplicate_id():
    files = mutate("REQUIREMENTS.md", "| RQ-04 | Track supplier quality",
                   "| RQ-01 | Track supplier quality")
    # Keep a stated release on the duplicate row so only the duplicate fires.
    files["REQUIREMENTS.md"] = files["REQUIREMENTS.md"].replace(
        "| RQ-01 | Track supplier quality | A defect reaches the queue | quality engineer |  |",
        "| RQ-01 | Track supplier quality | A defect reaches the queue | quality engineer | 1 |")
    return files, {"DUPLICATE_ID"}


# ---------------------------------------------------------------- registration

@case
def req_dangling():
    return mutate("ROADMAP.md", "**Delivers** C-03.", "**Delivers** C-03, RQ-09."), \
        {"REQ_DANGLING"}


@case
def req_unplaced():
    files = base()
    files["PROJECT.md"] = PROJECT.replace(
        "- RQ-04 — supplier quality: SAP owns it.",
        "- Supplier quality: SAP owns it.")
    return files, {"REQ_UNPLACED"}


@case
def req_double_placed():
    # A stated cell naming two releases is the double placement now.
    return mutate("REQUIREMENTS.md",
                  "| RQ-01 | See the current state of a scanner | A tile changes within 5s | concept note | 1 |",
                  "| RQ-01 | See the current state of a scanner | A tile changes within 5s | concept note | 1, 2 |"), \
        {"REQ_DOUBLE_PLACED"}


@case
def cap_dangling():
    return mutate("ROADMAP.md", "**Delivers** C-03.", "**Delivers** C-09."), \
        {"CAP_DANGLING", "CAP_UNPLACED"}


@case
def cap_unplaced():
    return mutate("REQUIREMENTS.md",
                  "| C-03 | Weekly report | The meeting runs from data | RQ-03 |",
                  "| C-03 | Weekly report | The meeting runs from data | RQ-03 |\n"
                  "| C-04 | Quality loop | Defects caught early | RQ-04 |"), \
        {"CAP_UNPLACED"}


@case
def fdn_home_mismatch():
    return mutate("ROADMAP.md",
                  "| F-01 | Scanner signal intake | C-01, C-02 | inside REL-1 |",
                  "| F-01 | Scanner signal intake | C-01, C-02 | inside REL-2 |"), \
        {"FDN_HOME_MISMATCH"}


@case
def fdn_unhomed():
    return mutate("ROADMAP.md",
                  "| F-01 | Scanner signal intake | C-01, C-02 | inside REL-1 |",
                  "| F-01 | Scanner signal intake | C-01, C-02 | inside REL-1 |\n"
                  "| F-02 | Identity | every release | |"), {"FDN_UNHOMED"}


@case
def dep_dangling():
    return mutate("ROADMAP.md", "A-1 confirmed.", "A-9 confirmed."), {"DEP_DANGLING"}


@case
def rel_dep_missing():
    return mutate("ROADMAP.md", "**Depends on** REL-1.", "**Depends on** REL-3."), \
        {"DEP_DANGLING"}


@case
def rel_self_dependency():
    return mutate("ROADMAP.md", "**Depends on** REL-1.", "**Depends on** REL-2."), \
        {"REL_ORDER"}


@case
def rel_no_field():
    return mutate("ROADMAP.md", "**Not in this release** Reporting, a second site.\n",
                  ""), {"REL_NO_FIELD"}


@case
def release_plan_in_project():
    return mutate("PROJECT.md", "Pallet status and stop reasons for the pilot line.",
                  "Pallet status. From release 3 the client is a native app."), \
        {"RELEASE_PLAN_IN_PROJECT"}


@case
def release_column_in_project():
    return mutate("PROJECT.md", "| User | Today | Wants |",
                  "| User | Release | Today | Wants |"), \
        {"RELEASE_PLAN_IN_PROJECT", "TABLE_ROW_ARITY"}


# ---------------------------------------------------------------- history

@case
def snapshot_missing():
    files = base()
    files["ROADMAP.md"] = (ROADMAP.replace("revision: 1", "revision: 2")
                           .replace("status: draft", "status: approved")
                           .replace("### Revision 1 — approved",
                                    "### Revision 2 — approved\nDone.\n"
                                    "### Revision 1 — approved"))
    return files, {"SNAPSHOT_MISSING"}


@case
def snapshot_stale():
    files = closed()
    files["ROADMAP.md"] = (CLOSED_ROADMAP.replace("revision: 4", "revision: 5")
                           .replace("### Revision 4 — approved",
                                    "### Revision 5 — approved\nx\n"
                                    "### Revision 4 — approved"))
    return files, {"SNAPSHOT_MISSING", "SNAPSHOT_STALE"}


@case
def snapshot_label():
    files = closed()
    files["history/rev-02.md"] = ROADMAP.replace("revision: 1", "revision: 7")
    return files, {"SNAPSHOT_LABEL"}


@case
def snapshot_gap():
    files = closed()
    del files["history/rev-02.md"]
    return files, {"SNAPSHOT_GAP"}


@case
def changelog_no_entry():
    files = base()
    files["ROADMAP.md"] = ROADMAP.replace("revision: 1", "revision: 2")
    return files, {"CHANGELOG_NO_ENTRY"}


@case
def changelog_out_of_order():
    files = closed()
    files["ROADMAP.md"] = CLOSED_ROADMAP.replace(
        "### Revision 4 — approved\nREL-1 shipped without exit criterion 2. C-02 re-homed to REL-2. Affects REL-1, REL-2.\n### Revision 3 — approved\nEarlier revision.",
        "### Revision 3 — approved\nEarlier revision.\n### Revision 4 — approved\nREL-1 shipped without exit criterion 2. C-02 re-homed to REL-2. Affects REL-1, REL-2.")
    return sync(files), {"CHANGELOG_ORDER"}


@case
def closed_release_edited():
    files = closed()
    files["ROADMAP.md"] = CLOSED_ROADMAP.replace(
        "**Objective** An operator sees the pallets that are moving.",
        "**Objective** An operator sees every pallet, always.")
    return files, {"CLOSED_RELEASE_EDITED"}


@case
def closed_release_exit_criterion_edited():
    files = closed()
    files["ROADMAP.md"] = CLOSED_ROADMAP.replace(
        "- A stop appears with the reason an operator chose.",
        "- A stop appears with a reason.")
    return files, {"CLOSED_RELEASE_EDITED"}


# ---------------------------------------------------------------- drift

@case
def disposition_dangling():
    files = closed()
    files["ROADMAP.md"] = CLOSED_ROADMAP.replace(
        "**Disposition** C-02 — re-homed to REL-2, with the report that gives it a reason.",
        "**Disposition** C-09 — re-homed to REL-2.")
    return sync(files), {"DISPOSITION_DANGLING"}


@case
def disposition_target_earlier():
    files = closed()
    files["ROADMAP.md"] = CLOSED_ROADMAP.replace(
        "**Disposition** C-02 — re-homed to REL-2, with the report that gives it a reason.",
        "**Disposition** C-02 — re-homed to REL-1.")
    return sync(files), {"DISPOSITION_TARGET"}


@case
def disposition_target_missing_release():
    files = closed()
    files["ROADMAP.md"] = CLOSED_ROADMAP.replace(
        "**Disposition** C-02 — re-homed to REL-2, with the report that gives it a reason.",
        "**Disposition** C-02 — re-homed to REL-9.")
    return sync(files), {"DISPOSITION_TARGET"}


@case
def disposition_merged_resolves():
    files = closed()
    files["ROADMAP.md"] = CLOSED_ROADMAP.replace(
        "**Disposition** C-02 — re-homed to REL-2, with the report that gives it a reason.",
        "**Disposition** C-02 — merged into C-03.")
    return sync(files), set()


@case
def disposition_no_target():
    files = closed()
    files["ROADMAP.md"] = CLOSED_ROADMAP.replace(
        "**Disposition** C-02 — re-homed to REL-2, with the report that gives it a reason.",
        "**Disposition** C-02 — we will deal with it later.")
    return sync(files), {"DISPOSITION_TARGET"}


@case
def as_built_orphan():
    files = closed()
    files["ROADMAP.md"] = CLOSED_ROADMAP.replace("**As built** 2026-01-12 — ", "")
    return sync(files), {"AS_BUILT_ORPHAN"}


# ---------------------------------------------------------------- requirement tables

@case
def requirements_section_read():
    files = mutate("REQUIREMENTS.md", "## Functional", "## Requirements")
    files["REQUIREMENTS.md"] = files["REQUIREMENTS.md"].replace(
        "| RQ-04 | Track supplier quality | A defect reaches the queue | quality engineer |  |",
        "| RQ-01 | Track supplier quality | A defect reaches the queue | quality engineer | 1 |")
    return files, {"DUPLICATE_ID"}


@case
def requirement_gap_under_requirements_heading():
    files = mutate("REQUIREMENTS.md", "## Functional", "## Requirements")
    text = files["REQUIREMENTS.md"]
    text = text.replace(
        "| RQ-02 | Record a stop reason | One reason from a fixed list | concept note | 1 |\n", "")
    text = text.replace("| C-02 | Stop capture | Stops attributed | RQ-02 |",
                        "| C-02 | Stop capture | Stops attributed | |")
    files["REQUIREMENTS.md"] = text
    return files, {"ID_GAP"}


@case
def range_in_delivers():
    files = mutate("ROADMAP.md", "**Delivers** C-01, C-02; F-01.",
                   "**Delivers** C-01, C-02, RQ-01 to RQ-03; F-01.")
    text = files["REQUIREMENTS.md"]
    for row in ("| C-01 | Status board | One screen that reflects the line | RQ-01 |",
                "| C-02 | Stop capture | Stops attributed | RQ-02 |",
                "| C-03 | Weekly report | The meeting runs from data | RQ-03 |"):
        assert row in text, row
        text = text.replace(row, row.replace(row.split("|")[-2], " "))
    files["REQUIREMENTS.md"] = text
    return files, set()


@case
def home_not_a_release():
    return mutate("ROADMAP.md",
                  "| F-01 | Scanner signal intake | C-01, C-02 | inside REL-1 |",
                  "| F-01 | Scanner signal intake | C-01, C-02 | release 1 |"), \
        {"FDN_UNHOMED"}


@case
def home_without_delivers():
    return mutate("ROADMAP.md", "**Delivers** C-01, C-02; F-01.\n", ""), \
        {"REL_NO_FIELD", "FDN_HOME_MISMATCH", "CAP_UNPLACED"}


# ---------------------------------------------------------------- release column

REQ_WITH_RELEASE = """# Requirements

## Functional
| Id | Requirement | Acceptance criterion | Source | Release |
|---|---|---|---|---|
| RQ-01 | See the current state of a scanner | A tile changes within 5s | concept note | 1 |
| RQ-02 | Record a stop reason | One reason from a fixed list | concept note | 1 |
| RQ-03 | Produce the weekly report | Matches the shift records | plant manager | not scheduled |
| RQ-04 | Track supplier quality | A defect reaches the queue | quality engineer | 1 |

## Non-functional
| Id | Target | Value |
|---|---|---|
| N-01 | Signal freshness | 5s at p95 |

## Capability map
| Id | Capability | Makes possible | Requirements |
|---|---|---|---|
| C-01 | Status board | One screen that reflects the line | |
| C-02 | Stop capture | Stops attributed | |
| C-03 | Weekly report | The meeting runs from data | |
"""


@case
def release_column_places():
    files = base()
    files["REQUIREMENTS.md"] = REQ_WITH_RELEASE
    return files, set()


@case
def release_column_bad_release():
    files = base()
    files["REQUIREMENTS.md"] = REQ_WITH_RELEASE.replace(
        "| concept note | 1 |", "| concept note | 9 |", 1)
    return files, {"REQ_UNPLACED"}


@case
def release_column_beats_capability():
    files = base()
    files["REQUIREMENTS.md"] = REQ_WITH_RELEASE.replace(
        "| C-01 | Status board | One screen that reflects the line | |",
        "| C-01 | Status board | One screen that reflects the line | RQ-01 |")
    files["ROADMAP.md"] = files["ROADMAP.md"].replace(
        "**Delivers** C-03.", "**Delivers** C-03, C-01.")
    return files, set()


@case
def no_release_column_places_nothing():
    files = base()
    files["REQUIREMENTS.md"] = REQUIREMENTS.replace(" | Release |", "").replace(" | 1 |", " |").replace(" | 2 |", " |").replace(" |  |", " |")
    return files, {"REQ_UNPLACED"}


def main():
    failures = 0
    for fn in CASES:
        try:
            files, expected = fn()
            got, findings = run(files)
            if got == expected:
                print(f"ok   {fn.__name__}")
                continue
            failures += 1
            detail = []
            if expected - got:
                detail.append(f"missing {sorted(expected - got)}")
            if got - expected:
                detail.append(f"unexpected {sorted(got - expected)}")
            print(f"FAIL {fn.__name__}  {'; '.join(detail)}")
            for f in findings:
                if f.code in (expected - got):
                    print(f"         {f}")
        except Exception:
            failures += 1
            print(f"FAIL {fn.__name__}  raised")
            traceback.print_exc()
    print()
    print(f"{len(CASES) - failures} of {len(CASES)} passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
