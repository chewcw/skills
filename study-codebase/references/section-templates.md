# Section templates — the HTML study doc's content

The study doc is a single interactive HTML page: `.study/study.html`, built
from `assets/template.html`. Each section below maps to a `<section
class="doc-section">` block in the template. Content requirements are the
same as the old per-doc templates, now as sections of one page. Read this in
Phase 6 before filling the template.

Every section: real content only, every code claim cited with a citation
chip (see `citation-format.md`). The page ends with a `*Last Updated:
YYYY-MM-DD*` line (usually in the Overview lead). Sections are self-contained
but cross-referenced by link (`<a href="#flows">`).

## Section inventory

- **Overview** — purpose, stack, entry points, fit (was overview.md)
- **Architecture** — shape, module map, dependency diagram, layers, cross-cutting (was architecture.md)
- **Flows** — user + data flows (was flows.md)
- **Concepts** — vocabulary, patterns, mental models (was concepts.md)
- **Business Logic** — rules, functions, gotchas (was business-logic.md)
- **Function Index** — annotated index, search tips (was functions-index.md)
- Optional (only when applicable, add to `#toc` too): Database, Dependencies, Glossary, Patterns, CLI Reference

## Overview

```
<p class="lead"> 2-3 sentences — why the project exists, what problem it
  solves, who uses it. Include: *Last Updated: YYYY-MM-DD* line. </p>
<p> Tech stack table (Layer | Choice | Evidence), entry points table
  (Entry | What it does | Location), how it fits together, what's NOT in
  this codebase (boundaries). </p>
```

Add a "Study meta" line early: studied commit, scope, depth (mirrors
`.state.json`).

## Architecture

- **Shape** — monolith / monorepo / modular / microservices / plugin, with evidence chips.
- **Module map** — table: `Directory / module | Purpose | Key files` (Key files = chips).
- **Dependency diagram** — one `<div class="diagram" data-diagram-id="..."><div class="mermaid">graph LR ...</div><div class="diagram-canvas"></div></div>` (copy the template's Architecture block shape; the `.mermaid` source stays hidden in the page for the mirror, `.diagram-canvas` renders the pan/zoom SVG via the page's mermaid renderer), 10-20 nodes max, arrow = depends-on, with a short prose explanation.
- **Layers** — how code is organized vertically (presentation / domain / data, or equivalent).
- **Cross-cutting concerns** — table: `Concern | How handled | Location`
  (auth, config, logging, error handling, async...).

## Flows

One line intro: what flows were traced. Then one `<details class="doc-block">`
per flow. Trace 3-5 representative flows (user-facing + data): a request
lifecycle, a background job, a data mutation, an external integration.
End-to-end, hopping exact locations:

```
POST /api/users -> UserController.store() chip at src/Http/Controllers/UserController.php:34
  -> UserService.create() chip at src/Services/UserService.php:88
  -> UserRepository::save() chip at src/Repositories/UserRepository.php:120
  -> users table (schema @ chip db/migrations/2024_01_create_users.php:5)
  -> WelcomeEmail::send() chip at src/Notifications/WelcomeEmail.php:41
```

Verify every hop before writing. Cover both data flow and user flow (what a
user does vs what data does). Small mermaid diagram where it helps.

## Concepts

- **Domain vocabulary** — table: `Term | Meaning | Where it shows up` (chips in the last column).
- **Design patterns in use** — table: `Pattern | Where | Why`.
- **Mental models** — the "why" behind the structure; how to think about this codebase.

## Business Logic

- **Key rules** — table: `Rule | Where implemented | Edge cases`. Main rules, invariants.
- **Important functions** — table: `Function | What it does | Location` (chips).
- **Gotchas — things to know before changing code** — bullet list of
  surprising behavior, hidden side effects, ordering dependencies, each with
  a chip. If something couldn't be determined, flag it as a gap rather than
  guessing (use the `.gap` chip style or just say "unknown — see source at
  chip").

## Function Index

Per core module, one `<details class="doc-block">` containing a `<pre><code>`
block (code2prompt-style):

```
src/services/user_service.py
- function create_user(name, email) "validates, hashes pw, creates row" (lines 45-88) [chip src/services/user_service.py:45]
- function update_profile(user, data) (lines 90-130) [chip src/services/user_service.py:90]
- function deactivate(user) "soft-delete, schedules purge job" (lines 132-150) [chip src/services/user_service.py:132]
```

Mark **ENTRY** points, **SHARED** utilities, **DANGER** files risky to
change without coordination. Useful, not exhaustive — no every-getter
listing. End the section with a short "Search tips" paragraph (grep patterns
that find things fast — route prefixes, event names).

## Optional sections (only when applicable)

### Database — schema overview (table list, or a mermaid diagram), relationships, migrations/versioning, where queries live. The page renders the full mermaid engine — use `erDiagram` for schema relationships, or a `graph` flowchart when you want node-level control. Keep diagrams readable (10-20 elements).

### Dependencies — table: `Dep | Why | Where used`; external services table
`Service | Purpose | How accessed`. Never transcribe the lockfile. Group by
category, cap at ~20 rows.

### Glossary — `Term | Definition | Source` (source = chip where the term is defined/used).

### Patterns — recurring patterns worth knowing:
`## Pattern: <name>` — what it is (chip), when to use / when to avoid, variations in this codebase.

### CLI Reference — for CLI-first repos: commands, flags, config files, examples.

## Markdown mirror

`scripts/build_mirror.py` converts `study.html` → `study.md` automatically:
sections become `##` headings, `<details>` become `###` headings, citation
chips become `[label](vscode://file/{REPO_ROOT}/relpath:line)` links, mermaid
divs become ` ```mermaid ` fenced blocks, tables stay tables. The mirror is
generated — never hand-edit it; re-run the script after any HTML change.
