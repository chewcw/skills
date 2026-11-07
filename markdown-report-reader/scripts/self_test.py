#!/usr/bin/env python3
"""Run local renderer regression checks. Requires Pandoc, no browser or model calls."""
import base64
import hashlib
import importlib.util
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location('reader', ROOT / 'scripts/render.py')
reader = importlib.util.module_from_spec(spec)
spec.loader.exec_module(reader)


def rejected(source, text, expected):
    source.write_text(text)
    try:
        reader.render(source)
    except (ValueError, OSError) as error:
        assert expected in str(error), str(error)
    else:
        raise AssertionError('Expected rejection: ' + expected)


def main():
    with tempfile.TemporaryDirectory() as temporary:
        folder = Path(temporary)
        source = folder / 'Report with spaces.md'
        shutil.copyfile(ROOT / 'examples/flow.svg', folder / 'flow.svg')
        svg = (folder / 'flow.svg').read_text()
        svg = svg.replace('fill="white"', 'fill="white" style="fill: url(&quot;#paint&quot;)"')
        (folder / 'flow.svg').write_text(svg)
        text = (ROOT / 'examples/report.md').read_text()
        text += '\n## Repeated\n\nJSON CONTENT CSS TOC JS $title café.\n\n## Repeated\n\n```python\nprint("hello")\n```\n'
        text += '\n## Wide table\n\n| A | B | C | D | E |\n|---|---|---|---|---|\n| 1 | 2 | 3 | 4 | 5 |\n'
        source.write_text(text)
        digest = hashlib.sha256(source.read_bytes()).hexdigest()
        first = reader.render(source)
        assert first == reader.render(source)
        assert f'name="report-version" content="{digest}"' in first
        assert 'name="report-source" content="Report with spaces.md"' in first
        assert 'id="review-panel"' in first
        assert 'report-notes:v1:' in first
        assert hashlib.sha256(source.read_bytes()).hexdigest() == digest
        assert 'JSON CONTENT CSS TOC JS $title café.' in first
        assert 'href="Report%20with%20spaces.md"' in first
        assert 'id="repeated-1"' in first
        assert '<div class="table-wrap"><table>' in first
        assert '<table class="wide">' in first
        assert '<td><div class="cell">' in first
        assert '<code class="sourceCode python">' in first
        encoded = re.search(r'data:image/svg\+xml;base64,([^"\s]+)', first)[1]
        assert base64.b64decode(encoded, validate=True) == (folder / 'flow.svg').read_bytes()
        command = [sys.executable, str(ROOT / 'scripts/render.py'), str(source)]
        subprocess.run(command, check=True, capture_output=True)
        subprocess.run(command + ['--check'], check=True, capture_output=True)
        source.write_text(text + '\nA newly verified finding.\n')
        assert subprocess.run(command + ['--check'], capture_output=True).returncode != 0
        subprocess.run(command, check=True, capture_output=True)
        assert 'A newly verified finding.' in source.with_suffix('.html').read_text()
        rejected(source, '# Example\n\n![Missing](missing.png)', 'No such file')
        rejected(source, '# Example\n\n![Remote](https://example.com/figure.svg)', 'local image')
        rejected(source, '# Example\n\n```mermaid\nflowchart LR\n A-->B\n```', 'Render Mermaid')
        rejected(source, '# Example\n\n[Bad](#missing)', 'Broken document anchors')
        rejected(source, '# Example\n\n## Theme\n', 'conflicts with reader controls')
        rejected(source, '# Example\n\n## Review panel\n', 'conflicts with reader controls')
        rejected(source, '# Example\n\n<script>alert(1)</script>', 'active raw HTML')
        rejected(source, '# Example\n\n<img src="flow.svg">', 'Markdown image syntax')
        rejected(source, 'No report title.', 'exactly one H1')
        (folder / 'external.svg').write_text('<svg xmlns="http://www.w3.org/2000/svg"><image href="https://example.com/a.png"/></svg>')
        rejected(source, '# Example\n\n![External](external.svg)', 'external resource')
    print('PASS: deterministic build, source preservation, embedding, title/anchors, update regeneration and failure checks.')


if __name__ == '__main__':
    main()
