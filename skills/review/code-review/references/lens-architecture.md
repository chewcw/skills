<!-- Lens for `code-review`. Condensed English rendering of the architecture guide in
     awesome-skills/code-review-skill `reference/architecture-review-guide.md` (MIT).
     The upstream file is the fuller source. This copy is the review-sized version.
     `SKILL.md` supersedes this file where the two disagree. -->

# Architecture lens

Loads when the user names architecture or design fit, when the implied baseline runs, or
when the diff adds a module, a layer, a public interface, or a new dependency direction.

The question is not "is this good design" in the abstract. It is: does this change fit the
system that already exists, and if it introduces a new pattern, is that justified in the
diff itself?

## Dependency direction

- Dependencies point inward. A domain or business module that imports the framework, the
  ORM, or the HTTP layer has the arrow backwards.
- No cycles. If A imports B and B reaches back to A through any path, the change created a
  knot, and every later change pays for it.
- A new dependency between two existing modules is an architectural decision. It needs a
  reason in the diff or the PR body, not just an import line.
- Shared code that both sides import is a layer, not a utility drawer. Putting everything
  in `shared/` is how the direction disappears.

## Module boundaries

- Does the change put feature logic in a general-purpose module? Feature-specific rules in
  `shared/`, `common/`, `core/`, or `utils/` are a finding, even when the change is small.
  Keep the logic in the module that owns the concept.
- Is there a near-duplicate of an existing canonical helper? Reuse the canonical one. A
  bespoke copy is a finding with the helper named.
- Do the module's exports match its name? A module that exports twelve unrelated things
  has no boundary.
- Would a reader outside this module need to know an internal detail to use it? That is a
  leaky boundary.

## Abstraction level

- Every abstraction is a tax on the next reader. An interface with one implementation and
  no test seam is over-engineering. Report it and let `over-engineering-review` say so.
- Do not generalize until the third use case. A helper with two call sites is premature.
- The opposite failure is as real: the same twenty lines pasted three times is a missing
  abstraction. Report whichever one the diff shows.
- A pass-through wrapper that only renames a call adds indirection and no clarity. Delete
  it, or make it earn its place.

## Duplication and sharing

- Duplication is cheaper than the wrong shared abstraction. Say which one the diff has
  before recommending the merge.
- Two implementations of one concept that will drift apart are worse than two that are
  allowed to diverge. Look for the third case before recommending a shared module.
- Copy-paste variants with one edited line are a finding: name the parameter that should
  have been extracted, or the caller that should have stayed inline.

## Layer rules

- Is there a layer list in the repo conventions, `AGENTS.md`, or an ADR? If yes, a
  violation is Important. If no, judge on dependency direction alone and say so.
- A diff that contradicts an Accepted ADR is a blocking finding. Name the ADR id and the contradicting lines. The fix is a new ADR that supersedes the old one, agreed before merge. A silent deviation is not a fix. The replacement ADR goes through the `grill-to-spec` skill before merge. Review writes no ADR. If that skill is not installed, keep this finding blocking. Park the item to `human:triage` naming the ADR id. An unattended spec run drafts Proposed only, so merge waits for a human yes.
- Orchestration and business logic read separately or they tangle. A handler that validates input,
  computes, and writes in one body is three layers in one function.
- A refactor that relocates complexity has fixed nothing. Count the concepts a reader must
  hold. If the "cleaner" version leaves that count unchanged, the change did not simplify,
  it moved. Prefer the version where a branch, a mode, or a layer disappears.

## Extensibility

- Judge the extension point the diff actually adds, not the one a future feature might want.
- A plugin registry, event bus, or strategy map with one strategy is speculative. Name the
  second caller or drop it.
- A configuration option that only one call site sets is a constant with extra steps.

## Pattern fit

- Does the diff follow an existing pattern in this repo? Cite the file that establishes it.
- Does it introduce a new pattern? Ask what the existing pattern could not do. "Cleaner"
  is not an answer. The codebase consistency it breaks is a real cost.
- Pattern name dropped into a comment or a name (`Factory`, `Repository`, `Adapter`)
  without the shape behind it is a finding. The name is documentation, not design.

## Red flags

- Circular dependency introduced or widened
- Feature logic in a shared or general-purpose module
- A new dependency direction with no stated reason
- A refactor that moves the same number of concepts elsewhere
- An abstraction with one implementation and no test seam
- A new pattern where an existing one fit
- A file pushed past a healthy size with no decomposition

## Reporting

One line each, in the ledger format the parent skill defines. State the direction of the
change you want, not only the thing you dislike.

```
Important, src/billing/invoice.ts:8, dependency: billing domain imports the HTTP client;
inject the client from the caller, or move the call behind the existing `InvoiceGateway`
Minor, src/shared/format.ts:120, boundary: tax rounding is billing logic living in shared;
move to `billing/money.ts` and import it there
```

## Checklist

- [ ] No new cycle, no backwards dependency arrow
- [ ] No feature logic added to a shared or general-purpose module
- [ ] No near-duplicate of an existing canonical helper
- [ ] The abstraction a reader must hold is justified by a second real caller
- [ ] Orchestration and business logic did not merge into one body
- [ ] A refactor reduced the concept count, not the line count
- [ ] Any new pattern names what the existing one could not do
