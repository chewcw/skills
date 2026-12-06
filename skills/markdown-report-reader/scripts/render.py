#!/usr/bin/env python3
"""Render an authored Markdown report to an offline HTML reader. Requires Pandoc.

Usage: python render.py report.md [--check]
The output is the sibling report.html. --check verifies it is current without writing.
Markdown is read only. Local Markdown image assets are embedded; URLs are never fetched.
"""
import argparse
import base64
import hashlib
import html
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import shutil
from string import Template
import subprocess
from urllib.parse import quote, unquote, urlsplit
import xml.etree.ElementTree as ET

ASSETS = Path(__file__).resolve().parent.parent / 'assets'
MIMES = {'.svg': 'image/svg+xml', '.png': 'image/png', '.jpg': 'image/jpeg',
         '.jpeg': 'image/jpeg', '.gif': 'image/gif', '.webp': 'image/webp'}


def pandoc(text, source, target):
    result = subprocess.run(['pandoc', '-f', source, '-t', target, '--wrap=none'],
                            input=text, capture_output=True, text=True)
    if result.returncode:
        raise ValueError(result.stderr.strip())
    return result.stdout


def plain(value):
    if isinstance(value, list):
        return ''.join(plain(item) for item in value)
    if not isinstance(value, dict):
        return ''
    kind, content = value.get('t'), value.get('c')
    if kind == 'Str':
        return content
    if kind in ('Space', 'SoftBreak', 'LineBreak'):
        return ' '
    if kind == 'Code':
        return content[1]
    return plain(content)


def embed_images(node, directory):
    if isinstance(node, list):
        for item in node:
            embed_images(item, directory)
    elif isinstance(node, dict):
        if node.get('t') == 'CodeBlock' and 'mermaid' in node['c'][0][1]:
            raise ValueError('Render Mermaid to a local SVG first and reference it with Markdown image syntax.')
        if node.get('t') == 'Image':
            target = node['c'][2]
            url = urlsplit(target[0])
            if url.scheme or url.netloc or url.query or url.fragment:
                raise ValueError(f'Use a local image file for offline embedding: {target[0]}')
            path = (directory / unquote(url.path)).resolve()
            if path.suffix.lower() not in MIMES:
                raise ValueError(f'Unsupported image type: {path.name}')
            data = path.read_bytes()
            if path.suffix.lower() == '.svg':
                root = ET.fromstring(data)
                for element in root.iter():
                    if element.tag.split('}')[-1] in ('script', 'foreignObject'):
                        raise ValueError(f'SVG must be a static exported image: {path.name}')
                    for key, value in element.attrib.items():
                        if key.split('}')[-1] in ('href', 'src') and not value.startswith(('#', 'data:')):
                            raise ValueError(f'SVG has an external resource: {path.name}')
                css_text = html.unescape(data.decode('utf-8'))
                resources = re.findall(r'url\(([^)]*)\)', css_text, re.I)
                if '@import' in css_text or any(
                    not value.strip().strip('\"\'').startswith(('#', 'data:')) for value in resources
                ):
                    raise ValueError(f'SVG has a non-embedded CSS resource: {path.name}')
            target[0] = 'data:' + MIMES[path.suffix.lower()] + ';base64,' + base64.b64encode(data).decode()
        for value in node.values():
            embed_images(value, directory)


class CheckHTML(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = set()
        self.anchors = []
        self.headings = []
        self.heading = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if 'id' in attrs:
            if attrs['id'] in self.ids:
                raise ValueError('Duplicate HTML id: ' + attrs['id'])
            self.ids.add(attrs['id'])
        if tag == 'a' and attrs.get('href', '').startswith('#'):
            self.anchors.append(unquote(attrs['href'][1:]))
        if tag in ('h2', 'h3') and attrs.get('id'):
            self.heading = [tag, attrs['id'], '']
        if tag == 'img' and not attrs.get('src', '').startswith('data:image/'):
            raise ValueError('Use Markdown image syntax with local assets; raw HTML images are unsupported.')
        if tag in ('iframe', 'object', 'embed', 'script', 'style', 'link'):
            raise ValueError('Use static report content; active raw HTML is unsupported: ' + tag)
        if any(key.startswith('on') for key in attrs):
            raise ValueError('Raw HTML event handlers are unsupported.')

    def handle_data(self, data):
        if self.heading:
            self.heading[2] += data

    def handle_endtag(self, tag):
        if self.heading and tag == self.heading[0]:
            self.headings.append(self.heading)
            self.heading = None


def render(source):
    before = source.read_bytes()
    document = json.loads(pandoc(before.decode('utf-8'), 'gfm', 'json'))
    blocks = document['blocks']
    h1 = [b for b in blocks if b.get('t') == 'Header' and b['c'][0] == 1]
    if len(h1) != 1 or not plain(h1[0]['c'][2]).strip():
        raise ValueError('Use exactly one H1 heading as the report title.')
    title = plain(h1[0]['c'][2])
    # Keep the original title anchor so links to the H1 still work in the reader.
    title_id = h1[0]['c'][1][0]
    blocks.remove(h1[0])
    embed_images(document, source.parent)
    fragment = pandoc(json.dumps(document), 'json', 'html5')
    fragment = '<span id="' + html.escape(title_id, quote=True) + '"></span>\n' + fragment
    parser = CheckHTML()
    parser.feed(fragment)
    reserved = set(re.findall(r'\bid="([^"]+)"', (ASSETS / 'reader.html').read_text()))
    if parser.ids & reserved:
        raise ValueError('Heading id conflicts with reader controls: ' + ', '.join(sorted(parser.ids & reserved)))
    missing = set(parser.anchors) - parser.ids
    if missing:
        raise ValueError('Broken document anchors: ' + ', '.join(sorted(missing)))
    toc = '<p><strong>Contents</strong></p><ul>' + ''.join(
        '<li style="margin-left:' + ('12' if level == 'h3' else '0') + 'px"><a href="#' +
        html.escape(ident, quote=True) + '">' + html.escape(label) + '</a></li>'
        for level, ident, label in parser.headings) + '</ul>'

    def wrap_table(match):
        table = match.group(0)
        row = re.search(r'<tr(?:\s[^>]*)?>(.*?)</tr>', table, flags=re.S)
        if row and len(re.findall(r'<t[dh](?:\s[^>]*)?>', row.group(1))) > 4:
            table = table.replace('<table>', '<table class="wide">', 1)
        return '<div class="table-wrap">' + table + '</div>'

    fragment = re.sub(r'<table>.*?</table>', wrap_table, fragment, flags=re.S)
    # Wrap cell content so the reader can cap wrapped lines without changing table layout.
    fragment = re.sub(r'<(td|th)((?:\s[^>]*)?)>(.*?)</\1>',
                      r'<\1\2><div class="cell">\3</div></\1>', fragment, flags=re.S)
    digest = hashlib.sha256(before).hexdigest()
    values = {'report_source': html.escape(source.name, quote=True), 'report_version': digest,
              'title': html.escape(title), 'source_href': quote(source.name), 'toc': toc,
              'content': fragment, 'css': (ASSETS / 'reader.css').read_text(),
              'js': (ASSETS / 'reader.js').read_text() + '\n' + (ASSETS / 'annotations.js').read_text()}
    output = Template((ASSETS / 'reader.html').read_text()).substitute(values)
    output = output.replace('<head>', '<head><!-- Markdown SHA-256: ' + digest + ' -->', 1)
    if source.read_bytes() != before:
        raise ValueError('Markdown changed during rendering; retry from the current source.')
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('--check', action='store_true', help='Verify sibling HTML matches a fresh render without writing')
    args = parser.parse_args()
    if not shutil.which('pandoc'):
        parser.exit(1, 'Pandoc is required. Install it through your approved package manager.\n')
    source = args.source.resolve()
    if source.suffix.lower() != '.md':
        parser.exit(1, 'Input must be a .md file.\n')
    destination = source.with_suffix('.html')
    try:
        output = render(source)
        if args.check:
            if not destination.exists() or destination.read_text() != output:
                raise ValueError('HTML is missing or stale; run without --check to regenerate.')
            print('PASS: HTML matches Markdown and reader assets; source is unchanged.')
        else:
            temporary = destination.with_suffix('.html.tmp')
            temporary.write_text(output, encoding='utf-8')
            temporary.replace(destination)
            print('Built ' + str(destination))
    except (ValueError, OSError, ET.ParseError) as error:
        parser.exit(1, str(error) + '\n')


if __name__ == '__main__':
    main()
