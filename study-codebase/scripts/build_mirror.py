#!/usr/bin/env python3
"""build_mirror.py — convert a finished study.html into the study.md mirror.

Usage: python3 scripts/build_mirror.py <study.html> [output.md]

Reads the interactive study doc (built from assets/template.html), extracts
the <main id="content"> region, and writes a portable Markdown mirror:
  - sections          -> ## headings, <details class="doc-block"> -> ### headings
  - citation chips    -> [label](vscode://file/{REPO_ROOT}/relpath:line)
  - mermaid divs      -> ```mermaid fenced blocks
  - tables, lists     -> GFM tables, bullet/numbered lists
  - code blocks       -> fenced blocks
  - .diagram-cites    -> a bullet list of vscode:// links right after the mermaid fence

The mirror is GENERATED — never hand-edit it; re-run after any HTML change.

Requires: python3 (stdlib only).
"""

import os
import re
import sys
from html.parser import HTMLParser

SKIP_TAGS = {"script", "style", "nav", "input", "label"}
# Inline marker pushed/popped symmetrically so nested emphasis survives.
INLINE_MARKERS = {"strong": "**", "em": "*", "b": "**", "i": "*", "code": "`", "kbd": "`"}


def collapse(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


class Converter(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out: list[str] = []
        self.buf: list[str] = []          # inline content accumulator
        self.skip_stack: list[str] = []   # tag stack of subtrees to ignore entirely
        self.swallow: list[str] = []      # tag stack whose content we consume (cite chips)
        self.inline_stack: list[tuple] = []  # (tag, marker_or_href)
        self.list_stack: list[str] = []   # 'ul' | 'ol' per open list
        self.li_ctx: dict | None = None   # {'prefix': str} for the open <li>
        self.heading_level = 0            # 2 or 3 while collecting a heading
        self.summary_mode = False
        self.bq_depth = 0
        self.in_code = False
        self.code_lang = ""
        self.code_lines: list[str] = []
        self.in_mermaid = False
        self.mermaid_lines: list[str] = []
        self.in_table = False
        self.table_rows: list[list[str]] = []
        self.cur_row: list[str] = []
        self.cell_buf: list[str] = []

    # ---- helpers ---------------------------------------------------------
    def blank(self) -> None:
        if self.out and self.out[-1] != "":
            self.out.append("")

    def ensure_blank_before(self) -> None:
        """Tight lists leave no trailing blank; force one before the next block."""
        if self.out and self.out[-1] != "":
            self.out.append("")

    def flush(self) -> None:
        """Flush the inline buffer as one paragraph (list item / blockquote aware)."""
        text = collapse("".join(self.buf))
        self.buf = []
        if not text:
            return
        lines = text.split("\n")
        if self.li_ctx:
            prefix = self.li_ctx["prefix"]
            pad = " " * len(prefix)
            self.out.append(prefix + lines[0])
            for ln in lines[1:]:
                self.out.append(pad + ln)
            return  # no blank line after list items — keeps lists tight
        if self.bq_depth:
            for ln in lines:
                self.out.append("> " + ln)
        else:
            self.ensure_blank_before()
            self.out.append(text)
        self.blank()

    def emit_heading(self) -> None:
        text = collapse("".join(self.buf))
        self.buf = []
        if text:
            self.ensure_blank_before()
            self.out.append("#" * self.heading_level + " " + text)
            self.blank()
        self.heading_level = 0

    def emit_code_block(self) -> None:
        text = "".join(self.code_lines)
        text = "\n".join(ln.rstrip() for ln in text.split("\n")).strip("\n")
        self.code_lines = []
        self.in_code = False
        if text:
            self.ensure_blank_before()
            self.out.append("```" + self.code_lang)
            self.out.append(text)
            self.out.append("```")
            self.blank()
        self.code_lang = ""

    def emit_mermaid(self) -> None:
        text = "".join(self.mermaid_lines)
        text = "\n".join(ln.rstrip() for ln in text.split("\n")).strip()
        self.mermaid_lines = []
        self.in_mermaid = False
        if text:
            self.ensure_blank_before()
            self.out.append("```mermaid")
            self.out.append(text)
            self.out.append("```")
            self.blank()

    def emit_table(self) -> None:
        rows = [r for r in self.table_rows if r]
        self.table_rows = []
        self.in_table = False
        if not rows:
            return
        rows_out = []
        for i, row in enumerate(rows):
            cells = [c.replace("|", "\\|") for c in row]
            rows_out.append("| " + " | ".join(cells) + " |")
            if i == 0:
                rows_out.append("|" + "---|" * len(row))
        self.ensure_blank_before()
        self.out.extend(rows_out)
        self.blank()

    def cite_link(self, attrs) -> str:
        d = dict(attrs)
        rel = d.get("data-relpath", "")
        line = d.get("data-line", "")
        label = d.get("data-label") or (rel + (":" + line if line else ""))
        url = "vscode://file/{REPO_ROOT}/" + rel.lstrip("/")
        if line:
            url += ":" + line
        return f"[{label}]({url})"

    # ---- html.parser callbacks -------------------------------------------
    def handle_starttag(self, tag, attrs):
        classes = set()
        tag_id = ""
        for k, v in attrs:
            if k == "class":
                classes.update(v.split())
            elif k == "id":
                tag_id = v

        # swallow citation chips entirely, emitting the markdown link
        if tag == "a" and "cite" in classes:
            link = self.cite_link(attrs)
            if self.in_code:
                self.code_lines.append(dict(attrs).get("data-label", ""))
            else:
                self._write_inline(link)
            self.swallow.append("a")
            return
        if self.swallow:
            self.swallow.append(tag)
            return
        if tag in ("script", "style", "nav", "label") or (
            tag == "div" and tag_id in ("root-config", "no-results")
        ):
            self.skip_stack.append(tag)
            return
        if self.skip_stack:
            return

        # block-level starts -------------------------------------------------
        if tag == "h2" or tag == "h3":
            self.flush()
            self.heading_level = 2 if tag == "h2" else 3
            return
        if tag == "summary":
            self.flush()
            self.summary_mode = True
            return
        if tag == "p":
            self.flush()
            return
        if tag == "blockquote":
            self.flush()
            self.bq_depth += 1
            return
        if tag in ("ul", "ol"):
            self.flush()
            self.list_stack.append(tag)
            return
        if tag == "li":
            self.flush()
            self.li_ctx = None
            depth = len(self.list_stack)
            indent = "  " * (depth - 1) if depth else ""
            kind = self.list_stack[-1] if self.list_stack else "ul"
            if kind == "ol":
                # restart numbering per list; fine for short study lists
                self.li_ctx = {"prefix": indent + "1. "}
            else:
                self.li_ctx = {"prefix": indent + "- "}
            return
        if tag == "table":
            self.flush()
            self.in_table = True
            return
        if tag == "tr":
            if self.in_table:
                self.cur_row = []
            return
        if tag in ("td", "th"):
            if self.in_table:
                self.cell_buf = []
            return
        if tag == "pre":
            if "mermaid" in classes:
                self.flush()
                self.in_mermaid = True
            else:
                self.flush()
                self.in_code = True
                self.code_lang = ""
            return
        if tag == "code":
            if self.in_code:
                if not self.code_lang:
                    for k, v in attrs:
                        if k == "class":
                            for cls in v.split():
                                if cls.startswith("language-"):
                                    self.code_lang = cls[len("language-"):]
                                    break
                return
            # inline <code> falls through to the inline-marker handling below
        if tag == "div" and "mermaid" in classes:
            self.flush()
            self.in_mermaid = True
            return
        if tag == "hr":
            self.flush()
            return

        # inline starts ------------------------------------------------------
        if tag in INLINE_MARKERS:
            marker = INLINE_MARKERS[tag]
            if self.in_cell_target():
                self.cell_buf.append(marker)
            else:
                self.buf.append(marker)
            self.inline_stack.append((tag, marker))
            return
        if tag == "a":
            href = dict(attrs).get("href", "")
            if self.in_cell_target():
                self.cell_buf.append("[")
            else:
                self.buf.append("[")
            self.inline_stack.append(("a", href))
            return
        if tag == "img":
            d = dict(attrs)
            md = f"![{d.get('alt', '')}]({d.get('src', '')})"
            self._write_inline(md)
            return
        if tag == "br":
            self._write_inline(" ")
            return
        # unknown tags: keep their text (span, details, section, ...)

    def _write_inline(self, text: str) -> None:
        if self.in_cell_target():
            self.cell_buf.append(text)
        else:
            self.buf.append(text)

    def in_cell_target(self) -> bool:
        return self.in_table and self.cur_row is not None and not self.in_code

    def handle_endtag(self, tag):
        if self.swallow:
            if tag == self.swallow[-1]:
                self.swallow.pop()
            return
        if self.skip_stack:
            if tag == self.skip_stack[-1]:
                self.skip_stack.pop()
            return

        if tag == "h2" or tag == "h3":
            self.emit_heading()
            return
        if tag == "summary":
            text = collapse("".join(self.buf))
            self.buf = []
            if text:
                self.out.append("### " + text)
                self.blank()
            self.summary_mode = False
            return
        if tag == "p":
            self.flush()
            return
        if tag == "blockquote":
            self.flush()
            self.bq_depth = max(0, self.bq_depth - 1)
            return
        if tag == "ul" or tag == "ol":
            self.flush()
            if self.list_stack:
                self.list_stack.pop()
            self.li_ctx = None
            return
        if tag == "li":
            self.flush()
            self.li_ctx = None
            return
        if tag == "table":
            self.emit_table()
            return
        if tag == "tr":
            if self.in_table and self.cur_row is not None:
                self.table_rows.append(self.cur_row)
            return
        if tag in ("td", "th"):
            if self.in_table:
                self.cur_row.append(collapse("".join(self.cell_buf)))
                self.cell_buf = []
            return
        if tag == "pre":
            if self.in_mermaid:
                self.emit_mermaid()
            elif self.in_code:
                self.emit_code_block()
            return
        if tag == "div" and self.in_mermaid:
            self.emit_mermaid()
            return

        if self.inline_stack:
            top_tag, marker = self.inline_stack.pop()
            if top_tag == tag:
                if tag == "a":
                    close = f"]({marker})" if marker else "]()"
                else:
                    close = marker
                self._write_inline(close)

    def handle_data(self, data):
        if self.swallow:
            return
        if self.skip_stack:
            return
        if self.in_mermaid:
            self.mermaid_lines.append(data)
        elif self.in_code:
            self.code_lines.append(data)
        else:
            self._write_inline(data)

    def render(self) -> str:
        self.flush()
        body = "\n".join(self.out).strip() + "\n"
        title = self.title
        if title.startswith("Study: "):
            title = title[len("Study: "):]
        header = (
            "# Study: {title}\n\n"
            "> File links use `vscode://file/{{REPO_ROOT}}/...` — replace `{{REPO_ROOT}}` with\n"
            "> this repo's absolute path on your machine (find-and-replace works well) to\n"
            "> make them clickable in editors/apps that support the vscode: URI scheme\n"
            "> (e.g. VS Code, Obsidian with a URL handler).\n"
            ">\n"
            "> Generated from `study.html` by `scripts/build_mirror.py` — do not hand-edit.\n\n"
        )
        return header.format(title=title) + body


def convert_file(src: str, dst: str | None = None) -> str:
    if dst is None:
        dst = os.path.splitext(src)[0] + ".md"
    with open(src, encoding="utf-8") as f:
        html_text = f.read()
    m = re.search(r'<main id="content">(.*?)</main>', html_text, re.S)
    if not m:
        print(f"error: no <main id=\"content\"> found in {src}", file=sys.stderr)
        sys.exit(1)
    tm = re.search(r"<title>(.*?)</title>", html_text, re.S)
    title = collapse(tm.group(1)) if tm else os.path.basename(src)
    title = re.sub(r"<!--.*?-->", "", title).strip()  # drop leftover template tokens
    conv = Converter()
    conv.title = title
    conv.feed(m.group(1))
    conv.close()
    with open(dst, "w", encoding="utf-8") as f:
        f.write(conv.render())
    return dst


def mirror_answers(study_dir: str) -> list[str]:
    answers_dir = os.path.join(study_dir, "answers")
    if not os.path.isdir(answers_dir):
        return []
    written: list[str] = []
    for name in sorted(os.listdir(answers_dir)):
        if not name.endswith(".html"):
            continue
        src = os.path.join(answers_dir, name)
        if src.endswith(".md"):
            continue
        dst = convert_file(src)
        written.append(dst)
    return written


def main() -> None:
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    src = sys.argv[1]
    dst = sys.argv[2] if len(sys.argv) > 2 else None
    out = convert_file(src, dst)
    print(f"wrote {out}")
    study_dir = os.path.dirname(src) or "."
    for path in mirror_answers(study_dir):
        print(f"wrote {path}")


if __name__ == "__main__":
    main()
