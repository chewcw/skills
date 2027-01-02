#!/usr/bin/env python3
# Vendored copy. Origin: the pack-to-issues skill scripts/markers.py.
# Keep both copies in sync.
"""Parse and check pack marker comments.

Marker forms:

    pack-epic: <slug>@<version>
    pack: <slug>@<version> <WP-id>
    pack-proof: <slug>@<version> <P-id>

A pack or pack-proof marker may carry trailing provenance tokens
`roadmap:<slug>` and `release:REL-<n>` in any order. A pack-epic
marker may carry the same tokens after its provenance.

Usage:

    python3 markers.py <file>

Prints JSON with markers and errors. Exits 1 when errors exist.
"""

import argparse
import json
import re
import sys
from pathlib import Path

SLUG = r"[A-Za-z0-9][A-Za-z0-9._-]*"
WP_ID = r"WP-[0-9]+(?:\.[0-9]+)*"
P_ID = r"P[1-9][0-9]*"
MARKER_START = re.compile(r"pack-epic:|pack-proof:|pack:")
PROVENANCE_RE = re.compile(rf"^(?P<slug>{SLUG})@(?P<version>{SLUG})$")
ROADMAP_RE = re.compile(rf"^roadmap:(?P<slug>{SLUG})$")
RELEASE_RE = re.compile(r"^release:REL-(?P<n>[0-9]+)$")
WP_RE = re.compile(rf"^{WP_ID}$")
P_RE = re.compile(rf"^{P_ID}$")


def _parse_tail(kind, rest, line_no):
    """Parse the text after the marker prefix. Return (marker, error)."""
    tokens = rest.split()
    if not tokens:
        return None, f"line {line_no}: {kind} marker is missing '@version' provenance"
    head = tokens[0]
    match = PROVENANCE_RE.match(head)
    if not match:
        if "@" not in head:
            return None, f"line {line_no}: {kind} marker is missing '@version' provenance"
        return None, f"line {line_no}: malformed {kind} marker '{head}'"
    slug = match.group("slug")
    version = match.group("version")
    rest_tokens = tokens[1:]
    target = None
    if kind == "pack-epic":
        if rest_tokens and not _is_provenance_token(rest_tokens[0]):
            return None, f"line {line_no}: pack-epic marker must not carry a target"
    elif kind == "pack":
        if not rest_tokens:
            return None, f"line {line_no}: pack marker is missing its WP target"
        if _is_provenance_token(rest_tokens[0]):
            return None, f"line {line_no}: pack marker is missing its WP target"
        if not WP_RE.match(rest_tokens[0]):
            return None, f"line {line_no}: pack target '{rest_tokens[0]}' is not a WP id"
        target = rest_tokens[0]
        rest_tokens = rest_tokens[1:]
    elif kind == "pack-proof":
        if not rest_tokens:
            return None, f"line {line_no}: pack-proof marker is missing its P target"
        if _is_provenance_token(rest_tokens[0]):
            return None, f"line {line_no}: pack-proof marker is missing its P target"
        if not P_RE.match(rest_tokens[0]):
            return None, f"line {line_no}: pack-proof target '{rest_tokens[0]}' is not a P id"
        target = rest_tokens[0]
        rest_tokens = rest_tokens[1:]
    roadmap = None
    release = None
    for token in rest_tokens:
        road = ROADMAP_RE.match(token)
        if road:
            if roadmap is not None:
                return None, f"line {line_no}: duplicate roadmap token '{token}'"
            roadmap = road.group("slug")
            continue
        rel = RELEASE_RE.match(token)
        if rel:
            if release is not None:
                return None, f"line {line_no}: duplicate release token '{token}'"
            release = "REL-" + rel.group("n")
            continue
        return None, f"line {line_no}: malformed {kind} marker has unknown token '{token}'"
    marker = {
        "line": line_no,
        "kind": kind,
        "slug": slug,
        "version": version,
        "target": target,
        "roadmap": roadmap,
        "release": release,
    }
    return marker, None


def _is_provenance_token(token):
    return token.startswith("roadmap:") or token.startswith("release:")


def parse_markers(text):
    """Return (markers, errors) for all pack markers found in text."""
    markers = []
    errors = []
    for line_no, line in enumerate(text.splitlines(), start=1):
        for start in MARKER_START.finditer(line):
            prefix = start.group(0)
            kind = prefix[:-1]
            marker, error = _parse_tail(kind, line[start.end():], line_no)
            if error:
                errors.append(error)
            else:
                markers.append(marker)
            break
    return markers, errors


def provenance_of(marker):
    """Return the binding string for one parsed marker."""
    base = f"{marker['slug']}@{marker['version']}"
    if marker.get("target"):
        return f"{base}#{marker['target']}"
    return base


def same_pack(marker_a, marker_b):
    """True when both markers bind the same slug and version."""
    if not marker_a or not marker_b:
        return False
    return (
        marker_a.get("slug") == marker_b.get("slug")
        and marker_a.get("version") == marker_b.get("version")
    )


def evaluate_adoption(parent_text, source_text, parent_kind=None, queue_labels=()):
    """Evaluate the three-condition parent adoption test."""
    parent_markers, parent_errors = parse_markers(parent_text)
    source_markers, source_errors = parse_markers(source_text)
    if parent_kind is None:
        effective_kind = "epic" if "kind:epic" in parent_text else None
    else:
        effective_kind = parent_kind
    conditions = {
        "parent_kind_epic_no_queue_label": effective_kind == "epic" and not queue_labels,
        "parent_has_pack_epic_marker": any(
            m["kind"] == "pack-epic" for m in parent_markers
        ),
        "source_has_pack_marker": any(
            m["kind"] == "pack" for m in source_markers
        ),
    }
    return {
        "conditions": conditions,
        "condition_count": 3,
        "adoption": all(conditions.values()),
        "errors": parent_errors + source_errors,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Parse pack marker comments in a file and print JSON."
    )
    parser.add_argument("file", help="file to scan for pack markers")
    args = parser.parse_args(argv)
    try:
        text = Path(args.file).read_text(encoding="utf-8")
    except OSError as exc:
        print(f"error: cannot read {args.file}: {exc}", file=sys.stderr)
        return 2
    markers, errors = parse_markers(text)
    print(json.dumps({"markers": markers, "errors": errors}, indent=2))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
