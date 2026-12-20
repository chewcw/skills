---
name: glossary
description: Reads and maintains the project glossary as one file of project terms, definitions and avoided synonyms. Use when asked what a term means, to add or change a term, to reconcile terms, or when another skill hands over a settled term. Triggers include glossary, terminology, what does X mean, define a term, rename a term, and reconcile terms.
compatibility: Requires ai-path and artefact on PATH or via uvx. Run with uvx --from chewcw-ai-path@latest ai-path && uvx --from chewcw-artefact@latest artefact
---

# Glossary

The project glossary is one Markdown file of project terms. It is the shared vocabulary for the SDLC. Any skill can read it with `ai-path get glossary --name GLOSSARY.md`.

**Announce at start:** "I'm using the glossary skill to work on the project glossary."

## Defaults

Every question here names one default, marked `[default]` on one option.
Silence takes it. So does a run with no human present.
Say which default you took, and why, in one line.
A gate that decides whether work proceeds defaults to no.
A default never publishes, deletes, tags, merges, or rewrites shared history.

## Where the glossary lives

The `glossary` kind is a flat `ai-path` kind. Run `ai-path get glossary --name GLOSSARY.md` to read the file. Run `ai-path put glossary --name GLOSSARY.md --force` to write it. Treat the kind as a flat store, not a directory to interpolate.

Where neither `ai-path` nor `uvx` is available, use `docs/glossary/GLOSSARY.md` and say once that you fell back to it.

If `GLOSSARY.md` or `TERMINOLOGY.md` already exists outside that path, ask which file is the glossary. Use that file in place. Never create a second copy.

## Format

One optional section appears per bounded context. Each table has three columns.

Render the glossary skeleton with `artefact format --kind glossary --target file`. Add one section per bounded context. Keep rows alphabetical inside a section.

Fallback header, for a run with no tool: Term, Definition, Avoid.

Rules for the file:
- Each row holds one concept. The `Term` cell is the only preferred name.
- `Definition` is one or two sentences in project words.
- `Avoid` lists rejected synonyms separated by commas. It can be empty.
- Include only project-specific or ambiguous terms. Do not include general programming words.
- A replaced term keeps a row whose definition is `Don't use; say <new term>`. Delete that row when the old name appears nowhere outside the glossary.
- Keep rows alphabetical inside a section.
- A human may edit the file. This skill is the only agent writer.

## Modes

The skill has three modes. Pick the mode from the request.

### Look up

This is the default mode. Read the file and answer with the definition, the context and the `Avoid` list. When a term is absent, say "no entry" and offer to draft one.

### Add or update

Before writing a term, compare it with every row.
- Match the same term ignoring case as an exact duplicate. Offer to update that row.
- Match an abbreviation and its expansion, or a term with the same meaning, as a near-duplicate. Ask which term to keep.
- Match the same name in another context as a context conflict. Ask which context owns the term.

Draft one row with the three columns. Show the row before you write it. Write after a yes. A request that says to go ahead takes the default.

Create the file when the repository has no glossary yet.

### Reconcile

Read the whole file and show all findings at once.
- Report exact duplicate rows and near-duplicate rows.
- Report a replaced row whose old name appears nowhere outside the glossary.
- Report rows that are not alphabetical inside their section.
- Ask before you delete any row. Apply the approved edits in one write.

Never rename a code identifier. Propose a rename table instead.

## Report

End every run with the glossary path and the terms added, changed or deleted. Name any term left for the user to confirm. Say which default you took, and why.
