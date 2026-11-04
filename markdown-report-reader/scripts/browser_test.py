#!/usr/bin/env python3
"""Exercise the offline reader in Chromium. Requires Pandoc and agent-browser.

Run: python scripts/browser_test.py
Set AGENT_BROWSER_EXECUTABLE_PATH if Chromium is not automatically located.
"""
import hashlib
import json
import importlib.util
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import uuid

ROOT = Path(__file__).resolve().parent.parent


def main():
    session = 'reader-test-' + uuid.uuid4().hex[:10]
    env = os.environ.copy()
    chromium = shutil.which('chromium')
    if chromium:
        env.setdefault('AGENT_BROWSER_EXECUTABLE_PATH', chromium)

    def browser(*args, script=None):
        result = subprocess.run(['agent-browser', '--session', session, *args],
                                input=script, capture_output=True, text=True, env=env)
        if result.returncode:
            raise RuntimeError(result.stdout + result.stderr)
        if args[0] == 'eval':
            print(result.stdout.strip())
        return result.stdout

    spec = importlib.util.spec_from_file_location('reader', ROOT / 'scripts/render.py')
    reader = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(reader)
    with tempfile.TemporaryDirectory(prefix='reader-browser-') as temporary:
        folder = Path(temporary)
        source = folder / 'Annotation test.md'
        shutil.copy(ROOT / 'examples/flow.svg', folder / 'flow.svg')
        source.write_text((ROOT / 'examples/report.md').read_text() + '''

## Annotation fixture

A **formatted** sentence with `inline code` and enough text for a selection.

The repeated phrase appears here. The repeated phrase appears again.
''')
        before = hashlib.sha256(source.read_bytes()).hexdigest()
        html = source.with_suffix('.html')
        html.write_text(reader.render(source))
        try:
            browser('open', html.as_uri())
            browser('eval', '--stdin', script=(ROOT / 'scripts/browser_checks.js').read_text())
            browser('reload')
            browser('eval', '--stdin', script='''
(() => {
 if (document.getElementById('review-count').textContent !== '5') throw new Error('Notes did not survive reload');
 if (CSS.highlights.get('report-notes').size !== 3) throw new Error('Saved highlights did not survive reload');
 return 'PASS: reload persistence and highlights';
})()
''')
            browser('set', 'viewport', '390', '844')
            browser('click', '#review-toggle')
            browser('eval', '--stdin', script='''
(() => {
 if (document.body.scrollWidth > innerWidth) throw new Error('Narrow layout overflows');
 if (document.getElementById('review-panel').getBoundingClientRect().width > innerWidth) throw new Error('Notes panel overflows');
 return 'PASS: narrow layout';
})()
''')
            audit = json.loads(browser('a11y', '--tags', 'wcag2a,wcag2aa', '--json'))
            assert audit['success'] and audit['data']['counts']['violations'] == 0, audit
            print('PASS: automated accessibility scan')
            assert hashlib.sha256(source.read_bytes()).hexdigest() == before
        finally:
            browser('close')
    print('PASS: offline browser checks; Markdown unchanged.')


if __name__ == '__main__':
    main()
