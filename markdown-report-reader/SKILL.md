---
name: markdown-report-reader
description: Create or update a shareable report as an authoritative Markdown file and a generated offline HTML reader with sidebar contents, embedded diagrams, light/dark themes, image zoom and print layout. Use for assessment documents, architecture reports, technical studies, or consolidating findings and multiple diagrams into one reader. Use when the user asks for a document like the panel FAT architecture reader, or for Markdown plus a polished HTML companion. Not for websites, slide decks, or a diagram alone.
---

# Markdown report reader

Create a report that people can read in Markdown or in a single offline HTML file. Use the bundled renderer to keep both forms synchronized.

## Contract

The `.md` file is the source of truth for the document's title, prose, tables, captions, links, legends and figure order. Edit it first. Regenerate the sibling `.html` file after each content change. Rendering reads Markdown and never writes to it. Treat generated HTML as disposable.

Diagrams and other figures are referenced local assets. Keep their editable sources alongside their rendered images and link them from the Markdown. Those sources own the figure geometry; the Markdown owns its placement, explanation and legend. Never store document facts only in a template, configuration file or generated HTML.

## Workflow

1. Inspect the named reference document and the user's destination. Preserve unrelated files. Reuse the reader design when requested. Ask only when a missing decision blocks a correct document.
2. Gather or reuse evidence for the requested content. Distinguish implemented facts, proposals, assumptions and open questions. For repository claims, inspect current source and cite files and lines. This skill formats reports; it does not establish technical facts by itself.
3. Author `<name>.md` with exactly one H1 title and a clear H2/H3 hierarchy. Lead with the finding or recommendation. Use tables for comparisons and visible legends for every component ID used in a diagram. Include dates, versions or history only when requested or needed to understand a fact.
4. Prepare figures as local SVG, PNG, JPEG, GIF or WebP files. Use ordinary Markdown image syntax with descriptive alt text. For a new architecture diagram, apply an available diagram skill such as Archify, including its validation. For supplied figures, retain their original attribution and evidence status. Render Mermaid to an image before building this reader. Link the editable `.mmd` and optional interactive diagram from the Markdown. Read [examples/report.md](examples/report.md) for the supported pattern.
5. Run `python <skill-directory>/scripts/render.py <report.md>`. The renderer requires Python 3 and Pandoc on PATH. If Pandoc is unavailable, report the dependency and preserve the Markdown. It writes only the sibling HTML. Images, CSS and JavaScript are embedded. The document renders offline; linked companions, source files and external references still require their original files or network access.
6. Run the same command with `--check`. This compares the existing HTML with a fresh render, checks document anchors and embedded images, and verifies Markdown preservation. Check ordinary file links separately because absolute source-code links and companion files may intentionally be machine-specific. When testing or changing the renderer, run `python <skill-directory>/scripts/self_test.py`.
7. Open the generated HTML in a real browser. Check desktop and narrow layouts, sidebar links, table scrolling, image loading, keyboard image opening, zoom controls, Escape/Close focus return, theme switching and print CSS. Capture a screenshot and inspect it. Report browser checks separately from content verification. Fix content in Markdown, presentation in the shared reader assets, and regenerate.
8. Deliver links to both Markdown and HTML. Include figure sources when needed for editing. State any unverified content or missing visual check precisely.

## Reader behavior

The renderer derives the page title and contents from Markdown. It preserves prose, code, tables, ordinary links and heading anchors through Pandoc. It embeds local images without downloading URLs. It fails on missing images, unresolved Mermaid blocks, duplicate IDs, broken document fragments, active raw HTML and reader-control ID collisions. Use Markdown images instead of raw HTML `<img>` tags. Static SVG exports must contain their own resources.

The HTML includes a sticky sidebar on wide screens, stacked contents on narrow screens, light/dark themes, keyboard-accessible image zoom, a print button and a source link. Wide tables scroll within the report. There is no runtime CDN or external font dependency. Theme choice is session-local and defaults to light.

Change reusable appearance in `assets/reader.css`, layout in `assets/reader.html`, and interactions in `assets/reader.js`. Keep document-specific content in Markdown. Use `string.Template` substitutions in the renderer; repeated plain-text replacement can corrupt image data or report text.

## Completion criteria

- Both requested files exist and `render.py --check` passes.
- Markdown bytes are unchanged by rendering.
- The HTML contains the complete document and its referenced images.
- All component IDs have visible definitions in the Markdown and reader.
- The real-browser checks are completed or clearly reported as unavailable.
- Existing code, workbooks and unrelated deliverables remain unchanged unless the user authorized edits.
