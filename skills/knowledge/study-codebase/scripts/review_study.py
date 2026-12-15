#!/usr/bin/env python3
"""review_study.py — static QA gate for a finished <study-dir>/study.html.

Usage:
  python3 scripts/review_study.py <study-dir>/study.html \
      [--md <study-dir>/study.md] [--repo-root /abs/path] [--no-mirror] [--json]

Exits 0 (pass) or 1 (fail). Prints a per-check PASS/FAIL/WARN report. Run this
before reporting a study doc as done; fix everything it flags and re-run. It
is the skill's self-review gate — the doc is not finished until it passes.

Catches the failure modes that leave a diagram unrendered in the page:
  - empty `.mermaid` source inside a `.diagram` wrapper (renders nothing)
  - a source whose first line isn't a recognized mermaid diagram type keyword
    (so mermaid.render would reject it and the page falls back to raw text)
  - the template's placeholder diagram left unchanged
  - a `.diagram` missing its `.diagram-cites` text file/line list (or a list
    with no citation chips) — every diagram needs the text fallback beneath it
Also gates: leftover template placeholder tokens, malformed citation chips,
invented/out-of-range citation paths (only when the repo root is known), and
study.md mirror freshness (re-generates it and diffs).

The page renders the full mermaid engine, so any valid mermaid source renders;
the browser render check in SKILL.md Phase 8 is the authoritative pass/fail.
This script only catches the cheap, deterministic failures.

Requires: python3 (stdlib only).
"""

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile

MIRROR_SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "build_mirror.py")

# Diagram type keywords the mermaid engine recognizes as a first line.
KNOWN_MERMAID_TYPES = (
    "graph", "flowchart", "sequenceDiagram", "classDiagram", "stateDiagram",
    "stateDiagram-v2", "erDiagram", "gantt", "pie", "journey", "mindmap",
    "gitGraph", "quadrantChart", "requirementDiagram", "block-beta",
    "timeline", "sankey-beta", "zenuml", "architecture-beta",
)
_TYPE_RE = re.compile(
    r"^\s*(?:" + "|".join(re.escape(t) for t in KNOWN_MERMAID_TYPES) + r")(?:[- \t]|\s*$)",
    re.I,
)

# Distinctive template strings that must never survive into a finished doc.
TEMPLATE_LEFTOVERS = [
    "<!-- CITE:",
    "<!-- DOC_TITLE -->",
    "<!-- SIDEBAR_TITLE -->",
    "<!-- SIDEBAR_SUBTITLE -->",
    "<!-- what the project",
    "<!-- tech stack, entry",
    "<!-- the shape of the system",
    "<!-- one line: what flows",
    "<!-- domain vocabulary",
    "<!-- key rules, important functions",
    "<!-- annotated per-module",
    "[flow name]",
    "relpath/to/",
    "path/to/file.ext",
    '"validates, hashes pw, creates row"',
    "A[Client] --> B[API Layer]",
    "B[API Layer] --> C[Core Logic]",
    "C[Core Logic] --> D[(Database)]",
    "<!-- term -->",
    "<!-- definition -->",
    "<!-- rule -->",
    "<!-- edge cases -->",
    "<!-- surprising behavior",
    "<!-- STUDY_VERSION -->",
    "<!-- STUDY_COMMIT -->",
]

P_PLACEHOLDER_PARA = re.compile(r"<p>\s*\.\.\.\s*</p>")

ATTR_RE = re.compile(r'(\w[\w-]*)="([^"]*)"')
CITE_RE = re.compile(r'<a class="cite"([^>]*)>')
CITE_ATTRS = ("data-relpath", "data-line", "data-label")


def diagram_blocks(html):
    """Yield each `<div class="diagram">` block, div-balanced (handles nesting)."""
    pos = 0
    while True:
        start = html.find('<div class="diagram"', pos)
        if start < 0:
            return
        depth = 0
        i = start
        while True:
            o = html.find("<div", i)
            c = html.find("</div>", i)
            if c < 0:
                break
            if o != -1 and o < c:
                depth += 1
                i = o + 4
            else:
                depth -= 1
                i = c + 6
                if depth == 0:
                    break
        yield html[start:i]
        pos = i


def mermaid_type(source):
    """Return the recognized mermaid diagram type keyword, or None if the
    first meaningful line isn't a known mermaid type."""
    for line in source.splitlines():
        line = line.strip()
        if not line or line.startswith("%%"):
            continue
        m = _TYPE_RE.match(line)
        if m:
            return m.group(0).strip()
        return None
    return None


def strip_script_style(html):
    return re.sub(r"<(script|style)\b.*?</\1>", "", html, flags=re.S | re.I)


def check_template_leftovers(html):
    issues = []
    for token in TEMPLATE_LEFTOVERS:
        if token in html:
            issues.append(f'leftover template token found: {token!r}')
    for m in P_PLACEHOLDER_PARA.finditer(html):
        issues.append(f"placeholder paragraph at offset {m.start()} (\"<p>...</p>\")")
    return issues


def check_diagrams(html):
    """Every diagram must have a non-empty, recognized, non-placeholder mermaid."""
    issues = []
    seen_ids = {}
    blocks = list(diagram_blocks(html))
    if not blocks:
        issues.append("no .diagram blocks found — at least one architecture diagram is expected")
    for idx, block in enumerate(blocks):
        tag_m = re.search(r'<div class="diagram"\s*([^>]*)>', block)
        attrs = dict(ATTR_RE.findall(tag_m.group(1))) if tag_m else {}
        did = attrs.get("data-diagram-id", "")
        label = f'diagram "{did}"' if did else f"diagram #{idx} (missing data-diagram-id)"

        if not did:
            issues.append(f"{label}: missing data-diagram-id (needed to identify the diagram)")
        elif did in seen_ids:
            issues.append(f'diagram "{did}": duplicate data-diagram-id (must be unique)')
        else:
            seen_ids[did] = idx

        if '<div class="diagram-canvas"></div>' not in block:
            issues.append(f"{label}: missing empty .diagram-canvas div (the renderer mounts the SVG into it)")

        mm = re.search(r'<div class="mermaid">(.*?)</div>', block, re.S)
        if not mm:
            issues.append(f"{label}: missing .mermaid source div")
            continue
        source = mm.group(1).strip()
        if not source:
            issues.append(f"{label}: EMPTY mermaid source → nothing renders. "
                          "Write a real diagram here.")
            continue

        if "A[Client] --> B[API Layer]" in source or "B[API Layer] --> C[Core Logic]" in source:
            issues.append(f"{label}: template placeholder diagram left unchanged — replace it "
                          "with this repo's real architecture")
            continue

        if mermaid_type(source) is None:
            issues.append(f"{label}: first line is not a recognized mermaid diagram type "
                          "(graph/flowchart, sequenceDiagram, classDiagram, stateDiagram, "
                          "erDiagram, gantt, pie, journey, mindmap, gitGraph, ...) — the page's "
                          "mermaid renderer would reject it and fall back to raw source. Fix the "
                          "first line.")
            continue

        # mermaid parses the rest — any syntax error surfaces in the Phase 8 browser
        # render check (the page falls back to raw source); nothing more to gate here.

        # Every diagram must carry a text file/line list beneath it: readable without
        # the SVG, and each entry is a cite chip that becomes a vscode:// link.
        cites_start = block.find('<div class="diagram-cites">')
        if cites_start < 0:
            issues.append(f"{label}: missing .diagram-cites block — every diagram needs a "
                          "text file/line list beneath the canvas "
                          "(see references/section-templates.md)")
        elif not CITE_RE.search(block[cites_start:]):
            issues.append(f"{label}: .diagram-cites has no citation chips — map each node "
                          "to a file:line chip so the list links into the code")
    return issues


def check_citations(html, repo_root):
    issues = []
    html = strip_script_style(html)  # the template's JS comments mention <a class="cite">
    chips = CITE_RE.findall(html)
    if not chips:
        issues.append("no <a class=\"cite\"> chips found — every code claim should be cited")
    line_counts = {}
    for tag in chips:
        attrs = dict(ATTR_RE.findall(tag))
        missing = [a for a in CITE_ATTRS if not attrs.get(a)]
        if missing:
            issues.append(f"cite chip missing {', '.join(missing)}: <a class=\"cite\"{tag}>")
            continue
        rel = attrs["data-relpath"]
        line = attrs["data-line"]
        if not re.match(r"^\d+$", line) or int(line) < 1:
            issues.append(f"cite {rel}: data-line {line!r} is not a positive integer")
            continue
        if rel.startswith("/"):
            issues.append(f"cite {rel}: data-relpath must be relative to the repo root, not absolute")
            continue
        if not repo_root:
            continue
        path = os.path.join(repo_root, rel)
        if not os.path.exists(path):
            issues.append(f"cite {rel}:{line} → no such file at {path} (invented path?)")
            continue
        if rel not in line_counts:
            try:
                with open(path, "r", encoding="utf-8", errors="replace") as fh:
                    line_counts[rel] = sum(1 for _ in fh)
            except OSError:
                line_counts[rel] = None
        total = line_counts.get(rel)
        if total is not None and int(line) > total:
            issues.append(f"cite {rel}:{line} → file has only {total} lines (out of range)")
    return issues


def extract_details(text):
    """Yield each balanced `<details ...>...</details>` block from text."""
    pos = 0
    while True:
        start = text.find("<details", pos)
        if start < 0:
            return
        depth = 0
        i = start
        while True:
            o = text.find("<details", i)
            c = text.find("</details>", i)
            if c < 0:
                break
            if o != -1 and o < c:
                depth += 1
                i = o + len("<details")
            else:
                depth -= 1
                i = c + len("</details>")
                if depth == 0:
                    break
        yield text[start:i]
        pos = i


def check_classes_and_anchors(html):
    """The Classes section's linking contract: unique ids, every #anchor
    resolving to a real element, and each per-type block being complete.

    Broken anchors are the same class of failure as an invented citation path —
    the reader clicks a jump and nothing happens. Duplicate ids are worse: a
    link silently lands on the wrong type.
    """
    issues = []
    content = re.sub(r"<!--.*?-->", "", strip_script_style(html), flags=re.S)

    ids = re.findall(r'(?<![\w-])id="([^"]+)"', content)
    seen = {}
    for i in ids:
        if i in seen:
            issues.append(f'duplicate id "{i}" — ids must be unique (class/struct '
                          "blocks share the anchor namespace; disambiguate with the module path)")
        else:
            seen[i] = True

    for a in re.findall(r'href="#([^"]+)"', content):
        if a not in seen:
            issues.append(f'anchor href="#{a}" → no element with that id (broken jump link)')

    m = re.search(r'<section\b[^>]*\bid="classes-index"[^>]*>', content)
    if not m:
        return issues
    end = content.find("</section>", m.end())
    if end < 0:
        issues.append('Classes section (#classes-index) has no closing </section>')
        return issues
    sec = content[m.end():end]
    blocks = list(extract_details(sec))
    if not blocks:
        issues.append('Classes section (#classes-index) has no <details class="doc-block"> '
                      "per-type blocks — see references/section-templates.md")
    for blk in blocks:
        tm = re.search(r"<details\b([^>]*)>", blk)
        attrs = dict(ATTR_RE.findall(tm.group(1))) if tm else {}
        bid = attrs.get("id", "")
        label = f'class block "{bid}"' if bid else "class block (missing id)"
        if not bid:
            issues.append(f"{label}: missing id — every class/struct block needs "
                          'id="class-<slug>" or id="struct-<slug>"')
        elif not (bid.startswith("class-") or bid.startswith("struct-")):
            issues.append(f'class block id "{bid}": must start with "class-" or "struct-" '
                          "(the other sections link to exactly these anchors)")
        if "<summary" not in blk:
            issues.append(f"{label}: missing <summary> (drives the ### heading and the "
                          "sidebar sub-TOC)")
        if not CITE_RE.search(blk):
            issues.append(f"{label}: no citation chips — every method should carry a file:line")
    return issues


def check_notes(html):
    """The Notes and Ask AI panel ships in the template and must survive authoring.

    Notes are browser-side review data; Ask AI copies a prompt for AI chat.
    Stripping the panel removes the reader's way to question the study, so the
    gate fails when it is missing. The study identity metas key saved notes to
    the right study version; leftover tokens are caught by the template check.
    """
    issues = []
    for token in ('id="review-panel"', 'id="review-add"', 'id="review-prompt"',
                   'id="review-prompt-text"', 'id="review-count"', 'Ask AI'):
        if token not in html:
            issues.append(f"notes/Ask AI panel missing {token} — keep the template's "
                          "Notes and Ask AI markup and script intact")
    if 'name="study-source"' not in html:
        issues.append('missing <meta name="study-source"> — the panel keys saved notes to the study file')
    return issues


def check_answers(html, study_dir):
    """Validate linked answer pages. Returns one message per problem, or []."""
    issues = []
    answers_dir = os.path.join(study_dir, "answers")

    def strip_comments(text):
        return re.sub(r"<!--.*?-->", "", text, flags=re.S)

    main_m = re.search(r'<main\b[^>]*\bid="content"[^>]*>', html)
    if main_m:
        end = html.find("</main>", main_m.end())
        main_html = html[main_m.end():end] if end != -1 else html[main_m.end():]
    else:
        main_html = ""
    main_html = strip_comments(main_html)

    link_re = re.compile(r'<a\b[^>]*class="[^"]*\banswer-link\b[^"]*"[^>]*>', re.I)
    href_re = re.compile(r'\bhref="([^"]*)"')
    linked_targets = set()
    linked = []
    for tag in link_re.findall(main_html):
        hm = href_re.search(tag)
        if not hm:
            continue
        href = hm.group(1)
        target = os.path.normpath(os.path.join(study_dir, href))
        linked_targets.add(target)
        linked.append((href, target))

    study_ids = set(re.findall(r'\bid="([^"]+)"', strip_comments(html)))
    reported_missing = set()
    reported_leftover = set()
    reported_unstyled = set()
    reported_no_back = set()
    for href, target in linked:
        if not os.path.isfile(target):
            if target not in reported_missing:
                issues.append(f"answer link target missing: {href}")
                reported_missing.add(target)
            continue
        try:
            with open(target, "r", encoding="utf-8") as fh:
                ahtml = fh.read()
        except OSError:
            if target not in reported_missing:
                issues.append(f"answer link target unreadable: {href}")
                reported_missing.add(target)
            continue
        if "ANSWER_" in ahtml and target not in reported_leftover:
            issues.append(f"answer page has leftover ANSWER_ token: {href}")
            reported_leftover.add(target)
        ahtml_scan = strip_comments(ahtml)
        has_style = (
            re.search(r'<style\b[^>]*>.+?</style>', ahtml_scan, re.S | re.I)
            or re.search(r'<link\b[^>]*\brel="stylesheet"', ahtml_scan, re.I)
        )
        if not has_style and target not in reported_unstyled:
            issues.append(f"answer page has no stylesheet: {href}")
            reported_unstyled.add(target)
        backs = re.findall(r'href="\.\./study\.html#([^"]+)"', ahtml_scan)
        if not backs:
            if target not in reported_no_back:
                issues.append(f"answer page missing back-link to ../study.html#<id>: {href}")
                reported_no_back.add(target)
        else:
            for bid in backs:
                if bid not in study_ids:
                    issues.append(f"answer back-link id not found in study: {href} -> #{bid}")

    try:
        for name in sorted(os.listdir(answers_dir)):
            if not name.endswith(".html"):
                continue
            path = os.path.normpath(os.path.join(answers_dir, name))
            if path not in linked_targets:
                issues.append(f"orphaned answer page (no inbound link): answers/{name}")
    except OSError:
        pass
    return issues


def check_mirror(html_path, md_path):
    if not os.path.exists(md_path):
        return [f"study.md mirror not found at {md_path} — run "
                "python3 scripts/build_mirror.py <study-dir>/study.html"]
    fd, tmp = tempfile.mkstemp(suffix=".md")
    os.close(fd)
    try:
        res = subprocess.run(
            [sys.executable, MIRROR_SCRIPT, html_path, tmp],
            capture_output=True, text=True,
        )
        if res.returncode != 0:
            return [f"build_mirror.py failed: {res.stderr.strip()[:200]}"]
        with open(tmp, encoding="utf-8") as fh:
            regen = fh.read()
        with open(md_path, encoding="utf-8") as fh:
            existing = fh.read()
        if regen == existing:
            return []
        for i, (a, b) in enumerate(zip(regen.splitlines(), existing.splitlines())):
            if a != b:
                return [f"study.md is STALE (differs at line {i + 1}) — re-run "
                        "python3 scripts/build_mirror.py <study-dir>/study.html after editing the HTML"]
        return [f"study.md is STALE (line count {len(existing.splitlines())} != "
                f"{len(regen.splitlines())}) — re-run build_mirror.py"]
    finally:
        try:
            os.unlink(tmp)
        except OSError:
            pass


def resolve_repo_root(args, html_path):
    if args.repo_root:
        return os.path.abspath(args.repo_root)
    state = os.path.join(os.path.dirname(html_path), ".state.json")
    if os.path.exists(state):
        try:
            with open(state, encoding="utf-8") as fh:
                return json.load(fh).get("repo")
        except (OSError, ValueError):
            pass
    return None


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("html", help="path to study.html")
    ap.add_argument("--md", help="path to study.md (default: sibling of study.html)")
    ap.add_argument("--repo-root", help="absolute repo root (default: from <study-dir>/.state.json)")
    ap.add_argument("--no-mirror", action="store_true", help="skip the study.md freshness check")
    ap.add_argument("--json", action="store_true", help="emit a machine-readable JSON report")
    args = ap.parse_args()

    if not os.path.exists(args.html):
        print(f"error: {args.html} not found", file=sys.stderr)
        sys.exit(2)

    with open(args.html, encoding="utf-8") as fh:
        html = fh.read()

    content = strip_script_style(html)
    repo_root = resolve_repo_root(args, args.html)
    checks = [
        ("template tokens", check_template_leftovers(content)),
        ("diagrams (mermaid render)", check_diagrams(content)),
        ("citations", check_citations(content, repo_root)),
        ("classes & anchors", check_classes_and_anchors(html)),
        ("notes & Ask AI", check_notes(html)),
    ]
    study_dir = os.path.dirname(os.path.abspath(args.html))
    if os.path.isdir(os.path.join(study_dir, "answers")):
        checks.append(("answers", check_answers(html, study_dir)))
    if not args.no_mirror:
        md_path = args.md or os.path.join(os.path.dirname(args.html), "study.md")
        checks.append(("mirror freshness", check_mirror(args.html, md_path)))

    # Last-Updated marker (informational only).
    if not re.search(r"Last Updated:\s*\d{4}-\d{2}-\d{2}", html):
        checks.append(("meta", ['no "*Last Updated: YYYY-MM-DD*" line in the Overview lead']))
    if 'value="<!-- REPO_ROOT_DEFAULT -->"' in content:
        checks.append(("meta", ["REPO_ROOT_DEFAULT token still in the sidebar input — preset the "
                                "absolute repo root or clear the value"]))

    if args.json:
        report = {
            "passed": all(not msgs for _, msgs in checks),
            "html": args.html,
            "repo_root": repo_root,
            "checks": [
                {"name": name, "status": "fail" if msgs else "pass", "messages": msgs}
                for name, msgs in checks
            ],
        }
        print(json.dumps(report, indent=2))
        sys.exit(0 if report["passed"] else 1)

    fails = 0
    warns = 0
    print(f"review_study.py — {args.html}")
    if repo_root:
        print(f"  repo root: {repo_root} (citation file/line checks active)")
    else:
        print("  repo root: unknown (citation existence/range checks skipped)")
    for name, msgs in checks:
        if not msgs:
            print(f"  [PASS] {name}")
        else:
            for msg in msgs:
                if "Last Updated" in msg or "REPO_ROOT_DEFAULT" in msg:
                    warns += 1
                    print(f"  [WARN] {name}: {msg}")
                else:
                    fails += 1
                    print(f"  [FAIL] {name}: {msg}")
    print(f"\n{fails} failing check(s), {warns} warning(s) — "
          + ("docs NOT ready; fix and re-run." if fails else "docs ready to report."))
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
