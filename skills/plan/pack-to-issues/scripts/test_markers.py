#!/usr/bin/env python3
"""Tests for markers.py.

Run with python3 test_markers.py from this folder or from the repo root
with the full path. Prints a pass count and exits nonzero on failure.
"""

import json
import subprocess
import sys
import tempfile
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from markers import evaluate_adoption, parse_markers, provenance_of, same_pack  # noqa: E402

CASES = []


def case(fn):
    CASES.append(fn)
    return fn


def one(text):
    markers, errors = parse_markers(text)
    assert not errors, errors
    assert len(markers) == 1, markers
    return markers[0]


def bad(text):
    markers, errors = parse_markers(text)
    assert markers == [], markers
    assert errors, "expected at least one error"
    assert "line 1" in errors[0], errors
    return errors


# ---------------------------------------------------------------- parse pass

@case
def pack_epic_parses():
    m = one("pack-epic: invoice-payments@v1.0\n")
    assert m == {
        "line": 1, "kind": "pack-epic", "slug": "invoice-payments",
        "version": "v1.0", "target": None, "roadmap": None, "release": None,
    }, m


@case
def pack_parses():
    m = one("notes before\npack: invoice-payments@v1.0 WP-2.1\n")
    assert m["line"] == 2, m
    assert m["kind"] == "pack", m
    assert m["target"] == "WP-2.1", m
    assert m["roadmap"] is None and m["release"] is None, m


@case
def pack_proof_parses():
    m = one("pack-proof: invoice-payments@v2 P3\n")
    assert m["kind"] == "pack-proof", m
    assert m["target"] == "P3", m
    assert m["slug"] == "invoice-payments" and m["version"] == "v2", m


@case
def text_without_markers():
    assert parse_markers("plain text\nno markers here\n") == ([], [])


@case
def roadmap_and_release_tokens():
    m = one("pack: invoice-payments@v1.0 WP-1 roadmap:payload release:REL-2\n")
    assert m["roadmap"] == "payload", m
    assert m["release"] == "REL-2", m


@case
def roadmap_and_release_tokens_reversed():
    m = one("pack-proof: invoice-payments@v1.0 P1 release:REL-1 roadmap:payload\n")
    assert m["roadmap"] == "payload", m
    assert m["release"] == "REL-1", m


# ---------------------------------------------------------------- parse fail

@case
def pack_epic_with_target_fails():
    bad("pack-epic: invoice-payments@v1.0 WP-1\n")


@case
def pack_without_target_fails():
    bad("pack: invoice-payments@v1.0\n")


@case
def pack_with_bad_target_fails():
    bad("pack: invoice-payments@v1.0 WP1\n")
    bad("pack: invoice-payments@v1.0 WP-\n")


@case
def pack_proof_without_target_fails():
    bad("pack-proof: invoice-payments@v1.0\n")


@case
def pack_proof_with_bad_target_fails():
    bad("pack-proof: invoice-payments@v1.0 P0\n")
    bad("pack-proof: invoice-payments@v1.0 WP-1\n")


@case
def missing_version_fails():
    errors = bad("pack: invoice-payments WP-1\n")
    assert "@version" in errors[0] or "@" in errors[0], errors
    bad("pack-epic: invoice-payments\n")


@case
def malformed_marker_fails():
    bad("pack: @ WP-1\n")
    bad("pack: not a marker line at all\n")


@case
def unknown_token_fails():
    bad("pack: invoice-payments@v1.0 WP-1 mystery:thing\n")
    bad("pack: invoice-payments@v1.0 WP-1 extra\n")


@case
def bad_release_token_fails():
    bad("pack: invoice-payments@v1.0 WP-1 release:2\n")


# ---------------------------------------------------------------- provenance

@case
def provenance_each_kind():
    epic = one("pack-epic: invoice-payments@v1.0\n")
    story = one("pack: invoice-payments@v1.0 WP-2.1\n")
    proof = one("pack-proof: invoice-payments@v1.0 P2\n")
    assert provenance_of(epic) == "invoice-payments@v1.0"
    assert provenance_of(story) == "invoice-payments@v1.0#WP-2.1"
    assert provenance_of(proof) == "invoice-payments@v1.0#P2"


@case
def same_pack_true_and_false():
    a = one("pack: invoice-payments@v1.0 WP-1\n")
    b = one("pack-proof: invoice-payments@v1.0 P1\n")
    c = one("pack: invoice-payments@v2.0 WP-1\n")
    d = one("pack: other-slug@v1.0 WP-1\n")
    assert same_pack(a, b) is True
    assert same_pack(a, c) is False
    assert same_pack(a, d) is False


# ---------------------------------------------------------------- adoption

PARENT = "Labels: kind:epic\npack-epic: invoice-payments@v1.0\n"
SOURCE = "pack: invoice-payments@v1.0 WP-1\n"


@case
def adoption_all_true():
    result = evaluate_adoption(PARENT, SOURCE)
    assert result["conditions"] == {
        "parent_kind_epic_no_queue_label": True,
        "parent_has_pack_epic_marker": True,
        "source_has_pack_marker": True,
    }, result
    assert result["condition_count"] == 3, result
    assert result["adoption"] is True, result
    assert result["errors"] == [], result


@case
def adoption_fails_without_epic_kind():
    result = evaluate_adoption(PARENT, SOURCE, parent_kind="story")
    assert result["conditions"]["parent_kind_epic_no_queue_label"] is False, result
    assert result["condition_count"] == 3, result
    assert result["adoption"] is False, result


@case
def adoption_fails_with_queue_label():
    result = evaluate_adoption(PARENT, SOURCE, queue_labels=("human:triage",))
    assert result["conditions"]["parent_kind_epic_no_queue_label"] is False, result
    assert result["adoption"] is False, result


@case
def adoption_fails_without_parent_marker():
    parent = "Labels: kind:epic\nno marker here\n"
    result = evaluate_adoption(parent, SOURCE)
    assert result["conditions"]["parent_has_pack_epic_marker"] is False, result
    assert result["adoption"] is False, result


@case
def adoption_fails_without_source_marker():
    result = evaluate_adoption(PARENT, "no marker here\n")
    assert result["conditions"]["source_has_pack_marker"] is False, result
    assert result["adoption"] is False, result


@case
def malformed_marker_satisfies_no_condition():
    parent = "Labels: kind:epic\npack-epic: invoice-payments WP-1\n"
    result = evaluate_adoption(parent, SOURCE)
    assert result["conditions"]["parent_has_pack_epic_marker"] is False, result
    assert result["adoption"] is False, result
    assert result["errors"], result


# ---------------------------------------------------------------- CLI

@case
def cli_help_exits_zero():
    here = Path(__file__).resolve().parent
    done = subprocess.run(
        [sys.executable, str(here / "markers.py"), "--help"],
        capture_output=True, text=True, check=False,
    )
    assert done.returncode == 0, (done.returncode, done.stderr)


@case
def cli_file_and_missing_file():
    here = Path(__file__).resolve().parent
    with tempfile.TemporaryDirectory() as tmp:
        good = Path(tmp) / "ticket.md"
        good.write_text("pack: invoice-payments@v1.0 WP-1\n", encoding="utf-8")
        done = subprocess.run(
            [sys.executable, str(here / "markers.py"), str(good)],
            capture_output=True, text=True, check=False,
        )
        assert done.returncode == 0, (done.returncode, done.stderr)
        payload = json.loads(done.stdout)
        assert payload["errors"] == [], payload
        assert payload["markers"][0]["target"] == "WP-1", payload
        missing = subprocess.run(
            [sys.executable, str(here / "markers.py"), str(Path(tmp) / "absent.md")],
            capture_output=True, text=True, check=False,
        )
        assert missing.returncode == 2, (missing.returncode, missing.stdout)
        assert missing.stderr.strip(), "expected an error line on stderr"


def main():
    failures = 0
    for fn in CASES:
        try:
            fn()
            print(f"ok   {fn.__name__}")
        except Exception:
            failures += 1
            print(f"FAIL {fn.__name__}")
            traceback.print_exc()
    print()
    print(f"{len(CASES) - failures} of {len(CASES)} passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
