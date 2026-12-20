#!/usr/bin/env python3
"""
suspicious_patterns.py

Reads JSON lines from stdin (as produced by scan_comments.py, or
plain {"text": "..."} lines from a commit-message scan) and prints
only the ones that match heuristic "orphaned reference" or
"unresolvable shorthand" patterns.

These heuristics are a NET, not a verdict -- expect false positives.
Always apply the actual self-containedness test to whatever this
flags before deciding it's a real hit.

Usage:
    python scan_comments.py <path> | python suspicious_patterns.py
"""
import json
import re
import sys

PATTERNS = [
    r"\bper the plan\b",
    r"\bper the spec\b",
    r"\bper our (discussion|conversation|chat|call)\b",
    r"\bas (previously )?discussed\b",
    r"\bas discussed\b",
    r"\bas (per )?agreed\b",
    r"\bas outlined\b",
    r"\bsee (the )?(spec|plan|design doc|doc|documentation)\b",
    r"\b(this|the) session\b",
    r"\b(in|from) (our|the) (chat|conversation|thread)\b",
    r"\baccording to (the )?(plan|spec|discussion)\b",
    r"\bapproach [ab]\b",  # "approach A/B" with no definitions nearby
    r"\bticket #?\d+\b",
    r"\bJIRA[- ]?\d+\b",
    r"\bTODO: ?see\b",
    r"\bas requested\b",
    r"\bas mentioned\b",
    r"\bfinal (fix|version)\b",
    r"\bfix stuff\b",
    r"\bmisc changes\b",
    r"\bwip\b",
    r"\bper spec\b",
    r"eslint-disable",
    r"@ts-ignore",
    r"@ts-expect-error",
    r"\bIMPORTANT\b",
    r"\bdo not remove\b",
    r"\btoo risky\b",
    r"\bfine for now\b",
]

COMPILED = [re.compile(p, re.IGNORECASE) for p in PATTERNS]


def is_suspicious(text):
    for pat in COMPILED:
        if pat.search(text):
            return pat.pattern
    return None


def main():
    for raw_line in sys.stdin:
        raw_line = raw_line.strip()
        if not raw_line:
            continue
        try:
            obj = json.loads(raw_line)
        except json.JSONDecodeError:
            obj = {"text": raw_line}

        text = obj.get("text", "")
        matched = is_suspicious(text)
        if matched:
            obj["matched_pattern"] = matched
            print(json.dumps(obj))


if __name__ == "__main__":
    main()
