#!/usr/bin/env python3
"""
scan_comments.py

Extracts comments from source files under a given path, for common
languages, and prints them as JSON lines: {file, line, text}.

This is intentionally simple (regex/line-based, not a real parser) --
it's a net to narrow down what a human/agent should read, not a
source of truth. False positives/negatives on edge cases (comment
markers inside strings, nested block comments, etc.) are expected.

Usage:
    python scan_comments.py <path> [--ext .py,.js,.ts,.go,.java,.c,.cpp,.cs,.rs]

If --ext is omitted, a default set of common extensions is used.
"""
import argparse
import json
import os
import re
import sys

# (line_comment_prefixes, block_comment_pairs) per extension
LANG_RULES = {
    ".py":   (["#"], []),
    ".rb":   (["#"], [("=begin", "=end")]),
    ".sh":   (["#"], []),
    ".js":   (["//"], [("/*", "*/")]),
    ".jsx":  (["//"], [("/*", "*/")]),
    ".ts":   (["//"], [("/*", "*/")]),
    ".tsx":  (["//"], [("/*", "*/")]),
    ".go":   (["//"], [("/*", "*/")]),
    ".java": (["//"], [("/*", "*/")]),
    ".c":    (["//"], [("/*", "*/")]),
    ".h":    (["//"], [("/*", "*/")]),
    ".cpp":  (["//"], [("/*", "*/")]),
    ".hpp":  (["//"], [("/*", "*/")]),
    ".cs":   (["//"], [("/*", "*/")]),
    ".rs":   (["//"], [("/*", "*/")]),
    ".php":  (["//", "#"], [("/*", "*/")]),
    ".swift":(["//"], [("/*", "*/")]),
    ".kt":   (["//"], [("/*", "*/")]),
}

DEFAULT_EXTS = list(LANG_RULES.keys())


def extract_from_file(path, ext):
    line_prefixes, block_pairs = LANG_RULES[ext]
    results = []
    try:
        with open(path, "r", errors="ignore") as f:
            lines = f.readlines()
    except OSError:
        return results

    in_block = None  # holds closing marker while inside a block comment
    for i, raw_line in enumerate(lines, start=1):
        line = raw_line.rstrip("\n")

        if in_block:
            end_idx = line.find(in_block)
            if end_idx == -1:
                results.append((i, line.strip()))
                continue
            else:
                results.append((i, line[:end_idx].strip()))
                line = line[end_idx + len(in_block):]
                in_block = None

        # naive: skip lines that look like they're inside a string literal
        # (best-effort only, not a real tokenizer)
        stripped = line.strip()

        for start, end in block_pairs:
            idx = line.find(start)
            if idx != -1:
                end_idx = line.find(end, idx + len(start))
                if end_idx != -1:
                    results.append((i, line[idx + len(start):end_idx].strip()))
                else:
                    results.append((i, line[idx + len(start):].strip()))
                    in_block = end
                break
        else:
            for prefix in line_prefixes:
                idx = line.find(prefix)
                if idx != -1:
                    comment_text = line[idx + len(prefix):].strip()
                    if comment_text:
                        results.append((i, comment_text))
                    break

    return results


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("path", help="File or directory to scan")
    parser.add_argument(
        "--ext",
        help="Comma-separated list of extensions to include (default: common set)",
        default=None,
    )
    args = parser.parse_args()

    exts = (
        [e if e.startswith(".") else "." + e for e in args.ext.split(",")]
        if args.ext
        else DEFAULT_EXTS
    )

    targets = []
    if os.path.isfile(args.path):
        targets.append(args.path)
    else:
        for root, dirs, files in os.walk(args.path):
            dirs[:] = [d for d in dirs if d not in (".git", "node_modules", "vendor", "dist", "build")]
            for fname in files:
                if os.path.splitext(fname)[1] in exts:
                    targets.append(os.path.join(root, fname))

    for fpath in targets:
        ext = os.path.splitext(fpath)[1]
        if ext not in LANG_RULES:
            continue
        for line_no, text in extract_from_file(fpath, ext):
            print(json.dumps({"file": fpath, "line": line_no, "text": text}))


if __name__ == "__main__":
    main()
