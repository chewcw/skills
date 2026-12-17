#!/usr/bin/env python3
"""
STE linter: counts hard findings (semicolons and sentences over 25 words).
Usage: python3 ste_lint.py <file_path>
"""
import json
import re
import sys
from pathlib import Path


def count_hard_findings(text: str) -> int:
    """Count semicolons and sentences over 25 words."""
    hard = 0
    # Count semicolons
    hard += text.count(';')
    # Count sentences over 25 words
    # Split on sentence endings: . ! ?
    sentences = re.split(r'[.!?]', text)
    for sentence in sentences:
        words = sentence.strip().split()
        if len(words) > 25:
            hard += 1
    return hard


def count_words(text: str) -> int:
    """Count total words in text."""
    return len(text.split())


def main():
    if len(sys.argv) != 2:
        print("Usage: python3 ste_lint.py <file_path>", file=sys.stderr)
        sys.exit(2)

    file_path = sys.argv[1]
    repo_root = Path(__file__).parent.parent.parent.parent.parent.parent
    rel_path = Path(file_path).resolve().relative_to(repo_root.resolve())

    # Read baseline
    baseline_path = Path(__file__).parent / "ste_baseline.json"
    baseline = {}
    if baseline_path.exists():
        with open(baseline_path) as f:
            baseline = json.load(f)

    baseline_value = baseline.get(str(rel_path), 0)

    # Read target file
    try:
        with open(file_path) as f:
            text = f.read()
    except FileNotFoundError:
        print(f"File not found: {file_path}", file=sys.stderr)
        sys.exit(2)

    hard = count_hard_findings(text)
    words = count_words(text)

    print(f"{hard} violations ({hard} hard, baseline {baseline_value}), {words} words")

    if hard > baseline_value:
        sys.exit(1)
    sys.exit(0)


if __name__ == "__main__":
    main()
