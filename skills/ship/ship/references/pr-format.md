# PR body format

This file owns the section order, the field rules, and the conditional sections for a PR body.
Render the core fields with `uvx --from chewcw-skill-msg@latest skill-msg render pr-body`.
Append each conditional section after the rendered core when its trigger holds.

## Core order

The core sections run in this order: What, Why, Closes, How, Merge, Tests, Review.

`Merge` appears only when a passed `merge_strategy` exists.
Insert it after `How` and before `Tests`.
With no passed strategy, insert no `Merge` section.

```markdown
## What
<one paragraph in behavior terms>

## Why
<one or two sentences with the issue link>

## Closes
Closes #<n>

## How
- <load-bearing decision>

## Merge
Preferred merge strategy: <value>.

## Tests
<exact command and counts from the last green run>

## Review
<loop and open findings, or clean>
```

## Field rules

- **What:** One paragraph in behavior terms.
- **Why:** One or two sentences with the issue link.
- **Closes:** One `Closes #<n>` line for each issue.
- **How:** Three to five load-bearing bullets. Do not write a file list.
- **Merge:** One line: `Preferred merge strategy: <value>.`
- **Tests:** Exact command and counts from the last green run. When the spec holds Success Criteria, fill Tests from the criteria receipts. One line per criterion names the SC ID and its exit code. Add a `RED:` line and a `GREEN:` line when both runs exist.
- **Review:** The review loop and open findings, or `clean`.
- **Evidence:** What a matching bundle verified and did not verify, plus media. Section 1b owns the bundle rules.

Keep every claim tied to a repo artifact.

## Conditional sections

Conditional sections sit after `Review` and before `Evidence`.
Add only the sections whose trigger holds. Do not add a heading for a false trigger.

### Spec and plan

Add this section when a spec or a plan names the issue.
List each path with its revision and its gate or seal state.
Use `Spec:` for the spec file and `Plan:` for the plan index.
For a spec, name `revision` and the `gate` value.
For a plan, name the seal state from `artefact plan verify`.

Example:

```markdown
## Spec and plan
- Spec: `<spec-path>` revision `<n>` (gate: `<value>`)
- Plan: `<plan-index-path>` (seal: verified)
```

Omit the spec line when no spec names the issue. Omit the plan line when no plan names the issue.

### Version

Add this section when the branch carries a release commit or a version bump.
State the resolved version, the tag state, and whether the branch pushed or published anything.
For no tag, say `no tag`. For no push, say `not pushed`. For no publish, say `not published`.

Example:

```markdown
## Version
- Resolved version: `<version>`
- Tag: `<tag-name or no tag>` (local only, not pushed)
- Published: `not published`
```

### Deviations

Add this section when the ledger or a report records a deviation.
Name each deviation and its reason. Use one bullet per deviation.
When no deviation exists, add no section.

Example:

```markdown
## Deviations
- <what differed from the plan> — <reason>
```

## Evidence last

`Evidence` stays last when a bundle matches. Section 1b owns the bundle lookup and paste rules.
With no matching bundle, add no `Evidence` section.

## Fallback headings with no tool

Use `What`, `Why`, `Closes`, `How`, `Merge`, `Tests`, `Review` as the core headings.
`Merge` appears only when a passed `merge_strategy` exists.
Add `Spec and plan`, `Version`, and `Deviations` only when their trigger holds.
Add `## Evidence` last only when a bundle matches.
