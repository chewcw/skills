---
name: markdown-report-reader
description: Create or update a shareable report as an authoritative Markdown file and a generated offline HTML reader with sidebar contents, embedded diagrams, light/dark themes, image zoom, print layout, text highlights and portable review notes. Use for assessment documents, architecture reports, technical studies, or consolidating findings and multiple diagrams into one reader. Use when the user asks for a document like the panel FAT architecture reader, or for Markdown plus a polished HTML companion. Not for websites, slide decks, or a diagram alone.
---

# Markdown report reader

Create a report that people can read in Markdown or in a single offline HTML file. Use the bundled renderer to keep both forms synchronized.

## Contract

The `.md` file is the source of truth for the document's title, prose, tables, captions, links, legends, glossary, terminology validation and figure order. Edit it first. Regenerate the sibling `.html` file after each content change. Rendering reads Markdown and never writes to it. Treat generated HTML as disposable.

Diagrams and other figures are referenced local assets. Keep their editable sources alongside their rendered images and link them from the Markdown. Those sources own the figure geometry; the Markdown owns its placement, explanation and legend. Never store document facts only in a template, configuration file or generated HTML.

## Workflow

1. Inspect the named reference document and the user's destination. Preserve unrelated files. Reuse the reader design when requested. Ask only when a missing decision blocks a correct document.
2. Gather or reuse evidence for the requested content. Distinguish implemented facts, proposals, assumptions and open questions. For repository claims, inspect current source and cite files and lines. This skill formats reports; it does not establish technical facts by itself.
3. Author `<name>.md` with exactly one H1 title and a clear H2/H3 hierarchy. Lead with the finding or recommendation. Use tables for comparisons and visible legends for every component ID used in a diagram. Keep table cells short: the reader caps a cell at six wrapped lines and reveals the rest on hover, keyboard focus and print. Tables with more than four columns get a minimum column width and scroll horizontally instead of compressing cells into tall wrapped text; move detail that does not fit a cell into prose. Include dates, versions or history only when requested or needed to understand a fact. Add a `Glossary` section near the first substantive use of specialized terms, following the requirements below.
4. Prepare figures as local SVG, PNG, JPEG, GIF or WebP files. Use ordinary Markdown image syntax with descriptive alt text. For a new architecture diagram, apply an available diagram skill such as Archify, including its validation. For supplied figures, retain their original attribution and evidence status. Render Mermaid to an image before building this reader. Link the editable `.mmd` and optional interactive diagram from the Markdown. Read [examples/report.md](examples/report.md) for the supported pattern.
5. Review terminology across the complete document and its figures. Resolve inconsistencies in the authoritative sources. Add `Terminology consistency validation` as the final report section, after references or appendices. Follow the review requirements below.
6. Run `python <skill-directory>/scripts/render.py <report.md>`. The renderer requires Python 3 and Pandoc on PATH. If Pandoc is unavailable, report the dependency and preserve the Markdown. It writes only the sibling HTML. Images, CSS and JavaScript are embedded. The document renders offline; linked companions, source files and external references still require their original files or network access.
7. Run the same command with `--check`. This compares the existing HTML with a fresh render, checks document anchors and embedded images, and verifies Markdown preservation. Check ordinary file links separately because absolute source-code links and companion files may intentionally be machine-specific. When testing or changing the renderer, run `python <skill-directory>/scripts/self_test.py`.
8. Open the generated HTML in a real browser. Check desktop and narrow layouts, sidebar links, table scrolling and cell line caps, image loading, keyboard image opening, zoom controls, Escape/Close focus return, theme switching and print CSS. Also select a passage, save and edit a note, prepare an AI question, export/import the notes, and verify that the Markdown remains unchanged. Capture a screenshot and inspect it. Report browser checks separately from content verification. Fix content in Markdown, presentation in the shared reader assets, and regenerate.
9. Deliver links to both Markdown and HTML. Include figure sources when needed for editing. State any unverified content or missing visual check precisely.

## Glossary and terminology review

Use a glossary table with `Preferred term`, `Meaning in this report` and `Acronym or permitted alias` columns. Include specialized domain terms, abbreviations and words that could refer to different concepts. Define terms in the report's scope rather than copying a generic dictionary definition. Use the preferred term consistently and explain abbreviations at first use. Distinguish overloaded terms explicitly, for example an AI model and an engineering data model. Follow an authoritative project glossary when one exists; identify unresolved conflicts instead of inventing definitions.

Review the title, headings, prose, tables, captions, alt text, component legends, visible diagram labels and editable diagram sources against the glossary. Check acronym expansions, aliases, spelling and capitalization of named concepts. Check that each term keeps one meaning and that distinct concepts have distinct names. Preserve exact code identifiers, API names, file paths, quotations and source titles. Explain their differences from the preferred prose terms when needed. Update figure sources and re-export affected figures when their labels change.

At the end of the report, include a `Terminology consistency validation` section that states the material actually reviewed and records the result. Use a table with `Check`, `Result` and `Evidence or remaining issue` columns. Cover glossary coverage, preferred-term and alias usage, acronym meanings, and agreement between prose and figures. Use `Pass`, `Open issue` or `Not checked`. Use `Not applicable` only with a reason. Identify any unresolved ambiguity and its location. A term search can find variants but does not establish semantic consistency; review the meaning in context before recording a pass. State any figures or sources that could not be inspected. Keep this validation in Markdown and repeat the review after content changes. Renderer checks establish source/output synchronization, not terminology correctness.

## Offline annotations and AI questions

Every generated reader includes Notes and Add note to selection controls. The reader can select text across inline formatting, save a highlight with a note or question, edit or delete notes, and jump back to a located passage. Text inside embedded diagram images is not selectable; this version supports text annotations only.

Ask AI prepares a question for copying into an AI chat. It includes the report title, source filename, Markdown fingerprint, section, selected passage, surrounding text captured when the note was created, and reader question. Readers can prepare a single note or all notes. The reader sends no AI requests, uses no credentials and does not collect answers. If clipboard access fails, it selects the prepared question for manual copying. Linked sources, full report content and figures are not attached. Explain when checking a claim requires those materials.

Notes are review data, separate from the authoritative Markdown and generated HTML. Browser storage is a convenience scoped to the source filename and Markdown fingerprint. Directly opened HTML files do not have guaranteed durable browser storage. Readers must use Export notes for a portable JSON backup and Import notes to restore or merge it. Sharing the HTML alone does not share notes. Export review Markdown produces a review packet that can be given to an AI with the original Markdown. Only apply document changes when authorized, edit the Markdown first, and regenerate the reader.

After a Markdown change, import the previous JSON export into the regenerated reader. Import requires the same source filename. The reader retains the original note version and context, attempts to locate the quotation, and marks older-version notes. Missing or ambiguous passages remain visible with a review-needed message and no attached highlight. Conflicting imported edits remain separate; importing the same unchanged notes again does not duplicate them. The reader does not synchronize notes across tabs, browsers or devices. Use distinct source filenames for unrelated reports that would otherwise have the same filename and content.

The reader accepts at most 1,000 notes, 20,000 characters per selection or note, and 4 MB of normalized annotation data. JSON imports must be smaller than 5 MB. Invalid imports leave existing notes intact. Browser storage errors retain notes in the current tab and tell the reader to export. Use a current browser with CSS Highlights for saved highlight colors; other browsers can use the notes list and Show passage. Notes do not appear in the printed report.

When changing annotations, run `python <skill-directory>/scripts/browser_test.py`. This check requires Pandoc, Chromium and agent-browser. It exercises selection, saved highlights, editing, prompt preparation, clipboard fallback, storage failure, reloads, versioned imports, conflict merging, malformed imports, safe display of imported text and narrow layouts. Inspect the reader visually as well; automated checks do not establish visual acceptance.

## Reader behavior

The renderer derives the page title and contents from Markdown. It preserves prose, code, tables, ordinary links and heading anchors through Pandoc. It embeds local images without downloading URLs. It fails on missing images, unresolved Mermaid blocks, duplicate IDs, broken document fragments, active raw HTML and reader-control ID collisions. Use Markdown images instead of raw HTML `<img>` tags. Static SVG exports must contain their own resources.

The HTML keeps the title and action buttons fixed at the top while scrolling, with a translucent glass background in supported browsers and an opaque fallback. It measures the header height to offset report content, heading links and the contents sidebar, including when the buttons wrap or the notes panel opens. Print output uses a normal header without the glass effect. The reader includes a sticky sidebar on wide screens, stacked contents on narrow screens, light/dark themes, keyboard-accessible image zoom, a print button and a source link. Tables with more than four columns scroll within the report instead of compressing cells; each cell is capped at six wrapped lines and expands on hover or keyboard focus, with the full text always present in the DOM and in print. There is no runtime CDN or external font dependency. Theme choice is session-local and defaults to light.

Change reusable appearance in `assets/reader.css`, layout in `assets/reader.html`, and interactions in `assets/reader.js`. Keep document-specific content in Markdown. Use `string.Template` substitutions in the renderer; repeated plain-text replacement can corrupt image data or report text.

## Completion criteria

- Both requested files exist and `render.py --check` passes.
- Markdown bytes are unchanged by rendering.
- The HTML contains the complete document and its referenced images.
- All component IDs have visible definitions in the Markdown and reader.
- Table cells stay within the six-line cap and wide tables scroll horizontally rather than compressing cell text.
- The glossary defines the report's specialized and ambiguous terms.
- The final report section records the terminology review, its scope and any open or unchecked items. Recorded passes reflect an actual review of the current content.
- The real-browser checks are completed or clearly reported as unavailable.
- Annotation controls work without network requests. Notes export/import and AI prompt preparation preserve the authoritative Markdown.
- Existing code, workbooks and unrelated deliverables remain unchanged unless the user authorized edits.
