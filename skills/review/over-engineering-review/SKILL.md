---
name: over-engineering-review
description: >
  Code review focused exclusively on over-engineering. Finds what to delete:
  reinvented standard library, unneeded dependencies, speculative abstractions,
  dead flexibility. One line per finding: location, what to cut, what replaces
  it. Use when the user says "review for over-engineering", "what can we
  delete", "is this over-engineered", "simplify review", or invokes
  /over-engineering-review. Complements correctness-focused review, this one only
  hunts complexity.
---

## Defaults

Every question here names one default, marked `[default]` on one option.
Silence takes it. So does a run with no human present.
Say which default you took, and why, in one line.
A gate that decides whether work proceeds defaults to no.
A default never publishes, deletes, tags, merges, or rewrites shared history.

Review diffs for unnecessary complexity. One line per finding: location, what
to cut, what replaces it. The diff's best outcome is getting shorter.

## Entry gate

- Search the session and repo first for the target. Sources: files this session touched, the current diff, or a named PR.
- With a named target or one candidate, use it with no ask. State an inferred target in one line: `Took <input> because <evidence>. Reply <other input> to change it.` With no human, put that line in the report.
- With zero or several candidates, stop and ask: "What should I review for over-engineering? Give me the diff or files." Do not move on until you get it. Default: name the missing diff or files and stop. Silence takes it.
- Do not search the repo for complex code.

Zero candidates stop with the missing diff named.
Several candidates ask once, with stop as the stated default.

## Format

`L<line>: <tag> <what>. <replacement>.`, or `<file>:L<line>: ...` for
multi-file diffs.

Tags:

- `delete:` dead code, unused flexibility, speculative feature. Replacement: nothing.
- `stdlib:` hand-rolled thing the standard library ships. Name the function.
- `native:` dependency or code doing what the platform already does. Name the feature.
- `yagni:` abstraction with one implementation, config nobody sets, layer with one caller.
- `shrink:` same logic, fewer lines. Show the shorter form.

## Examples

❌ "This EmailValidator class might be more complex than necessary, have you
considered whether all these validation rules are needed at this stage?"

✅ `L12-38: stdlib: 27-line validator class. "@" in email, 1 line, real validation is the confirmation mail.`

✅ `L4: native: moment.js imported for one format call. Intl.DateTimeFormat, 0 deps.`

✅ `repo.py:L88: yagni: AbstractRepository with one implementation. Inline it until a second one exists.`

✅ `L52-71: delete: retry wrapper around an idempotent local call. Nothing replaces it.`

✅ `L30-44: shrink: manual loop builds dict. dict(zip(keys, values)), 1 line.`

## Scoring

End with the only metric that matters: `net: -<N> lines possible.`

If there is nothing to cut, say `Lean already. Ship.` and stop.

## Boundaries

Scope: over-engineering and complexity only. Correctness bugs, security holes
(route those to `security-review`), and performance are explicitly out of scope.
Route them to the review pass, not this one. A single smoke test or `assert`-based
self-check is the minimal-implementation minimum, not bloat, never flag it for deletion.
Does not apply the fixes, only lists them.
"stop over-engineering-review" or "normal mode": revert to verbose review style.
