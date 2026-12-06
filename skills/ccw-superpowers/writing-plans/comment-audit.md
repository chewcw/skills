# Comment Context Audit (every code block, both directions)

Code blocks in a plan get copy-pasted into real source files. A comment that made sense while you drafted it, because you had the spec, the plan, and the brainstorming conversation in context, becomes an orphan the moment the implementer commits it. Audit comments as you write them, not at the end.

**When the audit runs, no exceptions:**
- **New generation.** Every new code block, inline, before you move to the next step.
- **Updating.** Every code block you rewrite, split, merge, or extend while revising, before you move on.

Never batch this until the plan is finished. A comment you wrote forty steps back is one you will miss.

**The test:** could a human with only this repository checked out (no chat history, no external docs, no memory of this conversation) fully understand this comment? If no, fix it now.

**What to catch:**
- **Orphaned references.** "Per the spec", "per the plan", "per Task 3", "as discussed", "per approach B", "see the design doc", a ticket or session ID, or a bare "this"/"that" with no resolvable antecedent. The spec is usually not checked into the repo, so a comment pointing at it points at nothing.
- **Shorthand that assumes your context.** Internal names the plan never defines, reasoning left in your head, a rationale the reader must reverse-engineer from the diff.
- **Comments that restate the code.** Keep the "why": the constraint, the failure this prevents, the non-obvious tradeoff.

**How to fix:** state the actual reason inline in one or two sentences the reader can act on. If the reasoning lives elsewhere, point at a tracked, stable artifact: an issue URL, or a path to a file in the repo. Never a conversation, a session, or an uncommitted document. If a comment is already fine, leave it alone.

| Bad | Good |
|-----|------|
| `# per the spec, cache this` | `# Cache the lookup — the same key is read 3-4 times per request in the profile endpoint` |
| `# as discussed, we chose approach B` | `# Chose a dict over a list here: lookups are per-request, so O(1) beats O(n) at ~50k rows` |
| `# see spec.md for details` | `# Cap the batch at 500 rows — larger batches exceed the 30s statement timeout` |
| `# retry logic (Task 4)` | `# Retry up to 3 times with backoff — the upstream occasionally returns 503 on cold cache` |

The same test applies to `git commit -m` lines in the plan; implementers copy them verbatim. A commit message states what changed and why, on its own. "Implements the plan", "final fix", and "as specified" are orphans.

Plan prose gets the same treatment: an Interfaces block or step description that says "as discussed" or "per the spec" is the same orphan in a different costume.
