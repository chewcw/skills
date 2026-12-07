#!/usr/bin/env python3
"""tune.py - adjust the design tokens inside a prototype HTML file.

The file carries one marked block:

    /* tune:begin */
    :root{
      --c-accent: #1f7ae0;   /* button - fill */
      --radius-btn: 8px;     /* button - shape */
    }
    /* tune:end */

Only the text between the markers is ever rewritten. Nothing outside it is read
for editing, so markup cannot be damaged from here.

Commands
    list                          every token, grouped by component
    set <token> <value>           exact value
    shade <token> <+/-percent>    lighten or darken a colour
    alpha <token> <0-1>           set the transparency of a colour
    comp <component> <k=v> ...    set tokens of one component, e.g. radius=2 pad=10x14
    scope <selector> <k=v> ...    override tokens for one selector only
    unscope <selector>            drop one selector's overrides
    gaps                          values still hardcoded outside the block
    copy [--strict] [--style]     visible copy that talks about the build, not the product
    serve [port]                  preview, reloading the page on every change
    diff                          pending changes against the baseline
    undo                          step back one change
    reset                         back to the baseline
    finalize                      take the current values as the new baseline

Options
    --file <html>                 the prototype page (its .css beside it holds the tokens)
    --tokens <file>               the token file itself, when it cannot be found beside the page

The baseline is the file as it was at the first change. It lives
beside the token file (.tune-baseline.css or .tune-baseline.html), the change
log in .tune-history.json next to it.

`copy` reads the words a person sees: text nodes, aria-label, alt, title, and
CSS `content:` strings. A failing line is a phrase that cannot be real product
copy - it describes the prototype, addresses the builder, or is markdown pasted
as text. Mark the element data-copy when the words really belong in the product.
A line under review is a judgement call, printed for you to decide, and it does
not fail the run unless --strict is passed. --style adds prose tells (em dash,
AI vocabulary) to the review list. Assumed lines from BRIEF.md are checked too:
a line that shows up verbatim on screen is a failure.
"""

import contextlib
import hashlib
import http.server
import json
import os
import re
import shutil
import socketserver
import sys
import threading
import time
from html.parser import HTMLParser

BEGIN = "/* tune:begin */"
END = "/* tune:end */"
BLOCK_RE = re.compile(re.escape(BEGIN) + r"(.*?)" + re.escape(END), re.S)
TOKEN_RE = re.compile(r"^(\s*)(--[A-Za-z0-9_-]+)\s*:\s*([^;]*);\s*(?:/\*(.*?)\*/)?\s*$")
DERIVE_RE = re.compile(r"@from\s+([A-Za-z0-9_-]+)\s+([0-9.]+)\s*%")
HEX_RE = re.compile(r"^#([0-9a-fA-F]{3}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$")
RGB_RE = re.compile(r"^rgba?\(\s*([\d.]+)\s*,\s*([\d.]+)\s*,\s*([\d.]+)\s*(?:,\s*([\d.]+)\s*)?\)$")
LEN_RE = re.compile(r"^-?[0-9.]+(px|rem|em|%|vh|vw)?$")
NUM_RE = re.compile(r"^-?[0-9.]+$")
LABEL_SPLIT = re.compile(r"\s+[\u2014\u2013-]\s+")

HISTORY = ".tune-history.json"
BASELINE = ".tune-baseline.html"          # legacy name, kept so old baselines still load
SCOPE_BEGIN = "/* tune:scope:begin */"
SCOPE_END = "/* tune:scope:end */"


class TuneError(Exception):
    pass


# --------------------------------------------------------------------------- io


def find_file(explicit):
    if explicit:
        if not os.path.isfile(explicit):
            raise TuneError("no such file: %s" % explicit)
        return explicit
    found = []
    plain = []
    for name in sorted(os.listdir(".")):
        if not name.endswith((".html", ".htm")) or name.startswith("."):
            continue
        if BEGIN in read(name):
            found.append(name)
        else:
            plain.append(name)
    if found:
        if len(found) > 1:
            raise TuneError("several prototypes here, pass --file: %s" % ", ".join(found))
        return found[0]
    if len(plain) == 1:
        return plain[0]
    raise TuneError("no prototype with a tune block here; pass --file")


def find_token_file(page, explicit):
    if explicit is not None:
        if not os.path.isfile(explicit):
            raise TuneError("no such file: %s" % explicit)
        return explicit
    if BEGIN in read(page):
        return page
    page_dir = os.path.dirname(page) or "."
    page_name = os.path.basename(page)
    tried = []
    found = []
    for name in sorted(os.listdir(page_dir)):
        if name == page_name or name.startswith("."):
            continue
        if not name.endswith((".css", ".html")):
            continue
        path = os.path.join(page_dir, name)
        if not os.path.isfile(path):
            continue
        tried.append(name)
        if BEGIN in read(path):
            found.append(path)
    if len(found) == 1:
        return found[0]
    if len(found) > 1:
        names = ", ".join(os.path.basename(p) for p in found)
        raise TuneError("several token files beside %s: %s; pass --tokens <file>" % (page_name, names))
    raise TuneError("no tune block in %s or in the .css files beside it (tried %s); pass --tokens <file>"
                    % (page_name, ", ".join(tried) or "none"))


def read(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def write(path, text):
    tmp = path + ".tune-tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(text)
    os.replace(tmp, path)


def content_stamp(path):
    """First 16 hex chars of the file's sha1, over its bytes."""
    with open(path, "rb") as fh:
        return hashlib.sha1(fh.read()).hexdigest()[:16]


def block_of(text):
    m = BLOCK_RE.search(text)
    if not m:
        raise TuneError("no tune:begin / tune:end block in this file")
    return m.group(1), m.span()


def parse_block(block):
    """Return list of token dicts in file order: name, value, label, component, what."""
    tokens = []
    for line in block.splitlines():
        m = TOKEN_RE.match(line)
        if not m:
            continue
        name = m.group(2)[2:]
        label = (m.group(4) or "").strip()
        derive = DERIVE_RE.search(label)
        head = DERIVE_RE.sub("", label).strip(" |")
        parts = LABEL_SPLIT.split(head, 1)
        tokens.append({
            "name": name,
            "value": m.group(3).strip(),
            "label": label,
            "component": parts[0].strip() if len(parts) > 1 else "",
            "what": parts[1].strip() if len(parts) > 1 else head,
            "from": derive.group(1) if derive else None,
            "mix": float(derive.group(2)) if derive else None,
        })
    return tokens


def apply_values(block, updates):
    """Rewrite the values of the named tokens inside the block text."""
    out = []
    for line in block.splitlines(True):
        m = TOKEN_RE.match(line.rstrip("\n"))
        if m and m.group(2)[2:] in updates:
            label = (m.group(4) or "").strip()
            new = "%s%s: %s;" % (m.group(1), m.group(2), updates[m.group(2)[2:]])
            if label:
                new += "  /* %s */" % label
            out.append(new + "\n")
        else:
            out.append(line)
    return "".join(out)


def classify(value):
    """Name the shape of a value so the page knows which widget to draw."""
    value = value.strip()
    if HEX_RE.match(value) or RGB_RE.match(value):
        return {"kind": "colour", "unit": "", "count": 1}
    parts = value.split()
    units = [re.match(r"^-?[0-9.]+(px|rem|em|%)$", p) for p in parts]
    if units and all(units):
        return {"kind": "lengths" if len(parts) > 1 else "length",
                "unit": units[0].group(1), "count": len(parts)}
    if NUM_RE.match(value) and 0.0 <= float(value) <= 1.0:
        return {"kind": "ratio", "unit": "", "count": 1}
    return {"kind": "keyword", "unit": "", "count": 1}


SCOPE_RULE_RE = re.compile(r"([^{}\n]+)\{([^}]*)\}")


def parse_scopes(text):
    """Read the override rules, one entry per selector."""
    start = text.find(SCOPE_BEGIN)
    end = text.find(SCOPE_END)
    if start == -1 or end == -1:
        return []
    rules = []
    for selector, body in SCOPE_RULE_RE.findall(text[start:end]):
        pairs = {}
        for name, value in re.findall(r"--([A-Za-z0-9-]+)\s*:\s*([^;]+);", body):
            pairs[name] = value.strip()
        if pairs:
            rules.append({"selector": selector.strip(), "tokens": pairs})
    return rules


def baseline_path(path):
    """Where a baseline is written: the token file's extension, app.css -> .tune-baseline.css."""
    folder = os.path.dirname(path) or "."
    suffix = os.path.splitext(path)[1] or ".html"
    return os.path.join(folder, ".tune-baseline" + suffix)


def baseline_to_read(path):
    """The baseline to restore from: the new name, else the older .tune-baseline.html."""
    current = baseline_path(path)
    if os.path.exists(current):
        return current
    legacy = os.path.join(os.path.dirname(path) or ".", BASELINE)
    return legacy if os.path.exists(legacy) else current


def drop_legacy_baseline(path):
    """After writing the correctly named baseline, remove the old one."""
    legacy = os.path.join(os.path.dirname(path) or ".", BASELINE)
    if legacy != baseline_path(path) and os.path.exists(legacy):
        os.remove(legacy)


def history_entries(path):
    """How many changes are recorded, so the page knows whether undo can do anything."""
    hist_path = os.path.join(os.path.dirname(path) or ".", HISTORY)
    try:
        with open(hist_path, encoding="utf-8") as fh:
            data = json.load(fh)
        return len(data) if isinstance(data, list) else 0
    except (OSError, ValueError):
        return 0


def tokens_payload(path):
    """Everything the tuner page needs to draw itself."""
    text = read(path)
    block, _ = block_of(text)
    tokens = []
    for token in parse_block(block):
        entry = dict(token)
        entry.update(classify(token["value"]))
        tokens.append(entry)
    return {
        "file": os.path.basename(path),
        "tokens": tokens,
        "scopes": parse_scopes(text),
        "has_baseline": os.path.exists(baseline_to_read(path)),
        "has_history": history_entries(path) > 0,
        "revision": content_stamp(path),
    }


# ------------------------------------------------------------------------ history


def snapshot(path):
    base = baseline_path(path)
    if not os.path.exists(base):
        shutil.copy2(path, base)


def log_change(path, command, prev_text):
    hist_path = os.path.join(os.path.dirname(path) or ".", HISTORY)
    hist = []
    if os.path.exists(hist_path):
        with contextlib.suppress(ValueError):
            hist = json.load(open(hist_path, encoding="utf-8"))
    hist.append({"at": time.strftime("%Y-%m-%dT%H:%M:%S"), "cmd": command,
                 "prev": prev_text})
    json.dump(hist, open(hist_path, "w", encoding="utf-8"), indent=1)


# ------------------------------------------------------------------------- colours


def to_rgb(value):
    value = value.strip()
    m = HEX_RE.match(value)
    if m:
        h = m.group(1)
        if len(h) == 3:
            h = "".join(c * 2 for c in h)
        return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)), (1.0 if len(h) == 6 else int(h[6:8], 16) / 255)
    m = RGB_RE.match(value)
    if m:
        a = float(m.group(4)) if m.group(4) else 1.0
        return tuple(int(float(m.group(i))) for i in (1, 2, 3)), a
    raise TuneError("not a colour: %s" % value)


def to_hex(rgb, alpha=1.0):
    r, g, b = (max(0, min(255, int(round(c)))) for c in rgb)
    if alpha >= 0.999:
        return "#%02x%02x%02x" % (r, g, b)
    return "rgba(%d, %d, %d, %s)" % (r, g, b, ("%.3f" % alpha).rstrip("0").rstrip("."))


def rgb_to_hsl(rgb):
    r, g, b = (c / 255 for c in rgb)
    mx, mn = max(r, g, b), min(r, g, b)
    light = (mx + mn) / 2
    if mx == mn:
        return 0.0, 0.0, light
    d = mx - mn
    sat = d / (2 - mx - mn) if light > 0.5 else d / (mx + mn)
    if mx == r:
        hue = ((g - b) / d) % 6
    elif mx == g:
        hue = (b - r) / d + 2
    else:
        hue = (r - g) / d + 4
    return hue * 60, sat, light


def hsl_to_rgb(hue, sat, light):
    c = (1 - abs(2 * light - 1)) * sat
    x = c * (1 - abs((hue / 60) % 2 - 1))
    m = light - c / 2
    table = [(c, x, 0), (x, c, 0), (0, c, x), (0, x, c), (x, 0, c), (c, 0, x)]
    r, g, b = table[int(hue // 60) % 6]
    return tuple((v + m) * 255 for v in (r, g, b))


def shade(value, percent):
    rgb, alpha = to_rgb(value)
    hue, sat, light = rgb_to_hsl(rgb)
    light = max(0.0, min(1.0, light + percent / 100.0))
    return to_hex(hsl_to_rgb(hue, sat, light), alpha)


def tint(value, percent):
    """percent of the colour mixed over white."""
    rgb, _ = to_rgb(value)
    w = percent / 100.0
    return to_hex(tuple(255 - (255 - c) * w for c in rgb))


def with_alpha(value, alpha):
    rgb, _ = to_rgb(value)
    return to_hex(rgb, alpha)


# ---------------------------------------------------------------------- resolving


def resolve(tokens, wanted):
    key = wanted.lstrip("-")
    exact = [t for t in tokens if t["name"] == key]
    if exact:
        return exact[0]
    near = [t for t in tokens if key in t["name"]]
    if not near:
        raise TuneError("no token matches %r. Known: %s"
                        % (wanted, ", ".join(t["name"] for t in tokens)))

    def score(t):
        points = 0
        if t["name"].endswith(key):
            points += 3
        if key in t["name"].split("-"):
            points += 2
        if t["from"]:
            points -= 6
        return points - len(t["name"]) / 100.0

    ranked = sorted(near, key=score, reverse=True)
    if len(ranked) > 1 and score(ranked[0]) - score(ranked[1]) < 1:
        raise TuneError("%r is ambiguous: %s" % (wanted, ", ".join(t["name"] for t in ranked)))
    return ranked[0]


def for_component(tokens, component, key):
    group = [t for t in tokens if t["component"].lower() == component.lower()]
    if not group:
        groups = sorted({t["component"] for t in tokens if t["component"]})
        raise TuneError("no component %r. Groups: %s" % (component, ", ".join(groups) or "none"))
    hits = [t for t in group if key in t["name"].split("-")]
    if len(hits) != 1:
        raise TuneError("%s has no single %r token. Its tokens: %s"
                        % (component, key, ", ".join(t["name"] for t in group)))
    return hits[0]


def normalise(value, old):
    """A bare number picks up the unit the token already had: 2 -> 2px, 1.5 -> 1.5rem."""
    m = re.match(r"^(-?[0-9.]+)$", value)
    unit = re.match(r"^-?[0-9.]+(px|rem|em|%)$", old or "")
    if m and unit:
        return m.group(1) + unit.group(1)
    pair = re.match(r"^([0-9.]+)x([0-9.]+)$", value)
    u = unit.group(1) if unit else "px"
    if pair:
        return "%s%s %s%s" % (pair.group(1), u, pair.group(2), u)
    return value


def safe_value(value, old=None):
    value = normalise(value, old)
    if any(c in value for c in ";\n") or "*/" in value or "/*" in value:
        raise TuneError("refusing to write %r into the block" % value)
    pair = re.match(r"^([0-9.]+)x([0-9.]+)$", value)
    if pair:
        return "%spx %spx" % (pair.group(1), pair.group(2))
    parts = value.split()
    length_list = bool(parts) and all(LEN_RE.match(part) or part in ("0", "auto") for part in parts)
    if not (HEX_RE.match(value) or RGB_RE.match(value) or length_list
            or re.match(r"^[a-zA-Z-]+(\(.*\))?$", value)):
        raise TuneError("not a value this tool writes: %r" % value)
    return value


# ----------------------------------------------------------------------- commands


def cmd_list(path, args):
    text = read(path)
    block, _ = block_of(text)
    tokens = parse_block(block)
    if not tokens:
        raise TuneError("the tune block has no tokens")
    groups = {}
    for t in tokens:
        groups.setdefault(t["component"] or "ungrouped", []).append(t)
    print("%s - %d tokens" % (os.path.basename(path), len(tokens)))
    for name, items in groups.items():
        print("\n  %s" % name)
        for t in items:
            derived = " (from %s %g%%)" % (t["from"], t["mix"]) if t["from"] else ""
            print("    %-26s %-18s %s%s" % ("--" + t["name"], t["value"], t["what"], derived))
    print("\n  adjust with: tune.py set|shade|alpha|comp, then tune.py serve")


COLOUR_LIT = re.compile(r"#[0-9a-fA-F]{3,8}\b|rgba?\([^)]*\)")
SIZE_PROPS = ("border-radius", "padding", "gap", "margin", "font-size",
              "letter-spacing", "line-height")
BREAKPOINT = re.compile(r"@media[^{]*?\b(\d+(?:\.\d+)?px)")


def scan_outside(text):
    """Colour and size literals outside the tune block, plus advisory breakpoints."""
    _, (start, end) = block_of(text)
    outside = text[:start] + "\n" * text[start:end].count("\n") + text[end:]
    fails, advisory = [], []
    for lineno, line in enumerate(outside.splitlines(), 1):
        for lit in COLOUR_LIT.findall(line):
            fails.append((lineno, "colour", lit, line.strip()[:60]))
        for prop in SIZE_PROPS:
            decl = re.search(r"\b%s\s*:\s*([^;}]+)" % re.escape(prop), line)
            if decl:
                values = re.findall(r"-?\d+(?:\.\d+)?px", decl.group(1))
                for value in values:
                    fails.append((lineno, prop, value, line.strip()[:60]))
        for value in BREAKPOINT.findall(line):
            advisory.append((lineno, "@media", value, line.strip()[:60]))
    return fails, advisory


def cmd_gaps(path, args):
    text = read(path)
    fails, advisory = scan_outside(text)
    name = os.path.basename(path)
    if not fails:
        print("%s - no hardcoded colour or size value outside the block" % name)
    else:
        print("%s - %d value(s) outside the block, unreachable by this tool:" % (name, len(fails)))
        for lineno, kind, lit, ctx in fails:
            print("  line %-5d %-14s %-10s %s" % (lineno, kind, lit, ctx))
    if advisory:
        print("  advisory (not a failure, not tunable):")
        for lineno, kind, lit, ctx in advisory:
            print("  line %-5d %-14s %-10s %s" % (lineno, kind, lit, ctx))
    return 1 if fails else 0


# ---------------------------------------------------------------- visible copy
#
# The check to run after every change to the markup. Deterministic, offline.
# A failing line is one that cannot be real product copy: it talks about the
# prototype, talks to the builder, or is markdown that was pasted as text.

COPY_SKIP_TAGS = {"script", "style", "template", "head", "title", "noscript"}
COPY_VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input",
             "link", "meta", "param", "source", "track", "wbr"}

COPY_FAIL_RULES = [(kind, re.compile(pattern, re.I)) for kind, pattern in [
    # the page describing itself
    ("artefact", r"\bprototype\b"),
    ("artefact", r"\bmock-?up\b"),
    ("artefact", r"\bwireframe\b"),
    ("artefact", r"\bsample (?:data|invoices?|records?|content|vendors?)\b"),
    ("artefact", r"\bdummy (?:data|text|content|invoices?)\b"),
    ("artefact", r"\bnot (?:real|actual|live) (?:data|invoices?|records?|numbers?)\b"),
    ("artefact", r"\bfor (?:review|demonstration|illustration) only\b"),
    ("artefact", r"\billustrative\b"),
    ("artefact", r"\bplaceholder\b"),
    ("artefact", r"\blorem ipsum\b"),
    ("artefact", r"\b(?:John|Jane) Doe\b"),
    ("artefact", r"\bExample (?:Corp|Company|Ltd|Inc|GmbH)\b"),
    ("artefact", r"\bAcme (?:Corp|Inc|Ltd|Company|Industries)\b"),
    ("artefact", r"\bscreen \d+ (?:of|/) \d+\b"),
    # the agent talking to the person who asked for it
    ("chat", r"\blet me know\b"),
    ("chat", r"\bi've (?:added|updated|changed|built|moved|refactored|renamed|removed)\b"),
    ("chat", r"\bi have (?:added|updated|changed|built|moved|refactored|renamed|removed)\b"),
    ("chat", r"\bhere's (?:what|how|the)\b"),
    ("chat", r"\bas requested\b"),
    ("chat", r"\bhope (?:this|that|it) helps\b"),
    ("chat", r"\bfeel free to\b"),
    ("chat", r"\byou can now\b"),
    ("chat", r"\bas you (?:can )?see\b"),
    ("chat", r"\bin a real (?:app|system|build|product|implementation)\b"),
    ("chat", r"\bwould (?:be|sit) (?:wired|connected|hooked)\b"),
    ("chat", r"\bthis (?:build|version) (?:now|includes)\b"),
    ("chat", r"\bnote to (?:self|reviewers?)\b"),
    # unfilled slots
    ("placeholder", r"\bTODO\b"),
    ("placeholder", r"\bFIXME\b"),
    ("placeholder", r"\bTD[BD]\b"),
    ("placeholder", r"\bcoming soon\b"),
    ("placeholder", r"\binsert (?:your|the|a|an) (?:name|company|vendor|amount|logo|url|link|copy|text|value)\b"),
    ("placeholder", r"\byour (?:name|email|company|logo) here\b"),
    ("placeholder", r"\[(?:insert|add|replace|your|todo|tbd|note)[^\]]{0,60}\]"),
    ("placeholder", r"\{\{[^}]{0,60}\}\}"),
    ("placeholder", r"\bX{3,}\b"),
    # markdown that was pasted in instead of rendered
    ("markdown", r"\*\*[^*\n]{1,80}\*\*"),
    ("markdown", r"(?:^|\s)#{1,6}\s+[A-Za-z]"),
    ("markdown", r"`[^`\n]{1,80}`"),
    ("markdown", r"^\s*[-*+]\s+\S"),
    ("markdown", r"^\s*\[[ xX]\]\s"),
]]

# A sentence that describes the interface or instructs the reader. Legitimate
# copy does this too (an empty state says "select an invoice"), so it is only
# ever a review line, and only when the node reads as a sentence.
COPY_REVIEW_RULES = [(kind, re.compile(pattern, re.I)) for kind, pattern in [
    ("describes", r"\bthis (?:panel|screen|page|section|dialog|view|form|table|list|area|box|block|column|row)\b"),
    ("describes", r"\bthe (?:user|approver|reviewer|operator|admin|manager|reader) (?:can|will|sees|must|needs|would)\b"),
    ("describes", r"\b(?:users|people|they) (?:will|can) (?:see|select|click|choose|reach|review)\b"),
    ("describes", r"\bshows how\b"),
    ("describes", r"\bdemonstrates\b|\bthis represents\b"),
    ("describes", r"\bthe (?:flow|journey|path) (?:is|goes|runs)\b"),
    ("instruction", r"^\s*(?:click|select|choose|use|pick|tap|open|type|enter|press|hit|start by)\b"),
]]

COPY_STYLE_RULES = [(kind, re.compile(pattern, re.I)) for kind, pattern in [
    ("style", r"[\u2014\u2013]"),
    ("style", r"\b(?:seamless(?:ly)?|leverage|robust|powerful|effortless(?:ly)?|delve|showcase|tapestry|testament|pivotal|crucial|vibrant|foster(?:ing)?|highlighting|ensuring|reflecting)\b"),
]]

NOTE_LABEL = re.compile(
    r"(?:^|[-_ ])(hint|note|notes|help|tip|tips|guidance|annotation|explainer|dev|debug|meta|"
    r"callout|notice|disclaimer|banner|helper|caption|footnote|aside)(?:$|[-_ ])", re.I)
CSS_CONTENT = re.compile(r"content\s*:\s*(['\"])(.+?)\1")
BRIEF_MARK = re.compile(r"^(?:assumed|assumptions)\s*:\s*(.*)$", re.I)
BRIEF_ITEM = re.compile(r"^(?:[-*]|\d+[.)])\s*")


def _squash(text):
    return " ".join(text.split())


def _clip(text, width=72):
    return text if len(text) <= width else text[:width - 1] + "\u2026"


class CopyScan(HTMLParser):
    """Every text node a person can see, with its line and its container."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []          # (tag, skip, label)
        self.nodes = []          # (line, tag, label, text)
        self.attrs = []          # (line, attribute, value)

    def handle_starttag(self, tag, attrs):
        self._open(tag, attrs, push=True)

    def handle_startendtag(self, tag, attrs):
        self._open(tag, attrs, push=False)

    def _open(self, tag, attrs, push):
        skip = (tag in COPY_SKIP_TAGS
                or bool(self.stack and self.stack[-1][1])
                or any(name == "data-copy" for name, _ in attrs))
        for name, value in attrs:
            if name in ("aria-label", "alt", "title") and value and not skip:
                self.attrs.append((self.getpos()[0], name, value))
        if push and tag not in COPY_VOID:
            self.stack.append((tag, skip, self._label(attrs)))

    @staticmethod
    def _label(attrs):
        for name, value in attrs:
            if name == "class" and value:
                return value.split()[0]
        for name, value in attrs:
            if name == "id" and value:
                return "#" + value
        return ""

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag:
                del self.stack[i:]
                return

    def handle_data(self, data):
        if not data.strip() or not self.stack:
            return
        tag, skip, label = self.stack[-1]
        if not skip:
            self.nodes.append((self.getpos()[0], tag, label, data))


def scan_copy(html):
    scan = CopyScan()
    try:
        scan.feed(html)
        scan.close()
    except Exception:            # one broken tag must not stop the check
        pass
    return scan.nodes, scan.attrs


def _assumed_key(text):
    key = _squash(text).strip(" .,;:").lower()
    if len(key) < 12 or len(key.split()) < 3:
        return []
    return [key]


def brief_keys(page):
    """Every line BRIEF.md records under Assumed:, lowercased."""
    path = os.path.join(os.path.dirname(page) or ".", "BRIEF.md")
    if not os.path.isfile(path):
        return []
    keys, block = [], False
    for raw in read(path).splitlines():
        line = raw.strip()
        if not line:
            block = False
            continue
        if line.startswith("#"):
            block = "assum" in line.lower()
            continue
        mark = BRIEF_MARK.match(line)
        if mark:
            block = True
            for part in mark.group(1).split(";"):
                keys.extend(_assumed_key(part))
            continue
        if block and BRIEF_ITEM.match(line):
            for part in BRIEF_ITEM.sub("", line).split(";"):
                keys.extend(_assumed_key(part))
            continue
        block = False
    return keys


def copy_fail_in(text, keys):
    for kind, rx in COPY_FAIL_RULES:
        match = rx.search(text)
        if match:
            return kind, match.group(0)
    if text.count("\u2192") >= 2:
        return "flow chain", "\u2192"
    low = text.lower()
    for key in keys:
        if key in low:
            return "brief", key
    return None


def copy_reviews_in(text, label, style):
    reasons = []
    words = len(text.split())
    if words >= 4:
        for kind, rx in COPY_REVIEW_RULES:
            if rx.search(text):
                reasons.append(kind)
                break
    if words >= 3 and NOTE_LABEL.search(label or ""):
        reasons.append("note box")
    if style and words >= 2:
        for kind, rx in COPY_STYLE_RULES:
            if rx.search(text):
                reasons.append(kind)
                break
    return reasons


def _row(where, lineno, kind, seen):
    place = "%s line %d" % (where, lineno) if where else "line %d" % lineno
    return "  %-18s %-21s %s" % (place, kind, _clip(seen))


def collect_copy(page, style=False):
    nodes, attrs = scan_copy(read(page))
    keys = brief_keys(page)
    fails, reviews = [], []
    for lineno, _tag, label, text in nodes:
        seen = _squash(text)
        hit = copy_fail_in(seen, keys)
        if hit:
            fails.append(("", lineno, hit[0], seen))
            continue
        reasons = copy_reviews_in(seen, label, style)
        if reasons:
            reviews.append(("", lineno, "+".join(reasons), seen))
    for lineno, name, value in attrs:
        seen = _squash(value)
        hit = copy_fail_in(seen, keys)
        if hit:
            fails.append(("", lineno, hit[0], seen))
        elif len(seen.split()) >= 8:
            reviews.append(("", lineno, "screen reader", seen))
    files = [page]
    try:
        token_file = find_token_file(page, None)
    except TuneError:
        token_file = None
    if token_file and os.path.abspath(token_file) != os.path.abspath(page):
        files.append(token_file)
    for path in files:
        where = "" if path == page else os.path.basename(path)
        for lineno, line in enumerate(read(path).splitlines(), 1):
            for match in CSS_CONTENT.finditer(line):
                seen = _squash(match.group(2))
                if not seen:
                    continue
                hit = copy_fail_in(seen, keys)
                if hit:
                    fails.append((where or "css", lineno, hit[0], seen))
                    continue
                reasons = copy_reviews_in(seen, "", style)
                if reasons:
                    reviews.append((where or "css", lineno, "+".join(reasons), seen))
    return fails, reviews


def cmd_copy(page, args):
    style = "--style" in args
    strict = "--strict" in args
    fails, reviews = collect_copy(page, style)
    name = os.path.basename(page)
    if fails:
        print("%s - %d visible line(s) talk about the build, not the product:" % (name, len(fails)))
        for where, lineno, kind, seen in fails:
            print(_row(where, lineno, kind, seen))
        print("  remove them, or put data-copy on the element when the words belong in the product")
    else:
        print("%s - no visible line talks about the build" % name)
    if reviews:
        print("  review (%d), not a failure - you decide:" % len(reviews))
        for where, lineno, kind, seen in reviews:
            print(_row(where, lineno, kind, seen))
    if strict and reviews:
        return 1
    return 1 if fails else 0


def _apply_updates(path, updates, command):
    """Write these token values and record one history entry. Returns what changed."""
    if not updates:
        return {}
    text = read(path)
    block, (start, end) = block_of(text)
    snapshot(path)
    new_block = text[start:end].replace(block, apply_values(block, updates))
    write(path, text[:start] + new_block + text[end:])
    log_change(path, command, text)
    for name, value in updates.items():
        print("  --%s = %s" % (name, value))
    return updates


def _mutate(path, command, fn):
    text = read(path)
    block, _ = block_of(text)
    updates = fn(parse_block(block))
    if not updates:
        print("nothing changed")
        return
    _apply_updates(path, updates, command)


def cmd_set(path, args):
    if len(args) < 2:
        raise TuneError("set <token> <value>")
    def fn(tokens):
        t = resolve(tokens, args[0])
        updates = {t["name"]: safe_value(args[1])}
        return _rederive(tokens, updates)
    _mutate(path, " ".join(args), fn)


def cmd_shade(path, args):
    if len(args) < 2:
        raise TuneError("shade <token> <+/-percent>")
    def fn(tokens):
        t = resolve(tokens, args[0])
        return _rederive(tokens, {t["name"]: shade(t["value"], float(args[1]))})
    _mutate(path, " ".join(args), fn)


def cmd_alpha(path, args):
    if len(args) < 2:
        raise TuneError("alpha <token> <0-1>")
    def fn(tokens):
        t = resolve(tokens, args[0])
        level = float(args[1])
        if not 0.0 <= level <= 1.0:
            raise TuneError("alpha takes 0 to 1, got %s" % args[1])
        if NUM_RE.match(t["value"]) or t["name"].startswith("opacity"):
            return _rederive(tokens, {t["name"]: str(level)})
        return _rederive(tokens, {t["name"]: with_alpha(t["value"], level)})
    _mutate(path, " ".join(args), fn)


def _assignments(tokens, component, pairs):
    updates = {}
    for pair in pairs:
        if "=" not in pair:
            raise TuneError("expected key=value, got %r" % pair)
        key, value = pair.split("=", 1)
        token = for_component(tokens, component, key)
        updates[token["name"]] = safe_value(value, token["value"])
    return _rederive(tokens, updates)


def cmd_comp(path, args):
    if len(args) < 2:
        raise TuneError("comp <component> <key=value> ...")
    _mutate(path, " ".join(args), lambda t: _assignments(t, args[0], args[1:]))


def write_scope(path, selector, updates):
    """Add or replace one override rule. Returns the rule text."""
    text = read(path)
    block, (start, end) = block_of(text)
    rule = "%s { %s }" % (selector, " ".join("--%s: %s;" % (k, v) for k, v in updates.items()))
    if text.find(SCOPE_BEGIN, end) == -1:
        updated = text[:end] + "\n" + SCOPE_BEGIN + "\n" + rule + "\n" + SCOPE_END + text[end:]
    else:
        begin = text.find(SCOPE_BEGIN, end)
        close = text.find(SCOPE_END, begin)
        kept = []
        placed = False
        for line in text[begin + len(SCOPE_BEGIN):close].splitlines(True):
            if line.split("{")[0].strip() == selector.strip():
                if not placed:
                    kept.append(rule + "\n")
                    placed = True
                continue
            kept.append(line)
        if not placed:
            kept.append(rule + "\n")
        region = "".join(kept)
        if not region.endswith("\n"):
            region += "\n"
        updated = text[:begin + len(SCOPE_BEGIN)] + region + text[close:]
    snapshot(path)
    write(path, updated)
    log_change(path, rule, text)
    return rule


def remove_scope(path, selector):
    """Drop the override rule for one selector. Returns True when one was removed."""
    text = read(path)
    start = text.find(SCOPE_BEGIN)
    end = text.find(SCOPE_END)
    if start == -1 or end == -1:
        return False
    body = text[start + len(SCOPE_BEGIN):end]
    kept, removed = [], False
    for line in body.splitlines(True):
        if line.split("{")[0].strip() == selector.strip():
            removed = True
            continue
        kept.append(line)
    if not removed:
        return False
    snapshot(path)
    write(path, text[:start] + SCOPE_BEGIN + "".join(kept) + text[end:])
    log_change(path, "unscope " + selector, text)
    return True


def cmd_unscope(path, args):
    if not args:
        raise TuneError("unscope <selector>")
    if not remove_scope(path, args[0]):
        raise TuneError("no override rule for %r" % args[0])
    print("  removed %s" % args[0])


def cmd_scope(path, args):
    if len(args) < 2:
        raise TuneError("scope <selector> <key=value> ...")
    selector = args[0]
    def fn(tokens):
        updates = {}
        for pair in args[1:]:
            if "=" not in pair:
                raise TuneError("expected key=value, got %r" % pair)
            key, value = pair.split("=", 1)
            hits = [t for t in tokens if key in t["name"].split("-")]
            if len(hits) != 1:
                raise TuneError("%r is not a single token. Candidates: %s"
                                % (key, ", ".join(t["name"] for t in hits) or "none"))
            updates[hits[0]["name"]] = safe_value(value, hits[0]["value"])
        print("  %s" % write_scope(path, selector, updates))
    fn(tokens=parse_block(block_of(read(path))[0]))


def _rederive(tokens, updates):
    """After changing a base token, recompute everything derived from it."""
    changed = dict(updates)
    for t in tokens:
        if not t["from"]:
            continue
        with contextlib.suppress(TuneError):
            source = resolve(tokens, t["from"])
            if source["name"] in changed:
                updates[t["name"]] = tint(changed[source["name"]], t["mix"])
    return updates


def diff_rows(path):
    """Rows that differ from the baseline: (name, baseline, current)."""
    text = read(path)
    block, _ = block_of(text)
    now = {t["name"]: t["value"] for t in parse_block(block)}
    if not os.path.exists(baseline_to_read(path)):
        return []
    base_block, _ = block_of(read(baseline_to_read(path)))
    base = {t["name"]: t["value"] for t in parse_block(base_block)}
    return [(n, base.get(n, "-"), now.get(n, "-")) for n in now if base.get(n) != now.get(n)]


def clean_screen(value):
    """One line, short enough for the prompt."""
    if not isinstance(value, str):
        return "unknown"
    screen = " ".join(value.split())
    return screen[:200] if screen else "unknown"


def amend_prompt(path, token_file, note, screen):
    """The text the Amend box copies: the note, the screen, the files, and the diff."""
    if not isinstance(note, str) or not note.strip():
        raise TuneError("write what should change first")
    note = note.strip()
    folder = os.path.dirname(os.path.abspath(path)) or "."
    page = os.path.basename(path)
    tokens = os.path.basename(token_file)
    files = page if tokens == page else "%s, %s" % (page, tokens)
    files_note = ("the token block is in %s" % page if tokens == page
                  else "BRIEF.md sits beside them")
    rows = diff_rows(token_file)
    if rows:
        token_block = (
            "Token values I already changed in the tuner, now written to %s.\n"
            "They are a record, not a request. Do not revert them:\n" % tokens
            + "".join("  --%-22s %s -> %s\n" % (name, was, now)
                      for name, was, now in rows)
        )
    else:
        token_block = "Token values I already changed in the tuner: none.\n"
    return (
        "Amend the prototype in %s.\n\n"
        "Files: %s (%s).\n\n"
        "Screen I was looking at: %s\n\n"
        "What I want changed:\n%s\n\n"
        "%s\n"
        "If the note needs something a token cannot express, rebuild that part and update BRIEF.md.\n"
        "Keep the two-file shape. Run `python3 tune.py gaps`. Open the result in a browser and report what you saw. Do not commit.\n"
        % (folder, files, files_note, clean_screen(screen), note, token_block)
    )


def cmd_diff(path, args):
    if not os.path.exists(baseline_to_read(path)):
        print("no changes yet - nothing to diff")
        return
    rows = diff_rows(path)
    if not rows:
        print("no pending changes")
        return
    for name, was, is_now in rows:
        print("  --%-24s %-18s -> %s" % (name, was, is_now))


def cmd_undo(path, args):
    hist_path = os.path.join(os.path.dirname(path) or ".", HISTORY)
    if not os.path.exists(hist_path):
        print("nothing to undo")
        return
    hist = json.load(open(hist_path, encoding="utf-8"))
    if not hist:
        print("nothing to undo")
        return
    entry = hist.pop()
    json.dump(hist, open(hist_path, "w", encoding="utf-8"), indent=1)
    prev = entry.get("prev")
    if prev is not None:
        write(path, prev)
        print("undid: %s" % entry.get("cmd"))
        return
    base_path = baseline_to_read(path)
    if os.path.exists(base_path):
        shutil.copy2(base_path, path)
        print("back to the baseline")


def cmd_reset(path, args):
    base_path = baseline_to_read(path)
    if not os.path.exists(base_path):
        print("no baseline recorded")
        return
    shutil.copy2(base_path, path)
    print("restored the baseline")


def cmd_finalize(path, args):
    text = read(path)
    block, _ = block_of(text)
    tokens = parse_block(block)
    base_path = baseline_path(path)
    shutil.copy2(path, base_path)
    drop_legacy_baseline(path)
    hist_path = os.path.join(os.path.dirname(path) or ".", HISTORY)
    with contextlib.suppress(FileNotFoundError):
        os.remove(hist_path)
    print("baseline taken: %d tokens" % len(tokens))
    for t in tokens:
        print("  --%-26s %-18s %s" % (t["name"], t["value"], t["what"]))


# --------------------------------------------------------------- http writes


WRITE_LOCK = threading.Lock()


def apply_set(path, name, value, selector=None):
    """Set one token. Returns the values that changed."""
    with WRITE_LOCK:
        if not name or value is None:
            raise TuneError("set needs a token name and a value")
        if not isinstance(name, str):
            raise TuneError("a name must be a string")
        if not isinstance(value, str):
            raise TuneError('a value must be a string, for example "8px"')
        block, _ = block_of(read(path))
        tokens = parse_block(block)
        token = resolve(tokens, name)
        updates = _rederive(tokens, {token["name"]: safe_value(value, token["value"])})
        if selector:
            write_scope(path, selector, updates)
        else:
            _apply_updates(path, updates, "set %s %s" % (name, value))
        return updates


def run_action(path, action, body):
    """Run one command the command line offers, then return the fresh payload."""
    with WRITE_LOCK:
        if action == "undo":
            cmd_undo(path, [])
        elif action == "reset":
            cmd_reset(path, [])
        elif action == "finalize":
            cmd_finalize(path, [])
        elif action == "unscope":
            if not remove_scope(path, body.get("selector", "")):
                raise TuneError("no override rule for %r" % body.get("selector"))
        elif action == "gaps":
            fails, advisory = scan_outside(read(path))
            return {"gaps": [list(row) for row in fails],
                    "advisory": [list(row) for row in advisory]}
        else:
            raise TuneError("unknown action %r" % action)
        return tokens_payload(path)


TUNER_PAGE = r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>tune</title>
<style>
  * { box-sizing: border-box; }
  body { margin: 0; font: 13px/1.5 system-ui, sans-serif; color: #1b2430; background: #f2f4f7; }
  header { display: flex; gap: 8px; align-items: center; padding: 10px 14px; background: #fff;
           border-bottom: 1px solid #dbe1e8; }
  header .name { font-weight: 600; margin-right: auto; }
  header .dot { width: 8px; height: 8px; border-radius: 50%; background: #f0a000; display: none; }
  header .dot.on { display: block; }
  #layout { display: grid; grid-template-columns: 340px 1fr; height: calc(100vh - 45px); }
  #controls { overflow: auto; padding: 10px; border-right: 1px solid #dbe1e8; }
  #filter { width: 100%; padding: 6px 8px; margin-bottom: 10px; border: 1px solid #dbe1e8;
            border-radius: 5px; font: inherit; }
  details { background: #fff; border: 1px solid #dbe1e8; border-radius: 6px; margin-bottom: 8px; }
  summary { padding: 7px 10px; font-weight: 600; cursor: pointer; }
  .token { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 150px); gap: 8px;
           padding: 6px 10px; border-top: 1px solid #eef1f5; align-items: center; }
  .token > div { min-width: 0; }
  .token .widget { display: grid; gap: 4px; min-width: 0; }
  .token input { width: 100%; min-width: 0; }
  .token .value.derived { font-size: 11px; color: #5a6675; text-align: right; word-break: break-word; }
  .token .what { color: #5a6675; font-size: 12px; }
  .token .value { font-variant-numeric: tabular-nums; text-align: right; }
  #right { display: flex; flex-direction: column; }
  #right .bar { display: flex; gap: 6px; padding: 6px 10px; background: #fff;
                border-bottom: 1px solid #dbe1e8; }
  #preview { flex: 1; width: 100%; border: 0; background: #fff; }
  body.focus #controls { display: none; }
  body.focus #layout { grid-template-columns: 1fr; }
  body.focus #right .bar { padding: 4px 10px; }
  .bar button.on { background: #e8eef7; border-color: #b9c7da; }
  #pickHint { display: none; padding: 7px 14px; font-size: 12px; color: #16395f;
              background: #eaf2fe; border-bottom: 1px solid #d3e2f8; }
  #pickHint.on { display: block; }

</style></head>
<body>
<header>
  <span class="name" id="file">tune</span>
  <span class="dot" id="dirty" title="unsaved"></span>
  <button id="undo">Undo</button><button id="reset">Reset</button>
  <button id="finalize">Finalize</button><button id="gaps">Gaps</button>
  <button id="pick">Pick</button>
</header>
<div id="pickHint"></div>
<div id="layout">
  <aside id="controls">
    <input id="filter" placeholder="filter tokens">
    <div id="chips"></div>
    <div id="groups"></div>
  </aside>
  <main id="right">
    <div class="bar"><button id="focus">Focus preview</button>
      <span class="tip">then use your browser's device toolbar for a real phone width</span></div>
    <iframe id="preview" title="prototype"></iframe>
  </main>
</div>
<script>
const state = { tokens: [], scopes: [], file: "", has_baseline: false, has_history: false, dirty: false,
                 picked: null, picking: false, outlined: null };

let lastRevision = null;
const SETTLE_MS = 250;
let pending = null;
let timer = null;
let toastTimer = null;
let scopeSel = null;
let scopeMap = null;

async function load() {
  const response = await fetch("/__tune/tokens", { cache: "no-store" });
  const payload = await response.json();
  if (!response.ok) {
    const msg = payload && payload.error ? payload.error : "no tokens";
    const host = document.getElementById("groups");
    host.textContent = "";
    const box = document.createElement("p");
    box.className = "what";
    box.textContent = msg;
    host.append(box);
    return;
  }
  Object.assign(state, payload);
  if (payload.revision) lastRevision = payload.revision;
  render();
}

function controlsFor(token) {
  if (token.from) return [];
  const values = String(token.value || "").trim().split(/\s+/);
  switch (token.kind) {
    case "colour": {
      const parts = colourParts(token.value);
      const hsl = hexToHsl(parts.hex);
      return [
        { control: "color", value: parts.hex },
        { control: "range", value: String(hsl ? Math.round(hsl.l * 100) : 50),
          min: 0, max: 100, step: 1, role: "lightness" },
        { control: "range", value: String(parts.alpha),
          min: 0, max: 1, step: 0.01, role: "alpha" }
      ];
    }
    case "length": {
      const size = parseFloat(token.value) || 8;
      return [
        { control: "range", value: String(size), min: 0, max: size * 2, step: 1, role: "size" },
        { control: "number", value: String(parseFloat(token.value)), role: "value" }
      ];
    }
    case "lengths":
      return values.map((value, i) => ({ control: "number", value: String(parseFloat(value)), role: "part" + i, index: i }));
    case "ratio":
      return [{ control: "range", value: token.value, min: 0, max: 1, step: 0.01, role: "value" }];
    default:
      return [{ control: "text", value: token.value, role: "value" }];
  }
}

function widgetFor(token) {
  if (token.from) {
    const box = document.createElement("div");
    box.className = "value derived";
    box.dataset.name = token.name;
    box.textContent = derivedLabel(token);
    return box;
  }
  const host = document.createElement("div");
  host.className = "widget";
  const types = { color: "color", range: "range", number: "number", text: "text" };
  for (const d of controlsFor(token)) {
    const box = document.createElement("input");
    box.type = types[d.control] || "text";
    box.dataset.name = token.name;
    if (d.role) box.dataset.role = d.role;
    if (d.value !== undefined) box.value = d.value;
    if (d.min !== undefined) box.min = d.min;
    if (d.max !== undefined) box.max = d.max;
    if (d.step !== undefined) box.step = d.step;
    host.append(box);
  }
  return host;
}

function render() {
  const query = document.getElementById("filter").value.toLowerCase();
  const groups = {};
  for (const token of state.tokens) {
    if (query && !(token.name + " " + token.what).toLowerCase().includes(query)) continue;
    (groups[token.component || "ungrouped"] = groups[token.component || "ungrouped"] || []).push(token);
  }
  const host = document.getElementById("groups");
  host.textContent = "";
  for (const [name, tokens] of Object.entries(groups)) {
    const box = document.createElement("details");
    box.open = true;
    const summary = document.createElement("summary");
    summary.textContent = name + " (" + tokens.length + ")";
    box.append(summary);
    for (const token of tokens) {
      const row = document.createElement("div");
      row.className = "token";
      const label = document.createElement("div");
      label.innerHTML = '<div>' + token.name + '</div><div class="what">' + token.what + "</div>";
      const widget = widgetFor(token);
      row.append(label, widget);
      wireInputs(widget);
      box.append(row);
    }
    host.append(box);
  }
  document.getElementById("file").textContent = state.file;
  syncButtons();
  renderChips();
}

function syncButtons() {
  const undo = document.getElementById("undo");
  const reset = document.getElementById("reset");
  if (undo) {
    undo.disabled = !state.has_history;
    undo.title = state.has_history ? "undo the last change" : "nothing to undo yet";
  }
  if (reset) {
    reset.disabled = !state.has_baseline;
    reset.title = state.has_baseline ? "back to the baseline" : "no baseline recorded yet";
  }
}

window.__tuner = { state, render, load, widgetFor, controlsFor, applyPreview, commit, flush, banner,
                   selectorFor, pick, currentValue, hexToHsl, hslToHex };

function applyPreview(name, value, selector) {
  if (selector === undefined && state.picked) selector = state.picked;
  const frame = document.getElementById("preview");
  if (selector !== undefined) {
    if (selector !== scopeSel) {
      scopeSel = selector;
      scopeMap = {};
    }
    if (!scopeMap) scopeMap = {};
    scopeMap[name] = value;
    const doc = frame.contentDocument;
    let style = doc.getElementById("tune-scope");
    if (!style) {
      style = doc.createElement("style");
      style.id = "tune-scope";
      doc.head.appendChild(style);
    }
    const rules = [];
    for (const token of Object.keys(scopeMap)) {
      rules.push(selector + "{" + "--" + token + ":" + scopeMap[token] + "}");
    }
    style.textContent = rules.join("\n");
    return;
  }
  frame.contentDocument.documentElement.style.setProperty("--" + name, value);
}

function toast(message) {
  let bar = document.getElementById("toast");
  if (!bar) {
    bar = document.createElement("div");
    bar.id = "toast";
    document.body.append(bar);
  }
  bar.textContent = message;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { bar.remove(); }, 5000);
}

function schedule(name, value) {
  pending = { name: name, value: value };
  document.getElementById("dirty").classList.add("on");
  clearTimeout(timer);
  timer = setTimeout(flush, SETTLE_MS);
}

async function flush() {
  if (!pending) return;
  const change = pending;
  pending = null;
  clearTimeout(timer);
  await commit(change.name, change.value);
}

async function commit(name, value) {
  const change = { name: name, value: value };
  if (state.picked) change.selector = state.picked;
  try {
    const response = await fetch("/__tune/set", { method: "POST",
      headers: { "Content-Type": "application/json" }, body: JSON.stringify(change) });
    const payload = await response.json();
    if (!response.ok) return revert(change, payload.error);
    lastRevision = payload.revision || lastRevision;
    Object.assign(state, payload);
    document.getElementById("dirty").classList.remove("on");
    syncDerived();
    renderChips();
    syncButtons();
    return payload;
  } catch (error) {
    offline();
  }
}

function revert(change, message) {
  const token = state.tokens.find((t) => t.name === change.name);
  if (token) {
    applyPreview(token.name, token.value);
    const box = document.querySelector('[data-name="' + token.name + '"]');
    if (box) box.value = token.value;
  }
  document.getElementById("dirty").classList.remove("on");
  toast(message || "that value was refused");
}

function offline() {
  document.getElementById("controls").style.opacity = "0.4";
  document.querySelectorAll("#controls input").forEach((el) => { el.disabled = true; });
  toast("the server stopped; reopen tune.py serve");
}

async function poll() {
  try {
    const value = await (await fetch("/__tune_rev", { cache: "no-store" })).text();
    if (lastRevision && value !== lastRevision) banner();
    lastRevision = lastRevision || value;
  } catch (error) {
    offline();
  }
}

function banner(payload) {
  if (document.getElementById("banner")) return;
  const bar = document.createElement("div");
  bar.id = "banner";
  bar.textContent = "file changed on disk - take the new values";
  bar.onclick = () => { bar.remove(); load(); };
  document.body.append(bar);
}

function colourParts(value) {
  const text = String(value || "").trim();
  const match = /^rgba?\(\s*([\d.]+)\s*,\s*([\d.]+)\s*,\s*([\d.]+)\s*(?:,\s*([\d.]+)\s*)?\)$/i.exec(text);
  if (match) {
    const toHex = (n) => Math.max(0, Math.min(255, Math.round(Number(n))))
      .toString(16).padStart(2, "0");
    return {
      hex: "#" + toHex(match[1]) + toHex(match[2]) + toHex(match[3]),
      alpha: match[4] === undefined ? 1 : Number(match[4])
    };
  }
  return { hex: text, alpha: 1 };
}

function hexToHsl(hex) {
  if (typeof hex !== "string") return null;
  const h = hex.trim();
  if (!/^#([0-9a-fA-F]{3}|[0-9a-fA-F]{6})$/.test(h)) return null;
  let full = h;
  if (full.length === 4) {
    full = "#" + full[1] + full[1] + full[2] + full[2] + full[3] + full[3];
  }
  const r = parseInt(full.slice(1, 3), 16) / 255;
  const g = parseInt(full.slice(3, 5), 16) / 255;
  const b = parseInt(full.slice(5, 7), 16) / 255;
  const max = Math.max(r, g, b);
  const min = Math.min(r, g, b);
  const light = (max + min) / 2;
  let hue = 0;
  let sat = 0;
  if (max !== min) {
    const d = max - min;
    sat = light > 0.5 ? d / (2 - max - min) : d / (max + min);
    if (max === r) hue = ((g - b) / d) % 6;
    else if (max === g) hue = (b - r) / d + 2;
    else hue = (r - g) / d + 4;
    hue *= 60;
    if (hue < 0) hue += 360;
  }
  return { h: hue, s: sat, l: light };
}

function hslToHex(h, s, l) {
  const hue = ((h % 360) + 360) % 360;
  const c = (1 - Math.abs(2 * l - 1)) * s;
  const x = c * (1 - Math.abs((hue / 60) % 2 - 1));
  const m = l - c / 2;
  let r = 0, g = 0, b = 0;
  const sector = Math.floor(hue / 60) % 6;
  if (sector === 0) { r = c; g = x; b = 0; }
  else if (sector === 1) { r = x; g = c; b = 0; }
  else if (sector === 2) { r = 0; g = c; b = x; }
  else if (sector === 3) { r = 0; g = x; b = c; }
  else if (sector === 4) { r = x; g = 0; b = c; }
  else { r = c; g = 0; b = x; }
  const toHex = (v) => {
    const n = Math.round((v + m) * 255);
    return (n < 0 ? 0 : n > 255 ? 255 : n).toString(16).padStart(2, "0");
  };
  return "#" + toHex(r) + toHex(g) + toHex(b);
}

function currentValue(token, input) {
  if (!token) return input.value;
  const role = (input && input.dataset && input.dataset.role) || (input && input.role) || (token && token.role) || "";
  if (token.kind === "colour") {
    const base = hexToHsl(token.value);
    if (role === "lightness") {
      if (!base) return "";
      return hslToHex(base.h, base.s, Number(input.value) / 100);
    }
    if (role === "alpha") {
      if (!base) return "";
      let hex = String(token.value).trim();
      if (hex.length === 4) {
        hex = "#" + hex[1] + hex[1] + hex[2] + hex[2] + hex[3] + hex[3];
      }
      const r = parseInt(hex.slice(1, 3), 16);
      const g = parseInt(hex.slice(3, 5), 16);
      const b = parseInt(hex.slice(5, 7), 16);
      const a = Number(input.value);
      const aStr = a.toFixed(3).replace(/0+$/, "").replace(/\.$/, "");
      return "rgba(" + r + ", " + g + ", " + b + ", " + aStr + ")";
    }
    return input.value;
  }
  if (token.kind === "length" || token.kind === "lengths") {
    const boxes = Array.prototype.slice.call(
      document.querySelectorAll('input[data-name="' + token.name + '"]'));
    for (const box of boxes) {
      if (!box.value || isNaN(parseFloat(box.value))) return "";
    }
    if (token.kind === "lengths") {
      return boxes.map((box) => box.value + (token.unit || "")).join(" ");
    }
    return input.value + (token.unit || "");
  }
  return input.value;
}

function wireInputs(host) {
  for (const input of host.querySelectorAll("input")) {
    const name = input.dataset.name;
    input.addEventListener("input", function () {
      const token = state.tokens.find((t) => t.name === name);
      if (!token) return;
      const value = currentValue(token, input);
      if (value === "") return;
      applyPreview(name, value);
      schedule(name, value);
    });
    input.addEventListener("change", function () {
      if (input.type === "color") flush();
    });
    input.addEventListener("blur", function () { flush(); });
    input.addEventListener("keydown", function (e) {
      if (e.key === "Enter" && (input.type === "number" || input.type === "text")) flush();
    });
  }
}

async function action(name) {
  try {
    const response = await fetch("/__tune/action", { method: "POST",
      headers: { "Content-Type": "application/json" }, body: JSON.stringify({ action: name }) });
    const payload = await response.json();
    if (!response.ok) {
      toast(payload.error);
      return;
    }
    if (name === "gaps") {
      const count = payload && payload.gaps ? payload.gaps.length : 0;
      toast(String(count));
      return;
    }
    await load();
  } catch (error) {
    offline();
  }
}

function selectorFor(el) {
  const doc = el.ownerDocument || document;
  const classes = Array.from(el.classList || []);
  if (classes.length === 1 && doc.querySelectorAll("." + classes[0]).length === 1) {
    return "." + classes[0];
  }
  if (el.id && doc.querySelectorAll("#" + el.id).length === 1) return "#" + el.id;
  const path = [];
  let node = el;
  for (let depth = 0; node && depth < 4; depth++) {
    const anchor = Array.from(node.classList || []).find(
      (name) => doc.querySelectorAll("." + name).length === 1);
    if (anchor) return path.length ? "." + anchor + " " + path.join(" > ") : "." + anchor;
    const siblings = node.parentElement ? Array.from(node.parentElement.children) : [];
    path.unshift(node.tagName.toLowerCase() + ":nth-of-type(" + (siblings.indexOf(node) + 1) + ")");
    node = node.parentElement;
  }
  return null;
}

function previewDocument() {
  const frame = document.getElementById("preview");
  return frame ? frame.contentDocument : null;
}

function pickTarget(e) {
  const doc = previewDocument();
  if (doc && doc.elementFromPoint && typeof e.clientX === "number" && typeof e.clientY === "number") {
    const el = doc.elementFromPoint(e.clientX, e.clientY);
    if (el) return el;
  }
  return e.target;
}

function setOutline(el) {
  if (state.outlined && state.outlined.style) {
    state.outlined.style.outline = "";
  }
  if (el && el.style) {
    el.style.outline = "2px solid #1f7ae0";
    state.outlined = el;
  } else {
    state.outlined = null;
  }
}

function onPickMove(e) {
  setOutline(pickTarget(e));
}

function onPickClick(e) {
  if (e && e.preventDefault) e.preventDefault();
  if (e && e.stopPropagation) e.stopPropagation();
  const target = pickTarget(e);
  const sel = target ? selectorFor(target) : null;
  if (!sel) {
    toast("no unique selector for that element");
    return;
  }
  state.picked = sel;
  renderChips();
  pick();
  hint("Controls now change " + sel + " only. Press x on the chip to stop.");
}

function onPickKeydown(e) {
  if (e && e.key === "Escape") pick();
}

function derivedLabel(token) {
  return "← " + token.from + " " + token.mix + "% · " + token.value;
}

function syncDerived() {
  for (const token of state.tokens || []) {
    if (!token.from) continue;
    for (const box of document.querySelectorAll('.value.derived[data-name="' + token.name + '"]')) {
      box.textContent = derivedLabel(token);
    }
  }
}

function focusPreview(on) {
  document.body.classList.toggle("focus", on === undefined ? !document.body.classList.contains("focus") : on);
  const button = document.getElementById("focus");
  if (button) button.textContent = document.body.classList.contains("focus") ? "Back to controls" : "Focus preview";
}

function hint(text) {
  const bar = document.getElementById("pickHint");
  if (!bar) return;
  bar.textContent = text || "";
  bar.classList.toggle("on", Boolean(text));
}

function pick() {
  state.picking = !state.picking;
  const btn = document.getElementById("pick");
  if (btn) btn.classList.toggle("on", state.picking);
  const doc = previewDocument();
  if (state.picking) {
    if (doc) {
      doc.addEventListener("mousemove", onPickMove, true);
      doc.addEventListener("click", onPickClick, true);
    }
    document.addEventListener("keydown", onPickKeydown);
    if (!state.picked) hint("Click any element in the preview. Esc cancels.");
  } else {
    if (doc) {
      doc.removeEventListener("mousemove", onPickMove, true);
      doc.removeEventListener("click", onPickClick, true);
    }
    document.removeEventListener("keydown", onPickKeydown);
    if (state.outlined && state.outlined.style) state.outlined.style.outline = "";
    state.outlined = null;
    if (!state.picked) hint("");
  }
}

function matchesInPreview(selector) {
  try {
    const doc = previewDocument();
    if (!doc || typeof doc.querySelectorAll !== "function") return false;
    return doc.querySelectorAll(selector).length > 0;
  } catch (err) {
    return false;
  }
}

function renderChips() {
  const host = document.getElementById("chips");
  if (!host) return;
  host.textContent = "";
  const items = [];
  if (state.picked) items.push({ selector: state.picked, picked: true });
  for (const scope of state.scopes || []) {
    if (!items.some((item) => item.selector === scope.selector)) items.push({ selector: scope.selector });
  }
  for (const item of items) {
    if (!matchesInPreview(item.selector)) {
      const stale = document.createElement("div");
      stale.className = "chip stale";
      stale.title = "no match";
      stale.textContent = item.selector;
      host.append(stale);
      continue;
    }
    const chip = document.createElement("div");
    chip.className = "chip";
    if (item.picked) {
      const label = document.createElement("span");
      label.textContent = "tuning " + item.selector;
      const clear = document.createElement("span");
      clear.textContent = "\u00d7";
      clear.onclick = () => {
        if (state.picked === item.selector) {
          state.picked = null;
          hint("");
        }
        if (scopeSel === item.selector) {
          const frame = document.getElementById("preview");
          const doc = frame ? frame.contentDocument : null;
          if (doc) {
            const style = doc.getElementById("tune-scope");
            if (style) style.textContent = "";
          }
          scopeSel = null;
          scopeMap = null;
        }
        renderChips();
      };
      chip.append(label, clear);
    } else {
      const label = document.createElement("span");
      label.textContent = item.selector;
      const unscope = document.createElement("span");
      unscope.textContent = "unscope";
      unscope.onclick = () => {
        fetch("/__tune/action", { method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ action: "unscope", selector: item.selector }) })
          .then(() => load())
          .catch(() => {});
      };
      chip.append(label, unscope);
    }
    host.append(chip);
  }
}

function start() {
  document.getElementById("filter").addEventListener("input", render);
  const focusButton = document.getElementById("focus");
  if (focusButton) focusButton.onclick = () => focusPreview();
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && document.body.classList.contains("focus")) focusPreview(false);
    if (e.key === "f" && !/^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName)) focusPreview();
  });
  document.getElementById("preview").src = "/" + (window.location.hash || "");
  const undo = document.getElementById("undo");
  const reset = document.getElementById("reset");
  undo.onclick = () => action("undo");
  reset.onclick = () => action("reset");
  document.getElementById("finalize").onclick = () => action("finalize");
  document.getElementById("gaps").onclick = () => action("gaps");
  const pickBtn = document.getElementById("pick");
  if (pickBtn) pickBtn.onclick = () => pick();
  syncButtons();
  setInterval(poll, 2000);
  load();
}

if (typeof document !== "undefined" && document.getElementById && document.getElementById("groups")) start();
</script>
</body></html>"""


AMEND_HTML = r"""<!-- __tune_amend -->
<style>
.tune-amend{position:fixed;right:16px;bottom:16px;z-index:2147483647;display:flex;flex-direction:column;align-items:flex-end;gap:8px;font:13px/1.4 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;color:#fff}
.tune-amend *{box-sizing:border-box}
.tune-amend button{font:inherit;border:0;margin:0;cursor:pointer}
.tune-amend .tune-amend-pill{height:36px;padding:0 14px;border-radius:999px;color:#fff;background:rgba(10,10,10,.86);box-shadow:0 0 0 1px rgba(255,255,255,.1) inset,0 8px 24px rgba(0,0,0,.28);backdrop-filter:blur(12px) saturate(1.4);-webkit-backdrop-filter:blur(12px) saturate(1.4)}
.tune-amend-pill:hover{background:rgba(10,10,10,.94)}
.tune-amend-pill:focus-visible,.tune-amend-panel button:focus-visible,.tune-amend-panel textarea:focus-visible{outline:2px solid rgba(255,255,255,.55);outline-offset:2px}
.tune-amend-panel{width:min(360px,calc(100vw - 32px));padding:12px;border-radius:14px;background:rgba(10,10,10,.92);box-shadow:0 0 0 1px rgba(255,255,255,.1) inset,0 18px 48px rgba(0,0,0,.38);backdrop-filter:blur(16px) saturate(1.4);-webkit-backdrop-filter:blur(16px) saturate(1.4)}
.tune-amend-panel[hidden]{display:none}
.tune-amend-panel label{display:block;margin:0 0 6px;font-weight:600}
.tune-amend-panel textarea{display:block;width:100%;min-height:92px;resize:vertical;padding:8px 10px;border-radius:8px;border:1px solid rgba(255,255,255,.16);background:rgba(255,255,255,.06);color:#fff;font:inherit;font-size:12px;line-height:1.45}
.tune-amend-panel textarea::placeholder{color:rgba(255,255,255,.42)}
.tune-amend-screen{margin:8px 0 10px;color:rgba(255,255,255,.55);font-size:11px;font-variant-numeric:tabular-nums;word-break:break-all}
.tune-amend-actions{display:flex;gap:8px;align-items:center}
.tune-amend .tune-amend-copy{height:32px;padding:0 12px;border-radius:8px;background:#fff;color:#111;font-weight:600}
.tune-amend .tune-amend-copy:disabled{opacity:.45;cursor:not-allowed}
.tune-amend .tune-amend-close{height:32px;padding:0 8px;background:transparent;color:rgba(255,255,255,.65)}
.tune-amend-status{margin:8px 0 0;min-height:1.2em;color:rgba(255,255,255,.65);font-size:11px}
.tune-amend-fallback{display:block;width:100%;margin-top:8px;min-height:120px;padding:8px;border-radius:8px;border:1px solid rgba(255,255,255,.16);background:rgba(255,255,255,.06);color:#fff;font:11px/1.4 ui-monospace,SFMono-Regular,Menlo,monospace;resize:vertical}
.tune-amend-fallback[hidden]{display:none}
@media print{.tune-amend{display:none!important}}
</style>
<div class="tune-amend" data-tune-amend>
  <div class="tune-amend-panel" id="tune-amend-panel" hidden>
    <label for="tune-amend-note">What should change?</label>
    <textarea id="tune-amend-note" placeholder="Name the screen and the element. For example: move the total above the line-item table."></textarea>
    <p class="tune-amend-screen">Screen: <span data-tune-amend-screen></span></p>
    <div class="tune-amend-actions">
      <button class="tune-amend-copy" type="button" data-tune-amend-copy disabled>Copy prompt</button>
      <button class="tune-amend-close" type="button" data-tune-amend-close>Close</button>
    </div>
    <p class="tune-amend-status" role="status" aria-live="polite"></p>
    <textarea class="tune-amend-fallback" hidden readonly aria-label="Copied prompt"></textarea>
  </div>
  <button class="tune-amend-pill" type="button" aria-expanded="false" aria-controls="tune-amend-panel">Amend</button>
</div>
<script>
(function () {
  const root = document.querySelector('[data-tune-amend]');
  if (!root || root.dataset.ready) return;
  root.dataset.ready = '1';
  const pill = root.querySelector('.tune-amend-pill');
  const panel = root.querySelector('.tune-amend-panel');
  const note = root.querySelector('#tune-amend-note');
  const copy = root.querySelector('[data-tune-amend-copy]');
  const close = root.querySelector('[data-tune-amend-close]');
  const status = root.querySelector('.tune-amend-status');
  const screenLine = root.querySelector('[data-tune-amend-screen]');
  const fallback = root.querySelector('.tune-amend-fallback');

  function screenText() { return location.pathname + location.hash; }
  function setStatus(text) { status.textContent = text; }
  function syncCopy() { copy.disabled = !note.value.trim(); }
  function showScreen() { screenLine.textContent = screenText(); }

  function openPanel() {
    panel.hidden = false;
    pill.setAttribute('aria-expanded', 'true');
    showScreen();
    syncCopy();
    setStatus('');
    note.focus();
  }
  function closePanel() {
    panel.hidden = true;
    pill.setAttribute('aria-expanded', 'false');
    pill.focus();
  }

  function copyText(text) {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      return navigator.clipboard.writeText(text);
    }
    return Promise.reject(new Error('clipboard unavailable'));
  }
  function legacyCopy(text) {
    const area = document.createElement('textarea');
    area.value = text;
    area.style.position = 'fixed';
    area.style.top = '-1000px';
    area.style.opacity = '0';
    document.body.appendChild(area);
    area.focus();
    area.select();
    const ok = document.execCommand('copy');
    area.remove();
    if (!ok) throw new Error('copy failed');
  }
  async function copyPrompt() {
    const text = note.value.trim();
    if (!text) return;
    copy.disabled = true;
    setStatus('Building the prompt...');
    try {
      const response = await fetch('/__tune/amend', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ note: text, screen: screenText() })
      });
      const payload = await response.json().catch(function () { return {}; });
      if (!response.ok) throw new Error(payload.error || 'the server answered ' + response.status);
      try {
        await copyText(payload.prompt);
      } catch (err) {
        try {
          legacyCopy(payload.prompt);
        } catch (err2) {
          fallback.value = payload.prompt;
          fallback.hidden = false;
          fallback.focus();
          fallback.select();
          setStatus('Copy failed. Select the prompt below and copy it by hand.');
          copy.disabled = !note.value.trim();
          return;
        }
      }
      setStatus('Copied. Paste it into the agent.');
    } catch (err) {
      setStatus(err.message || 'The server did not answer. Restart tune.py serve.');
    }
    copy.disabled = !note.value.trim();
  }

  pill.addEventListener('click', openPanel);
  close.addEventListener('click', closePanel);
  note.addEventListener('input', syncCopy);
  copy.addEventListener('click', copyPrompt);
  root.addEventListener('keydown', function (e) {
    e.stopPropagation();
    if (e.key === 'Escape') { e.preventDefault(); closePanel(); }
  });
  root.addEventListener('keyup', function (e) { e.stopPropagation(); });
  window.addEventListener('hashchange', function () { if (!panel.hidden) showScreen(); });
})();
</script>
"""


def cmd_serve(path, args, tokens_option=None):
    try:
        port = int(args[0]) if args else 8000
    except ValueError:
        raise TuneError("serve takes a port number, got %r" % args[0])
    token_error = None
    try:
        token_file = find_token_file(path, tokens_option)
    except TuneError as exc:
        token_file = None
        token_error = str(exc)
    root = os.path.dirname(os.path.abspath(path)) or "."
    page = os.path.basename(path)

    class Handler(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *a, **kw):
            super().__init__(*a, directory=root, **kw)

        def do_GET(self):
            if self.path.startswith("/__tune/tokens"):
                err = token_error
                if err is None:
                    try:
                        body = json.dumps(tokens_payload(token_file)).encode()
                        self.send_response(200)
                        self.send_header("Content-Type", "application/json")
                        self.send_header("Cache-Control", "no-store")
                        self.send_header("Content-Length", str(len(body)))
                        self.end_headers()
                        self.wfile.write(body)
                        return
                    except TuneError as exc:
                        err = str(exc)
                body = json.dumps({"error": err}).encode()
                self.send_response(409)
                self.send_header("Content-Type", "application/json")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            if self.path.startswith("/__tune_rev"):
                stamp_source = token_file if token_file is not None else path
                body = content_stamp(stamp_source).encode()
                self.send_response(200)
                self.send_header("Content-Type", "text/plain")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            if self.path in ("/__tune", "/__tune/"):
                err = token_error
                if err is None:
                    try:
                        tokens_payload(token_file)
                    except TuneError as exc:
                        err = str(exc)
                if err is None:
                    raw = TUNER_PAGE.encode()
                else:
                    msg = err.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
                    raw = ("<!DOCTYPE html><meta charset='utf-8'>"
                           "<body style='font:14px system-ui;padding:24px'>"
                           "<p>%s</p></body>" % msg).encode()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)
                return
            if self.path in ("/", "/" + page):
                body = read(path)
                if "__tune_amend" not in body:
                    body = (body.replace("</body>", AMEND_HTML + "\n</body>")
                            if "</body>" in body else body + AMEND_HTML)
                if "__tune_rev" not in body:
                    inject = ("<script>setInterval(function(){if(window.top&&window.top!==window)return;"
                              "fetch('/__tune_rev',{cache:'no-store'})"
                              ".then(function(r){return r.text()})"
                              ".then(function(v){var moved=window.__tuneRev&&v!==window.__tuneRev;"
                              "window.__tuneRev=v;if(moved){location.reload()}})},700)</script>")
                    body = body.replace("</body>", inject + "\n</body>") if "</body>" in body else body + inject
                raw = body.encode()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)
                return
            super().do_GET()

        def send_json(self, status, obj):
            raw = json.dumps(obj).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_POST(self):
            length = int(self.headers.get("Content-Length") or 0)
            try:
                body = json.loads(self.rfile.read(length) or b"{}")
            except ValueError:
                return self.send_json(400, {"error": "the request body is not json"})
            if not isinstance(body, dict):
                body = {}
            try:
                if self.path.startswith("/__tune/amend"):
                    if token_file is None:
                        raise TuneError(token_error)
                    prompt = amend_prompt(path, token_file, body.get("note"),
                                          body.get("screen"))
                    return self.send_json(200, {"prompt": prompt})
                if self.path.startswith("/__tune/set"):
                    if token_file is None:
                        raise TuneError(token_error)
                    changed = apply_set(token_file, body.get("name"), body.get("value"),
                                        body.get("selector"))
                    payload = tokens_payload(token_file)
                    payload["changed"] = changed
                    return self.send_json(200, payload)
                if self.path.startswith("/__tune/action"):
                    if token_file is None:
                        raise TuneError(token_error)
                    return self.send_json(200, run_action(token_file, body.get("action"), body))
            except TuneError as exc:
                return self.send_json(400, {"error": str(exc)})
            return self.send_json(404, {"error": "no such route"})

        def log_message(self, *a):
            pass

    print("serving %s at http://localhost:%d/%s  (ctrl-c to stop)" % (root, port, page))
    print("edit tokens from another terminal; the page reloads itself")

    class Server(socketserver.ThreadingTCPServer):
        allow_reuse_address = True          # restart straight after ctrl-c
        daemon_threads = True

    with Server(("127.0.0.1", port), Handler) as httpd:
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\nstopped")


COMMANDS = {
    "list": cmd_list,
    "set": cmd_set,
    "shade": cmd_shade,
    "alpha": cmd_alpha,
    "comp": cmd_comp,
    "scope": cmd_scope,
    "unscope": cmd_unscope,
    "gaps": cmd_gaps,
    "copy": cmd_copy,
    "serve": cmd_serve,
    "diff": cmd_diff,
    "undo": cmd_undo,
    "reset": cmd_reset,
    "finalize": cmd_finalize,
}


def main(argv):
    args = argv[1:]
    explicit = None
    tokens_option = None
    rest = []
    i = 0
    while i < len(args):
        if args[i] == "--file" and i + 1 < len(args):
            explicit = args[i + 1]
            i += 2
        elif args[i] == "--tokens" and i + 1 < len(args):
            tokens_option = args[i + 1]
            i += 2
        else:
            rest.append(args[i])
            i += 1
    args = rest
    if not args or args[0] in ("-h", "--help", "help"):
        print(__doc__.strip())
        return 0
    command = args[0]
    if command not in COMMANDS:
        print("unknown command %r\n\n%s" % (command, __doc__.strip()))
        return 2
    try:
        path = find_file(explicit)
        if command == "serve":
            return int(cmd_serve(path, args[1:], tokens_option) or 0)
        if command == "copy":
            return int(cmd_copy(path, args[1:]) or 0)
        token_path = find_token_file(path, tokens_option)
        return int(COMMANDS[command](token_path, args[1:]) or 0)
    except TuneError as exc:
        print("tune: %s" % exc, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
