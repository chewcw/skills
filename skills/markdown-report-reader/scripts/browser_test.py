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
            header_check = """
(async () => {
 const wait = () => new Promise(resolve => setTimeout(resolve, 60));
 const check = (ok, message) => { if (!ok) throw new Error(message); };
 await wait();
 const header = document.querySelector('body > header');
 const heading = document.getElementById('change-assessment');
 heading.scrollIntoView({behavior: 'instant'}); await wait();
 let bounds = header.getBoundingClientRect();
 check(getComputedStyle(header).position === 'fixed' && Math.abs(bounds.top) < 1, 'Header must remain fixed while scrolling');
 check(heading.getBoundingClientRect().top >= bounds.bottom, 'Header must not cover heading links');
 const button = document.getElementById('review-add').getBoundingClientRect();
 check(button.top >= 0 && button.bottom <= bounds.bottom, 'Add note must stay visible');
 if (innerWidth >= 1200) {
   const nav = document.querySelector('nav').getBoundingClientRect();
   check(nav.top >= bounds.bottom, 'Header must not cover sticky contents');
   document.getElementById('review-toggle').click(); await wait();
   bounds = header.getBoundingClientRect();
   check(bounds.right <= document.getElementById('review-panel').getBoundingClientRect().left, 'Header must fit beside open notes');
   document.getElementById('review-close').click(); await wait();
 }
 const title = header.querySelector('h1');
 const originalTitle = title.textContent;
 title.textContent = 'A longer report title to verify wrapped header sizing and accessible selection controls';
 await wait(); heading.scrollIntoView({behavior: 'instant'}); await wait();
 check(heading.getBoundingClientRect().top >= header.getBoundingClientRect().bottom, 'Wrapped title must update anchor offset');
 title.textContent = originalTitle; await wait();
 check(document.body.scrollWidth <= innerWidth, 'Fixed header must not cause horizontal overflow');
 return 'PASS: fixed header, wrapped title, action visibility and anchor offsets';
})()
"""
            browser('eval', '--stdin', script=header_check)
            browser('set', 'viewport', '390', '844')
            browser('eval', '--stdin', script=header_check)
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
