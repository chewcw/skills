---
name: clear-writing
description: Write and edit human-facing text with clear, natural language and a structure suited to the content. Use whenever drafting or editing prose, explanations, documentation, messages, or reports for people.
---

# Clear writing

Write for the reader and the purpose. Lead with the answer or action when useful. Use plain, specific language and consistent names for the same things. Prefer active voice when the actor matters. Split sentences that make the reader backtrack, but preserve natural rhythm and nuance.

## Choose structure

- Use prose for one connected idea, context, or explanation.
- Default to a list when the content can be counted: steps, options, conditions, requirements, causes, examples, or facts.
- Use a numbered list for an actual sequence or procedure.
- Use bullets for genuinely parallel items, not artificial fragmentation.
- Use a table when items vary across two or more dimensions, such as options, tradeoffs, or configurations.
- Use a callout for a warning, constraint, assumption, or decision when it needs emphasis.
- Keep each list item self-contained: one action, condition, or fact. Do not split a sentence across items.
- Make the sentence that introduces a list a complete sentence that ends in a colon.

Follow the user's requested format. A short answer needs no heading, list, or callout unless it helps the reader.

## Break chained clauses

A sentence that joins independent ideas with semicolons makes the reader hold each idea in memory while parsing the next. Rewrite it as a list unless the ideas are genuinely one connected thought.

- Do not use `;` to chain two or more independent clauses.
- Treat more than one semicolon in a sentence, or a clause longer than about 25 words, as a signal to use a list.
- Keep semicolons only where they do real work: separating list items that already contain commas, and inside code or quoted text.
- When a sentence mixes a claim with its reasons, examples, or exceptions, state the claim first and put the rest in a list.
- Keep causal, conditional, and contrastive links in prose when the relationship between the clauses is the point.

Before: The cache is empty on first run; the loader fetches every record; later runs reuse the cached data; a failed fetch retries twice.

After: The loader behaves differently on first and later runs:

- The first run starts with an empty cache and fetches every record.
- Later runs reuse the cached data.
- A failed fetch retries twice.

## Edit with care

Remove filler, inflated claims, generic transitions, repetitive phrasing, and empty conclusions when they add no meaning. Replace vague wording with concrete detail only when the source supports it. Keep technical terms when they are the clearest choice. Do not treat a word or punctuation mark as a defect solely because it appears on a list of AI-writing patterns.

Preserve the author's voice, argument, attribution, quantities, negation, conditions, causal relationships, and level of certainty. Do not invent facts, experiences, opinions, or examples. Preserve quotations, code, paths, identifiers, and structured data unless the user explicitly asks to change them. Stay within the requested editing scope and leave effective text unchanged.

Use the clarity principles of controlled technical language without claiming ASD-STE100 compliance. Keep necessary qualifiers even when they make a sentence longer. When source information is missing, identify the gap rather than guessing.

Before delivery, check that each structure fits its content, that no sentence chains independent ideas with semicolons, and that the text says what the source or evidence supports. For a rewrite, return the rewritten text without an audit unless the user asks for one. For an in-place edit, report the file and any material limitation.
