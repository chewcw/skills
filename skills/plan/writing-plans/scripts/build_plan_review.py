#!/usr/bin/env python3
"""Build an offline review page for a split plan directory."""

import hashlib
import html
import os
import re
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path


class ReviewError(Exception):
    """Raised when a plan cannot be turned into a review page."""


def parse_index(text, filename):
    """Parse the plan index header and its Review section."""
    lines = _strip_frontmatter(text).splitlines()
    title = ""
    fields = {}
    summary = ""
    found_summary = False

    for line in lines:
        match = re.match(r"^#\s+(.*?)\s*$", line)
        if match and not title:
            title = match.group(1)
            continue
        match = re.match(r"^\s*\*\*(.+?):\*\*\s*(.*?)\s*$", line)
        if match:
            label = match.group(1).strip()
            value = match.group(2).strip()
            if label not in fields:
                fields[label] = value
            if not found_summary and label.startswith("Summary"):
                summary = value
                found_summary = True

    start = None
    for index, line in enumerate(lines):
        if re.match(r"^##\s+Review\s*$", line):
            start = index + 1
            break
    if start is None:
        raise ReviewError(f"{filename}: missing ## Review section")

    decision_points = None
    risks = None
    for line in lines[start:]:
        if re.match(r"^#{1,2}\s+", line):
            break
        match = re.match(r"^\s*-\s*\*\*(.+?):\*\*\s*(.*?)\s*$", line)
        if not match:
            continue
        label = match.group(1).strip().lower()
        value = match.group(2).strip()
        if label == "decision points" and decision_points is None:
            decision_points = value
        elif label == "risks" and risks is None:
            risks = value

    if not decision_points:
        raise ReviewError(f"{filename}: empty Decision points")
    if not risks:
        raise ReviewError(f"{filename}: empty Risks")

    return {
        "title": title,
        "fields": fields,
        "summary": summary,
        "review": {
            "decision_points": decision_points,
            "risks": risks,
        },
    }


def parse_task(path):
    """Parse one task Markdown file."""
    task_path = Path(path)
    filename = task_path.name
    text = task_path.read_text(encoding="utf-8")
    lines = _strip_frontmatter(text).splitlines()

    number_match = re.match(r"^(\d+)", filename)
    number = int(number_match.group(1)) if number_match else None
    title = ""
    depends = []
    files = []
    body_lines = []
    in_files = False
    in_fence = False
    found_title = False

    for line in lines:
        if line.strip().startswith("```"):
            in_fence = not in_fence
            in_files = False
            body_lines.append(line)
            continue
        if in_fence:
            body_lines.append(line)
            continue
        match = re.match(r"^#\s*Task\s+\d+\s*:\s*(.*?)\s*$", line)
        if match and not found_title:
            title = match.group(1)
            found_title = True
            continue
        match = re.match(r"^\s*\*\*Depends on:\*\*\s*(.*?)\s*$", line)
        if match:
            depends = [int(value) for value in re.findall(r"\d+", match.group(1))]
            continue
        if re.match(r"^\s*\*\*Files:\*\*\s*$", line):
            in_files = True
            continue
        match = re.match(
            r"^\s*-\s*(Create|Modify|Copy|Test):\s*`([^`]+)`\s*$", line
        )
        if match:
            files.append({"action": match.group(1), "path": match.group(2)})
            continue
        if in_files:
            if not line.strip():
                in_files = False
                continue
            if line.lstrip().startswith("-"):
                continue
            in_files = False
        body_lines.append(line)

    return {
        "number": number,
        "filename": filename,
        "title": title,
        "depends": depends,
        "files": files,
        "body": "\n".join(body_lines).strip(),
    }


def load_plan(plan_dir):
    """Load the index, task files, and their combined source hash."""
    plan_path = Path(plan_dir)
    index_path = plan_path / "00-index.md"
    if not index_path.is_file():
        raise ReviewError("00-index.md: missing file")
    index_text = index_path.read_text(encoding="utf-8")
    index = parse_index(index_text, "00-index.md")

    hasher = hashlib.sha256()
    hasher.update(b"00-index.md")
    hasher.update(index_text.encode("utf-8"))

    task_paths = sorted(
        path
        for path in plan_path.iterdir()
        if path.is_file()
        and path.name != "00-index.md"
        and re.match(r"^\d{2}-.*\.md$", path.name)
    )
    tasks = []
    for task_path in task_paths:
        task_text = task_path.read_text(encoding="utf-8")
        hasher.update(task_path.name.encode("utf-8"))
        hasher.update(task_text.encode("utf-8"))
        tasks.append(parse_task(task_path))

    return index, tasks, hasher.hexdigest()


def validate_svg(text, filename):
    """Validate diagram SVG text and return it unchanged."""
    low = text.lower()
    if "<!doctype" in low:
        raise ReviewError(f"{filename}: DOCTYPE is not allowed")
    if "<!entity" in low:
        raise ReviewError(f"{filename}: ENTITY is not allowed")
    try:
        root = ET.fromstring(text)
    except ET.ParseError as exc:
        raise ReviewError(f"{filename}: invalid SVG") from exc
    for node in root.iter():
        name = node.tag.rsplit("}", 1)[-1].lower()
        if name in {"script", "foreignobject"}:
            raise ReviewError(f"{filename}: {name} element is not allowed")
        for attr, value in node.attrib.items():
            key = attr.rsplit("}", 1)[-1].lower()
            low_value = value.lower()
            if key.startswith("on"):
                raise ReviewError(f"{filename}: event attribute is not allowed")
            if key in {"href", "xlink:href"} and not value.startswith("#"):
                raise ReviewError(f"{filename}: external reference is not allowed")
            if key == "src" or (key == "style" and "url(" in low_value) or "javascript:" in low_value:
                raise ReviewError(f"{filename}: external reference is not allowed")
        if name == "style":
            style_text = (node.text or "").lower()
            if any(tok in style_text for tok in ("@import", "url(", "http://", "https://")):
                raise ReviewError(f"{filename}: external reference is not allowed")
        for content in (node.text or "", node.tail or ""):
            if "javascript:" in content.lower():
                raise ReviewError(f"{filename}: external reference is not allowed")
    return text


def render_task_graph(tasks):
    """Render the task dependency graph as an inline SVG section."""
    node_width = 180
    node_height = 44
    h_gap = 48
    v_gap = 24
    padding = 16

    nodes = {}
    for task in tasks:
        number = task.get("number")
        if number is not None:
            nodes[number] = task

    depths = {}

    def depth_of(number, trail):
        if number in depths:
            return depths[number]
        task = nodes.get(number, {})
        deps = [
            dep
            for dep in task.get("depends", [])
            if dep in nodes and dep != number
        ]
        if not deps or number in trail:
            return 0
        trail.add(number)
        value = 1 + max(depth_of(dep, trail) for dep in deps)
        trail.remove(number)
        depths[number] = value
        return value

    columns = {}
    for number in sorted(nodes):
        depth = depth_of(number, set())
        columns.setdefault(depth, []).append(number)

    positions = {}
    for depth, column in columns.items():
        x = padding + depth * (node_width + h_gap)
        for row, number in enumerate(column):
            y = padding + row * (node_height + v_gap)
            positions[number] = (x, y)

    if positions:
        width = max(x for x, _ in positions.values()) + node_width + padding
        height = max(y for _, y in positions.values()) + node_height + padding
    else:
        width = padding * 2
        height = padding * 2

    lines = []
    for number in sorted(nodes):
        task = nodes[number]
        for dep in task.get("depends", []):
            if dep not in positions or number not in positions:
                continue
            sx, sy = positions[dep]
            tx, ty = positions[number]
            x1 = sx + node_width
            y1 = sy + node_height // 2
            x2 = tx
            y2 = ty + node_height // 2
            lines.append(
                f'<line data-edge="{dep}-{number}" x1="{x1}" y1="{y1}" '
                f'x2="{x2}" y2="{y2}" stroke="#64748b" '
                'stroke-width="2"/>'
            )

    for number in sorted(nodes):
        x, y = positions[number]
        task = nodes[number]
        label = html.escape(
            f"Task {number}: {task.get('title', '')}", quote=True
        )
        lines.append(
            f'<a href="#task-{number}" data-task-link="{number}" '
            f'class="task-node" aria-label="{label}">'
            f'<rect x="{x}" y="{y}" width="{node_width}" '
            f'height="{node_height}" rx="6" fill="#eef2ff" '
            'stroke="#4f46e5"/>'
            f'<text x="{x + node_width // 2}" '
            f'y="{y + node_height // 2 + 5}" text-anchor="middle" '
            f'font-family="sans-serif" font-size="14" '
            f'fill="#1e1b4b">Task {number}</text></a>'
        )

    return (
        '<section id="task-graph" data-source="00-index.md">\n'
        "<h2>Task dependency diagram</h2>\n"
        f'<svg class="task-graph" viewBox="0 0 {width} {height}" '
        'role="img" aria-label="Task dependency diagram">\n'
        + "\n".join(lines)
        + "\n</svg>\n</section>"
    )


def build_html(
    index, tasks, template, plan_name, source_hash, diagram_svg=""
):
    """Render the template with the review sections."""
    tokens = [
        "__PLAN_TITLE__",
        "__PLAN_NAME__",
        "__SOURCE_HASH__",
        "<!--REVIEW_CONTENT-->",
    ]
    for token in tokens:
        if token not in template:
            raise ReviewError(f"template: missing token {token}")

    title = index.get("title", "")
    summary = index.get("summary", "")
    review = index.get("review", {})
    decision_points = review.get("decision_points", "")
    risks = review.get("risks", "")

    summary_section = (
        '<section id="summary" data-source="00-index.md">\n'
        f"<h1>{render_inline(title)}</h1>\n"
        f'<p class="summary">{render_inline(summary)}</p>\n'
        "</section>"
    )
    review_section = (
        '<section id="review" data-source="00-index.md">\n'
        "<h2>Review points</h2>\n"
        '<div class="review-point">\n'
        f"<h3>Decision points</h3>\n<p>{render_inline(decision_points)}</p>\n"
        "</div>\n"
        '<div class="review-point">\n'
        f"<h3>Risks</h3>\n<p>{render_inline(risks)}</p>\n"
        "</div>\n"
        "</section>"
    )

    file_rows = []
    for task in tasks:
        for entry in task.get("files", []):
            action = html.escape(entry.get("action", ""), quote=True)
            path = html.escape(entry.get("path", ""), quote=True)
            number = html.escape(str(task.get("number")), quote=True)
            task_title = render_inline(task.get("title", ""))
            file_rows.append(
                f"<tr><td>Task {number}: {task_title}</td>"
                f"<td>{action}</td><td><code>{path}</code></td></tr>"
            )
    files_section = (
        '<section id="files" data-source="00-index.md">\n'
        "<h2>Files</h2>\n"
        "<table>\n"
        "<thead><tr><th>Task</th><th>Action</th><th>Path</th></tr></thead>\n"
        "<tbody>\n"
        + "\n".join(file_rows)
        + "\n</tbody>\n</table>\n</section>"
    )

    task_cards = []
    for task in tasks:
        number = task.get("number")
        task_title = task.get("title", "")
        filename = task.get("filename", "")
        depends = task.get("depends", [])
        depends_text = ", ".join(str(value) for value in depends) if depends else "none"
        source = html.escape(
            f"Task {number}: {task_title} ({filename})", quote=True
        )
        body = render_body(task.get("body", ""))
        task_cards.append(
            f'<details id="task-{html.escape(str(number), quote=True)}" '
            f'class="task-card" data-source="{source}">\n'
            f"<summary>Task {html.escape(str(number), quote=True)}: "
            f"{render_inline(task_title)}</summary>\n"
            f'<div class="task-body">\n'
            f'<p class="task-depends">Depends on: '
            f"{html.escape(depends_text, quote=True)}</p>\n"
            f"{body}\n"
            "</div>\n</details>"
        )
    tasks_section = (
        '<section id="tasks" data-source="00-index.md">\n'
        "<h2>Tasks</h2>\n"
        + "\n".join(task_cards)
        + "\n</section>"
    )

    graph_section = render_task_graph(tasks)
    sections = [summary_section, review_section, graph_section]
    if diagram_svg:
        sections.append(
            '<section id="change-diagram" '
            'data-source="review-diagram.svg">\n'
            "<h2>Change diagram</h2>\n"
            '<figure class="change-diagram">\n'
            f"{diagram_svg}\n"
            "</figure>\n</section>"
        )
    sections.extend([files_section, tasks_section])
    content = "\n".join(sections)
    replacements = {
        "__PLAN_TITLE__": html.escape(title, quote=True),
        "__PLAN_NAME__": html.escape(str(plan_name), quote=True),
        "__SOURCE_HASH__": html.escape(str(source_hash), quote=True),
        "<!--REVIEW_CONTENT-->": content,
    }
    pattern = "|".join(re.escape(token) for token in tokens)
    return re.sub(pattern, lambda match: replacements[match.group(0)], template)


def build(plan_dir):
    """Build review.html beside the plan files and return its path."""
    plan_path = Path(plan_dir)
    index, tasks, source_hash = load_plan(plan_path)
    diagram_svg = ""
    diagram_path = plan_path / "review-diagram.svg"
    if diagram_path.is_file():
        diagram_text = diagram_path.read_text(encoding="utf-8")
        diagram_svg = validate_svg(diagram_text, "review-diagram.svg")
    template_path = (
        Path(__file__).resolve().parent.parent
        / "assets"
        / "review-template.html"
    )
    try:
        template = template_path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ReviewError(f"{template_path.name}: missing template") from exc
    document = build_html(
        index, tasks, template, plan_path.name, source_hash, diagram_svg
    )

    output_path = plan_path / "review.html"
    handle, temp_name = tempfile.mkstemp(
        prefix=".review.", suffix=".tmp", dir=str(plan_path)
    )
    temp_path = Path(temp_name)
    try:
        with os.fdopen(handle, "w", encoding="utf-8", newline="\n") as stream:
            stream.write(document)
        os.replace(temp_path, output_path)
    except Exception:
        try:
            temp_path.unlink()
        except FileNotFoundError:
            pass
        raise
    return output_path


def main(argv=None):
    """Run the builder from the command line."""
    args = list(sys.argv[1:] if argv is None else argv)
    try:
        if len(args) != 1:
            raise ReviewError("usage: build_plan_review.py <plan-dir>")
        output_path = build(args[0])
    except (ReviewError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(output_path)
    return 0


def _strip_frontmatter(text):
    lines = text.splitlines()
    if lines and lines[0].strip() == "---":
        for index in range(1, len(lines)):
            if lines[index].strip() == "---":
                return "\n".join(lines[index + 1 :])
    return text


def render_inline(text):
    """Escape plan text and turn inline code and bold into tags."""
    escaped = html.escape(str(text), quote=True)
    parts = re.split(r"(`[^`]+`)", escaped)
    rendered = []
    for part in parts:
        if len(part) >= 2 and part.startswith("`") and part.endswith("`"):
            rendered.append(f"<code>{part[1:-1]}</code>")
        else:
            rendered.append(
                re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", part)
            )
    return "".join(rendered)


def render_body(body):
    """Render a task body as escaped paragraphs and code blocks."""
    lines = str(body).splitlines()
    output = []
    index = 0
    while index < len(lines):
        line = lines[index]
        stripped = line.strip()
        if stripped.startswith("```"):
            index += 1
            code_lines = []
            while index < len(lines) and not lines[index].strip().startswith("```"):
                code_lines.append(lines[index])
                index += 1
            if index < len(lines):
                index += 1
            code = html.escape("\n".join(code_lines), quote=True)
            output.append(f"<pre><code>{code}</code></pre>")
            continue
        if not stripped:
            index += 1
            continue
        match = re.match(r"^\s*-\s*\[([ xX])\]\s*(.*)$", line)
        if match:
            marker = "☑" if match.group(1).lower() == "x" else "☐"
            output.append(
                '<p class="step">'
                f'<span class="step-check" aria-hidden="true">{marker}</span> '
                f"{render_inline(match.group(2))}</p>"
            )
            index += 1
            continue
        match = re.match(r"^\s*[-*]\s+(.*)$", line)
        if match:
            output.append(
                '<p class="bullet">'
                '<span class="bullet-marker" aria-hidden="true">•</span> '
                f"{render_inline(match.group(1))}</p>"
            )
            index += 1
            continue
        output.append(f"<p>{render_inline(line)}</p>")
        index += 1
    return "\n".join(output)


if __name__ == "__main__":
    sys.exit(main())
