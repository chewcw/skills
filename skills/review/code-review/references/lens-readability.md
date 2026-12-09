<!-- Lens for `code-review`. Authored here from addyosmani/agent-skills
     `code-review-and-quality` (MIT) sections "Readability & Simplicity",
     "Structural Remedies" and "Red Flags", condensed and rewritten.
     `SKILL.md` supersedes this file where the two disagree. -->

# Readability lens

Loads when the user names readability, or when the implied baseline runs and the diff
adds more than a few lines of new logic. Scope stays the diff. The full changed file is
context for reading, never a target.

The test: could a reader who has only this repo follow the code without asking the
author? Every finding cites the rule below that it breaks.

## Naming

- A name that needs a comment to explain it is the wrong name. Fix the name, drop the
  comment.
- `data`, `result`, `temp`, `info`, `manager`, `handler`, `processor`, `utils` carry no
  meaning. Name the thing, not its type.
- One concept, one word. Reading `fetch` here, `load` there, and `get` over there for the
  same operation means the codebase has three concepts where it has one.
- A boolean reads as a question: `isReady`, `hasAccess`, `canRetry`. `flag` and `status2`
  do not.
- A name that states a lie is Critical, not Minor. `validateUser` that also writes to the
  database is misnamed, and the next caller will trust it.

## Control flow

- Read the function top to bottom and count the places the reader must hold an idea open.
  Every nested `if` holding a second idea is a finding.
- Guard clauses and early returns over nesting. Three levels of indent is a structural
  finding, not a style nit.
- Nested ternaries: always a finding. Named conditionals or an `if` block.
- A comment is not a substitute for structure. `// only when the flag is set and the user
  is not the owner` describes a missing named predicate.
- A function that does one thing reads as a list of steps. If you cannot describe it in one
  sentence without "and", it does two things.

## Size and structure

- Count the lines the diff adds to one function. Past ~50, ask whether it is two functions.
- `~100 lines changed` is comfortable, `~300` is acceptable for one logical change,
  `~1000` wants splitting. Ignore this when the change is a deletion or an automated
  refactor the reviewer only needs to verify for intent.
- Watch total file size, not only diff size. A small diff that pushes a file past ~1000
  total lines is a signal to decompose before adding more.
- A new conditional bolted onto an unrelated flow is a design finding, not a nit. Push the
  logic into its own helper, state, or policy.

## Dead artifacts

- Unreachable code, unused parameters, `_unused` placeholders, `// removed` comments,
  backwards-compatibility shims nobody calls.
- A no-op assignment or a setter that only stores the value it was given.
- List what you found and **ask before deleting**. Name each item and its replacement. Do
  not silently delete code you are not sure about.
- Do not report dead code that already existed at BASE as a finding against this diff.
  Name it separately if it matters.

## The missing model

Repeated conditionals on the same shape mean there is no model. Three branches on the
same discriminator in a row are a dispatcher, not three decisions. Report it as one finding
with the shape named.

The remedy is the finding. Every structural finding names the move, not just the problem:
collapse the branches into one flow, replace the chain with a dispatcher, extract the
helper, split the file, or delete the wrapper. A review that says "this is complex" and
stops has done half the job.

## Cleverness

- A one-liner that survives three reads is not clever, it is expensive. Say which line
  needed how many reads.
- Bit arithmetic, chained `reduce`, and regex with named groups all earn their place only
  when the alternative is longer and less clear.
- Symmetry matters more than brevity: two similar paths written the same way read faster
  than one path compressed.

## Comments

- A comment that restates the code is noise. A comment explaining *why* is the only kind
  worth keeping.
- A comment that will lie after the next change is a liability. Prefer the name.
- Run the `comment-context-audit` short test when the diff adds comments: could a reader
  with only this repo understand it?

## Reporting

One line each, in the ledger format the parent skill defines:
`severity, file:line, rule broken, what, why`.

```
Important, api/retry.ts:44, missing model: three branches on `err.kind` dispatch to
near-identical paths, collapse into one table keyed by kind
Minor, api/fetch.ts:12, naming: `data` holds the parsed response, rename to `parsed`
```

## Checklist

- [ ] Every new name states what the thing is, without a comment
- [ ] No nested ternary reached the diff
- [ ] No function grew past ~50 added lines without a stated reason
- [ ] No new conditional was bolted onto an unrelated flow
- [ ] Repeated conditionals on one shape were reported as one finding with a remedy
- [ ] Dead artifacts listed, deletion asked for, base-code dead code not blamed on this diff
- [ ] Each structural finding names the move, not just the problem
