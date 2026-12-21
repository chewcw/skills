# Section templates — the HTML study doc's content

The mirror skeleton comes from `uvx --from chewcw-artefact@latest artefact format --kind study-doc --target file`. Fallback sections, for a run with no tool: Overview, Architecture, Flows, Concepts, Business Logic, Function Index. Classes only for class-bearing repos.

The study doc is a single interactive HTML page: `<study-dir>/study.html`, built
from `assets/template.html`. Each section below maps to a `<section
class="doc-section">` block in the template. Content requirements are the
same as the old per-doc templates, now as sections of one page. Read this in
Phase 6 before filling the template.

Every section: real content only, every code claim cited with a citation
chip (see `citation-format.md`). The page ends with a `*Last Updated:
YYYY-MM-DD*` line (usually in the Overview lead). Sections are self-contained
but cross-referenced by link (`<a href="#flows">`).

**Write for a reader with zero context on this codebase.** Every template
below shows the *shape* of the content (tables, `<details>` blocks, diagram
wrappers) — but shape alone produces an index, not a study doc. Wrap the
factual content in enough plain-English sentences that someone who's never
opened this repo can follow what's happening and why, not just look up a
fact. Define a term or acronym the first time it appears in a section, say
what a function or class is *for* before or alongside its name, and prefer a
short narrating paragraph over a bare list wherever you're describing *how*
or *why* something works. Tables stay the right shape for genuinely
reference-y content (indexes, dependency lists, glossaries) — the fix is
adding explanation around and above the table, not replacing every table
with prose.

**Fit the structure to the content.** Prose explains, lists count, numbered lists sequence, tables compare, diagrams show shape. A sentence that introduces a list is complete and ends in a colon. Each list item holds one self-contained fact. Split sentences that chain independent ideas with `;` into lists. Cut filler and vague wording when the source supports the sharper claim. Keep necessary qualifiers. Preserve code, paths, identifiers, and citation chips exactly. Name gaps instead of guessing.

**Reader notes need no special markup.** The template's Notes and Ask AI panel works on any selected study text. Write selectable prose, tables, and `.diagram-cites` file lists (diagram SVGs render as images, so their text lives in the cites list). When a follow-up Ask AI question reveals a correction, gap, or stale section, edit `study.html`, rebuild the mirror, and re-verify — see SKILL.md Follow-up.

## Section inventory

- **Overview** — purpose, stack, entry points, fit (was overview.md)
- **Architecture** — shape, module map, dependency diagram, layers, cross-cutting (was architecture.md)
- **Flows** — user + data flows (was flows.md)
- **Concepts** — vocabulary, patterns, mental models (was concepts.md)
- **Business Logic** — rules, functions, gotchas (was business-logic.md)
- **Function Index** — annotated index, search tips (was functions-index.md)
- **Classes** — class/struct types + important methods, anchor targets (optional; class-bearing repos only)
- Optional (only when applicable, add to `#toc` too): Database, Dependencies, Glossary, Patterns, CLI Reference

## Overview

```
<p class="lead"> 2-3 sentences — why the project exists, what problem it
  solves, who uses it. Written for someone with zero context: plain
  language first, this codebase's specific jargon/acronyms introduced only
  with a gloss. Include: *Last Updated: YYYY-MM-DD* line. </p>
<p> Tech stack table (Layer | Choice | Evidence), entry points table
  (Entry | What it does | Location), how it fits together, what's NOT in
  this codebase (boundaries). </p>
```

This is the reader's first five minutes with the codebase — everything
later in the doc assumes they've read and understood this section, so it's
worth the extra sentence to make something explicit rather than assuming
it's obvious.

Add a "Study meta" line early: studied commit, scope, depth (mirrors
`.state.json`).

## Architecture

- **Shape** — monolith / monorepo / modular / microservices / plugin, with evidence chips.
- **Module map** — table: `Directory / module | Purpose | Key files` (Key files = chips).
- **Dependency diagram** — one `<div class="diagram" data-diagram-id="...">` wrapper (copy the template's Architecture block shape; the `.mermaid` source stays hidden in the page for the mirror, `.diagram-canvas` renders the pan/zoom SVG via the page's mermaid renderer, and a `.diagram-cites` block carries the text file/line list beneath — see "Diagrams: the text file/line list" below), 10-20 nodes max, arrow = depends-on, with a short prose explanation.
- **Layers** — how code is organized vertically (presentation / domain / data, or equivalent).
- **Cross-cutting concerns** — table: `Concern | How handled | Location`
  (auth, config, logging, error handling, async...).

## Diagrams: picking the right type

Match the mermaid diagram type to the shape of what you're showing —
forcing everything into a generic `graph` loses information a reader would
otherwise get for free:

| Content | Diagram type |
|---|---|
| Module/dependency map (Architecture) | `graph`/`flowchart`, arrow = depends-on |
| A traced flow (Flows) | `sequenceDiagram`, participants = real components in call order |
| Schema / entity relationships (Database) | `erDiagram` |
| States and transitions (a lifecycle in Business Logic, a state machine anywhere) | `stateDiagram-v2` |
| Class/struct hierarchy (Classes) | `classDiagram`, alongside — not instead of — the per-type `<details>` blocks |
| A relational/hierarchical concept map (Concepts, when it's genuinely graph-shaped) | `mindmap` or `graph` |

A study doc that only diagrams Architecture is under-diagrammed for
anything beyond a trivial repo — Flows, Database, stateful Business Logic,
and a real Classes hierarchy should each usually get their own. Skip a
diagram only where prose is clearly faster to read (a single rule, a short
list) — the goal is reader comprehension, not hitting a diagram count.

## Diagrams: the text file/line list

**Every diagram — the dependency diagram and any other diagram anywhere in the doc (Flows, Database `erDiagram`, ...) — gets a text file/line list beneath it.** The SVG is a rendered view; the list is the grep-able, jumpable text equivalent: each node maps to its source via a regular citation chip, which the sidebar's repo-root field turns into a working `vscode://` link (same chip markup as everywhere else — `references/citation-format.md`).

The block sits **inside** the `.diagram` wrapper, right after `.diagram-canvas`:

```html
<div class="diagram" data-diagram-id="architecture">
  <div class="mermaid">
graph LR
  A[Client] --> B[API Layer]
  B --> C[Core Logic]
  C --> D[(Database)]
  </div>
  <div class="diagram-canvas"></div>
  <div class="diagram-cites">
    <p class="diagram-cites-title">Files behind this diagram</p>
    <ul>
      <li><code>API Layer</code> — <a class="cite" data-relpath="src/server/router.ts" data-line="34" data-label="src/server/router.ts:34">src/server/router.ts:34<span class="copy-btn" title="Copy path">⧉</span></a></li>
      <li><code>Core Logic</code> — <a class="cite" data-relpath="src/services/core.ts" data-line="88" data-label="src/services/core.ts:88">src/services/core.ts:88<span class="copy-btn" title="Copy path">⧉</span></a></li>
      <li><code>Database</code> — <a class="cite" data-relpath="db/migrations/2024_01_init.sql" data-line="5" data-label="db/migrations/2024_01_init.sql:5">db/migrations/2024_01_init.sql:5<span class="copy-btn" title="Copy path">⧉</span></a></li>
    </ul>
  </div>
</div>
```

Rules:
- One `<li>` per node (or per meaningful edge/relationship), each ending in a citation chip. A short `<code>NodeName</code>` label before the chip is the convention — the chip itself is the link.
- The `<p class="diagram-cites-title">` label is free-form; "Files behind this diagram" is the default. Keep it short.
- The `review_study.py` gate (Phase 8) **requires** this block and ≥1 citation chip inside it for every `.diagram`; the mirror converter renders it as a bullet list of `vscode://` links beneath the mermaid fence.

## Flows

One or two sentences up front: what flows were traced and why these ones
(the ones that best show how the system actually behaves). Then one
`<details class="doc-block">` per flow. Trace 3-5 representative flows
(user-facing + data): a request lifecycle, a background job, a data
mutation, an external integration.

Each flow block has three parts, in this order:

1. **A one- or two-sentence plain-English narration** of what happens and
   why, as if walking someone through it live: what triggers it, what the
   system does in response, what the end state is. This is the part that
   makes the flow make sense on its own — write it before you write the hop
   chain, not as an afterthought.
2. **A `sequenceDiagram`** with the real components/functions as
   participants, in call order — see "Diagrams: the text file/line list"
   below for the wrapper shape and required file/line list. This is what
   makes call order and request/response direction visible at a glance;
   include one for every flow except a genuinely trivial single-hop case.
3. **The verified hop-by-hop trace**, exact locations, as the precise
   ground truth the diagram is a picture of:

```
POST /api/users -> UserController.store() chip at src/Http/Controllers/UserController.php:34
  -> UserService.create() chip at src/Services/UserService.php:88
  -> UserRepository::save() chip at src/Repositories/UserRepository.php:120
  -> users table (schema @ chip db/migrations/2024_01_create_users.php:5)
  -> WelcomeEmail::send() chip at src/Notifications/WelcomeEmail.php:41
```

Verify every hop before writing — the narration and the diagram both have
to match it exactly. Cover both data flow and user flow (what a user does
vs what data does).

## Concepts

- **Domain vocabulary** — table: `Term | Meaning | Where it shows up` (chips
  in the last column). Write the "Meaning" column as a real plain-English
  definition a newcomer could understand, not a restatement of the term.
- **Design patterns in use** — table: `Pattern | Where | Why`. If a pattern
  name might not be familiar (e.g. "repository pattern", "CQRS", a
  project-coined term), gloss it in a clause before the table, don't assume
  it.
- **Mental models** — the "why" behind the structure; how to think about
  this codebase. Write this as 2-4 sentences of real prose per model, the
  way you'd explain it out loud — this is the section most worth writing as
  a narrative rather than fragments, since its whole job is building
  intuition, not indexing facts. When the model is genuinely relational or
  hierarchical (a set of concepts that connect to each other more than they
  form a line of reasoning), a `mindmap` or `graph` diagram alongside the
  prose can make the shape click faster than paragraphs alone — use one
  when it adds something a sentence can't, not as decoration.

## Business Logic

- **Key rules** — table: `Rule | Where implemented | Edge cases`. Main
  rules, invariants. Where a rule is really a sequence of states an entity
  moves through (an order's status, a job's lifecycle, a request's
  processing states), add a `stateDiagram-v2` showing the states and valid
  transitions — this is usually clearer than prose for anything with more
  than two or three states, and prevents the reader from having to
  reconstruct the state machine from scattered `if` statements themselves.
- **Important functions** — table: `Function | What it does | Location`
  (chips). Say what the function accomplishes in context, not just its
  literal action — "rejects the order if inventory is insufficient" beats
  "checks inventory."
- **Gotchas — things to know before changing code** — bullet list of
  surprising behavior, hidden side effects, ordering dependencies, each with
  a chip. Write each as a short "why this matters" sentence, not just a
  label — a gotcha that isn't explained is just a warning sign with no
  content. If something couldn't be determined, flag it as a gap rather than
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

## Classes (class-bearing repos only)

Include this section **only when the repo's dominant language is
class-bearing** — it has a `class` keyword (Python, Java, Kotlin, C#, C++,
PHP, Ruby, Swift, Dart, TypeScript/JS) or structs-with-methods (Go
`type X struct`, Rust `struct` + `impl`). For such repos the Classes section
is the primary per-type API reference; the Function Index keeps module-level
and free functions instead of duplicating methods. Non-OOP repos (C, Go
without methods, Elixir, shell...) omit this section entirely and keep a
function-only index.

When there's a real hierarchy worth seeing at a glance — meaningful
inheritance, a handful of related interfaces/implementations, not just a
flat bag of unrelated types — open the section with a `classDiagram`
showing the relationships, before the per-type blocks. The diagram is a
map for orientation; the `<details>` blocks stay the authoritative
reference with the actual method-level detail. Skip the diagram for a
small number of unrelated, non-inheriting types — it wouldn't show
anything a scan of the block titles doesn't already.

### Per-type block

One `<details class="doc-block">` per class/struct, each with an `id` so every
other section can jump to it:

```html
<details class="doc-block" id="class-userservice">
  <summary>Class UserService — creates &amp; updates users</summary>
  <div class="block-body">
    <p>Role: wraps user persistence; the only path that hashes passwords.
       Constructed via <code>UserService()</code>. Inherits BaseService.</p>
    <table>
      <tr><th>Method</th><th>What it does</th><th>Location</th></tr>
      <tr><td>create(user)</td><td>validates, hashes pw, inserts row</td>
          <td>chip src/services/user_service.py:45-88</td></tr>
      <tr><td>deactivate(user)</td><td>soft-delete, schedules purge job</td>
          <td>chip src/services/user_service.py:132-150</td></tr>
    </table>
  </div>
</details>
```

Go/Rust/Swift structs-with-methods use the same shape with the kind label
and id prefix swapped (`Struct UserService`, `id="struct-userservice"`) so a
class and a struct never collide on an anchor.

### What belongs in each block

- The type's **role** and how it's obtained (constructor / factory /
  struct literal / DI wiring), with a chip.
- **Important methods** only — public API surface, lifecycle, entry points,
  "DANGER" methods. Same spirit as the Function Index: no every-getter
  listing.
- **Inheritance / interfaces / embedded structs / traits implemented**
  (informational, when it clarifies the type). If the user's language has
  abstract classes or interfaces worth naming as study anchors, mention them
  here — but do not open separate blocks for them.

### Slug + anchor rules (the linking contract)

- `id` = `class-` (or `struct-`) + the type name lowercased, stripped of
  spaces and punctuation; drop generic parameters (`HashMap<K,V>` → `hashmap`).
- If two types in the repo slug to the same id, disambiguate with the module
  path in both the `id` and the heading (e.g. `id="class-auth-user"`, heading
  `Class User (auth/user.py)`).
- **Every mention of a class anywhere in the doc links to it** — Architecture,
  Flows, Concepts, Business Logic, Function Index all use
  `<a href="#class-userservice">UserService</a>`. That's the point of the
  section: one authoritative per-type entry, linked from everywhere it's named.
- The template auto-opens the target `<details>` when a link jumps to it and
  auto-builds a sidebar "Classes" list from these blocks — you only author the
  blocks.

### Mirror behavior

`build_mirror.py` turns each block into a `### Class UserService` heading and
each `<a href="#class-...">` into `[UserService](#class-userservice)`
automatically. Heading anchors differ slightly across Markdown renderers
(GitHub/GFM slug matches the id; Obsidian uses the heading text verbatim), so
mirror class links are best-effort — the HTML is the authoritative
navigation. Don't hand-write mirror anchor markers.

## Optional sections (only when applicable)

### Database — schema overview, relationships, migrations/versioning, where queries live. Use `erDiagram` for schema relationships (this is what it's for — prefer it over a generic `graph` unless you specifically need node-level control mermaid's ER syntax doesn't give you). Keep diagrams readable (10-20 elements). Any mermaid diagram here also gets the `.diagram-cites` text file/line list beneath it (see "Diagrams: the text file/line list" above). Precede the diagram with a sentence or two on what the schema is modeling and any relationship that isn't obvious from the diagram alone (e.g. a soft-delete convention, a polymorphic association).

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

## Linked answers

`answer_slug(title) -> str`: lowercase the title, replace runs of non `a-z0-9` with one hyphen, strip edge hyphens, append `-2` on clash.

Reference block shape (place directly after the block that holds the quoted passage):

```html
<p class="answer-ref">Further reading: <a class="answer-link" href="answers/<slug>.html">Title</a></p>
```

Answer page tokens (`assets/answer.html` in this skill): `<!-- ANSWER_TITLE -->`, `<!-- ANSWER_BACK -->` (value: `../study.html#<section-id>`), `<!-- ANSWER_BODY -->`. The back link targets a section id that exists in `study.html`. The body holds plain paragraphs plus citation chips in the same markup as the study.

The template ships its own inline `<style>` block, back-link header, and copy-path script so the answer page renders like `study.html` (same tokens, typography, code blocks, tables, and `.cite` chips). Keep them; replace only the three tokens and the body. `review_study.py` rejects linked answer pages that have no `<style>` block or stylesheet link.
