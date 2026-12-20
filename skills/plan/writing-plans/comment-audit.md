# Comment Audit (every code block, both directions)

Code blocks in a plan get copy-pasted into real source files.
A comment makes sense while you draft it.
You hold the spec, the plan, and the chat in context.
The same comment becomes an orphan the moment the implementer commits it.
Audit comments as you write them, not at the end.

**When the audit runs, no exceptions:**
- **New generation.** Every new code block, inline, before you move to the next step.
- **Updating.** Every code block you rewrite, split, merge, or extend while revising, before you move on.

Never batch this until the plan is finished.
A comment you wrote forty steps back is one you will miss.

**The test:** does this comment match an exception in the no-comments skill?
Assume that reader has only this repository checked out.
That reader has no chat history and no external docs.
If no exception applies, delete the comment now.

If the no-comments skill is not installed, use this test instead.
Delete the comment unless it records a limit that code cannot show.

**What to catch:**
- **Orphaned references.** These are "Per the spec", "per the plan", "per Task 3", "as discussed", and "per approach B".
  The list continues with "see the design doc", a ticket or session ID, and a bare "this" with no resolvable antecedent.
- **Shorthand that assumes your context.** An internal name the plan never defines.
- **Comments that restate the code.** Delete these comments. Code carries the meaning.

**How to fix:**
- Delete the comment when no exception applies.
- Encode a constraint in a type, a test, a runtime check, or a lint rule when code can carry it.
- Keep a short comment only for a proven exception. One proof is a database timeout that code cannot show.
- Point only at a tracked, stable artifact. Never point at a conversation or an uncommitted document.

| Bad | Good |
|-----|------|
| `# per the spec, cache this` | No comment. Name the cache lookup by its purpose. |
| `# as discussed, we chose approach B` | No comment. Name the function for the chosen method. |
| `# see spec.md for details` | No comment. Put the limit in a named constant with a test. |
| `# retry logic (Task 4)` | No comment. Name the retry helper for the upstream result. |
| `# Cap the batch at 500 rows — larger batches exceed the 30s statement timeout` | Keep. The limit comes from the database. Code cannot show that source. |

The same test applies to `git commit -m` lines in the plan.
Implementers copy them verbatim.
State what changed and why, on its own.
"Implements the plan", "final fix", and "as specified" are orphans.
The commit skill holds the full ban list.
If the commit skill is not installed, state what changed and why in the message itself.
Name no plan, chat, or session reference.

Plan prose gets the same treatment.
An Interfaces block or step description that says "as discussed" or "per the spec" is the same orphan in a different costume.
