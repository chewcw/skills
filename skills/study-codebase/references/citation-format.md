# Citation format reference

Every claim about how the code works should be traceable to a specific file
and line range. Use this format consistently across both the HTML study doc
and its Markdown mirror. Read this before writing your first citation — the
template's JavaScript (`rebuildCiteLinks()`), the copy button, and the
`build_mirror.py` script all depend on exactly this markup shape.

## Display label

- Single line: `path/relative/to/repo/root.ts:12`
- Range: `path/relative/to/repo/root.ts:12-20`

Always use paths **relative to the repo root**, never absolute paths — the
HTML sidebar's "Local repo root" field is what turns them into working local
links, and relative paths are what keep the Markdown mirror portable
(shareable, greppable, works in any clone of the repo).

## HTML: the citation chip

Paste this pattern for every in-text citation. Fill in three things:
1. `data-relpath` — the relative path
2. `data-line` — the starting line number only (VS Code's `vscode://file/`
   URI can jump to a single line, not a range, so ranges still show in the
   label but the link jumps to the start line)
3. The visible text and `data-label` (used by the copy button) — identical,
   using the `path:start-end` or `path:line` display format

```html
<a class="cite" data-relpath="src/server/router.ts" data-line="42" data-label="src/server/router.ts:42-58">src/server/router.ts:42-58<span class="copy-btn" title="Copy path">⧉</span></a>
```

For a single line (no range), drop the `-end` from the label:

```html
<a class="cite" data-relpath="src/index.ts" data-line="8" data-label="src/index.ts:8">src/index.ts:8<span class="copy-btn" title="Copy path">⧉</span></a>
```

Don't hand-roll a different markup shape — the page's `rebuildCiteLinks()`
script, CSS, and `build_mirror.py` depend on exactly these attributes and
this structure. It's fine (and expected) to sprinkle several of these inline
within a paragraph, same as you'd sprinkle inline code. Chips work anywhere:
inside `<p>`, table cells (`<td>`), list items, `<summary>` lines.

Chips open the `vscode://` link on click (computed from the sidebar's "Local repo root" field) and carry a small copy-path button. They are plain links — not draggable. Diagrams are read-only SVG renders; no extra markup needed, the page wiring handles it.

**Diagram file lists** — every diagram also carries a `.diagram-cites` block beneath its canvas: a bullet list mapping each node to its source, using the exact same chip markup (one chip per `<li>`). The chips there become `vscode://` links exactly like inline ones. See `references/section-templates.md` → "Diagrams: the text file/line list" for the block shape.

## Presetting the repo root

The sidebar input has a `<!-- REPO_ROOT_DEFAULT -->` token in its `value`
attribute. You usually know the repo root from Phase 1 — if the reader will
be on the same machine where the repo lives, replace the token with that
absolute path so citations work immediately. If you're unsure whether the
path matches the reader's machine (e.g. a sandbox path), leave the token
empty and tell the reader to set it once — the field is always editable and
recomputes every link on input.

## Markdown mirror: citation links

In the Markdown mirror, render the same citation as a link. Since the final
absolute path isn't known until the reader supplies their local repo root,
use a `{REPO_ROOT}` placeholder. `build_mirror.py` does this conversion
automatically, but if you ever write a mirror by hand, this is the shape:

```markdown
[src/server/router.ts:42-58](vscode://file/{REPO_ROOT}/src/server/router.ts:42)
```

Every generated Markdown doc starts with this note (the mirror script adds
it; hand-written mirrors must too):

```markdown
> File links use `vscode://file/{REPO_ROOT}/...` — replace `{REPO_ROOT}` with
> this repo's absolute path on your machine (find-and-replace works well) to
> make them clickable in editors/apps that support the vscode: URI scheme
> (e.g. VS Code, Obsidian with a URL handler).
```

## Why relative paths + a root field, not absolute paths baked in

The docs are often generated in a sandboxed environment where the repo lives
at some container-specific path that has nothing to do with where the person
actually has the repo checked out on their machine. Baking in the sandbox's
absolute path would produce links that silently fail. Let the reader supply
their real root once (or accept the preset when it's correct), and every
citation resolves correctly.
