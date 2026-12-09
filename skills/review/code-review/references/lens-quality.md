<!-- Lens for `code-review`. Condensed English rendering of
     awesome-skills/code-review-skill `reference/code-quality-universal.md` (MIT).
     The upstream file is the fuller source; this copy is the review-sized version.
     `SKILL.md` supersedes this file where the two disagree. -->

# Quality lens

Loads when the user names code quality, reuse, or "is this the right shape", when the
implied baseline runs, and always when the diff adds a helper, a parameter, a flag, or a
new state variable.

This lens hunts the specific anti-patterns that a generic readability pass walks past. Each
one is a shape, not a taste, so each finding is checkable.

Boundary: complexity for its own sake belongs to `over-engineering-review`. Interior design
and dependency direction belong to the architecture lens. This lens covers the shapes in
between.

## Reuse audit

Before accepting new code, search for the existing thing.

- Grep for the function name's concept, not just the name. Adjacent files, shared modules,
  the standard library, and the framework's already-installed helpers all count.
- A new helper that duplicates an existing one: report it and name the existing one.
- A new helper that duplicates the standard library: name the function.
- A new dependency doing what the platform already does: name the feature.
- Say what you searched. "I found nothing similar" with no search behind it is an opinion.

## Parameter sprawl

- A parameter list growing past four is a shape trying to become an object. Count them,
  and name the object the parameters describe.
- A boolean parameter that switches behaviour inside the function is two functions wearing
  a coat. Report it: split, or name the policy.
- A parameter passed through three layers unchanged means the layer is not a layer.
- A default value that hides a required decision: the caller no longer knows it made a
  choice. Report it when the default is silent and wrong for one caller.

## Leaky abstraction

- The caller must know an internal detail to use the function correctly: that is the leak.
- A return type exposing the storage shape (`row`, `record`, a raw cursor) leaks the
  database into every caller.
- An error type that forces the caller to inspect the implementation is unexplained
  beyond that switch: a driver code compared at the call site means the layer leaked.
- A "temporary" escape hatch — a public setter, a mutable field, a `// do not use` — is
  permanent. Report it.

## Stringly typed

- Raw strings where a constant, enum, or union exists: a finding, with the type named.
- A status string compared in three places means the state machine belongs in one place.
- A magic number repeated in the diff: name the constant that should hold it.

## No-op updates and redundant state

- A state update that assigns a value already held, or fires unconditionally on every
  render, request, or event: report it, it costs a re-render or a write.
- A state variable that can be derived from another is redundant state. Name the
  derivation. Two sources of one truth drift.
- A cache with no invalidation path is a bug waiting for the second write. Report it.

## TOCTOU

- Check-then-act across an `await`, a lock boundary, or a transaction boundary is a race,
  even in single-threaded runtimes. Report the window.
- `if (exists) { read }` is two operations. The correct shape is one operation that fails,
  or one inside the same transaction or lock.
- File existence checks before an open, permission checks before a write, and balance
  checks before a debit are the three most common instances. Name which one the diff has.

## Over-broad reads

- `SELECT *` on a table the diff only partly needs: name the columns.
- Fetching a whole collection to use one element: name the filter that should have been in
  the query.
- Loading a full record to check one boolean: report it.
- Reading more than the operation needs is also a security finding when the extra fields
  are sensitive. Say so, and route it through the security lens.

## Copy-paste variants

- Two blocks identical except for one identifier: name the parameter to extract.
- Two blocks identical except for a whole different tail: do not merge them, the shared
  prefix is the only candidate.
- Three copies is a pattern. Report it as one finding, with the three locations.

## Reporting

One line each, in the ledger format the parent skill defines. Name the replacement, not
only the anti-pattern.

```
Important, src/orders/create.ts:31, TOCTOU: balance read then written across an await;
move the check inside the same transaction as the debit
Minor, src/http/client.ts:5, stringly typed: 'POST' literal repeated 6 times in this file;
use the `Method` union already exported by `src/http/types.ts`
```

## Checklist

- [ ] I searched for an existing helper, and can say where I looked
- [ ] No new parameter pushed a list past four without a named object
- [ ] No boolean switch-parameter that is really two functions
- [ ] No return value or error type forcing callers to know the implementation
- [ ] No raw string or magic number where a type or constant exists
- [ ] No no-op update, no derived state stored twice, no cache with no invalidation
- [ ] No check-then-act across an await, lock, or transaction boundary
- [ ] No reads wider than the operation needs
- [ ] Copy-paste variants reported once, with every location named
