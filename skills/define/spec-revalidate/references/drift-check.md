# The drift check

A spec records the commit it was checked against (`base`) and the existing code it
assumes (`touches`). This procedure compares both against the current tree and answers
one question: does this spec still describe the code I am about to change?

Run it before a plan is written, and before a sealed plan is claimed.

## 1. Read the two fields

Read `base` and `touches` from the spec frontmatter. Write the paths out by hand from the
`touches` list. Do not expand them with a shell expression: one path with a space, or one
failed expansion, turns the report clean when it is not.

- `touches: []` means the spec assumes no existing code. Skip to step 4 and say so in one
  line.
- No `base:` field means the spec predates this check. Say that once and treat the spec
  as unverified. Do not stop the run.

A spec recovered by `uvx --from chewcw-work-queue@latest work-queue recover-spec` carries a `base`. That base is the commit the
recovery ran at, not the commit its gate passed at. This check still runs on it. A
`CLASS: review` result means work landed while the file was missing.

## 2. Run the drift check

```bash
uvx --from chewcw-artefact@latest artefact spec drift <spec>
```

A landing caller adds `--target <ref>` for the branch the work lands on. Fetch that ref first. Without `--target`, the compare ref is `HEAD`.

Add `--plan-index <file>` when a plan index exists. Read the report block. Map its class:

- `unverified`: the spec predates this check. Say that once and continue. Post one entry, then plan.
  Run `uvx --from chewcw-work-queue@latest work-queue chronicle --issue <n> --step revalidate --detail class=unverified --detail base=none`.
  Use the issue from the spec `issue:` field.
  Post only when the run holds the claim.
  A run without a claim posts nothing and says so in the report.
- `clean`: the spec still holds. Post the entry, then stop here and plan.
  Run `uvx --from chewcw-work-queue@latest work-queue chronicle --issue <n> --step revalidate --detail class=clean --detail base=<base>`.
  Use the issue from the spec `issue:` field.
  Post only when the run holds the claim.
  A run without a claim posts nothing and says so in the report.
- `semantic-stop`: report and stop.
- `review`: read the moved-path diff.

Diff `<base>` against the target ref. The target ref is the `--target` value when the caller passed one. The target ref is `HEAD` when the caller passed no target.

```bash
git diff <base>..<target-ref> -- <paths>
```

Then go to the classify step.

## 4. Check the symbols the spec cites

Take every symbol named in Implementation Decisions and Seams. Each one must still
resolve.

```bash
git grep -n '<symbol>' -- <path>
```

No output means the symbol is gone. That is drift even when step 2 came back clean,
because a spec can rely on a symbol that lives outside every path it listed. Add the
missing path to `touches` before you move on.

## 5. Classify

**Mechanical.** The code moved and no decision in the spec is now wrong. A rename, a moved
file, a changed signature, a new parameter with a default. Every decision the spec made
still describes a world that exists.

**Semantic.** A decision the spec made is now false. The code removed a capability the spec
relied on, changed a constraint it assumed, or contradicts a line under Solution,
Implementation Decisions, Out of Scope, or User Stories.

When the diff shows both, the class is semantic. A rename inside a decision that is also
now wrong does not make the whole thing mechanical.

Report before acting, one screen:

```
DRIFT: <spec path>
BASE: <short sha>, <n> commits over <paths>
CLASS: mechanical | semantic
MOVED: <up to three paths>
DECISION: <the spec line the code contradicts; semantic only>
NEXT: <one command>
```

Copy `BASE:` and `MOVED:` from the drift report.

## 6a. Mechanical: amend in place, with a yes

Print the amendment as a unified diff of the spec lines that change. Ask once. On a yes:

- apply those lines.
- set `base` to `git rev-parse HEAD`.
- When `issue:` names a real issue, run `uvx --from chewcw-work-queue@latest work-queue sync-spec --spec <spec>`.
- After a successful sync, post one entry under the same yes.
  Run `uvx --from chewcw-work-queue@latest work-queue chronicle --issue <n> --step revalidate --detail class=mechanical --detail base=<old base> --detail new-base=<new base> --detail sync=comment`.
  Use `sync=body` for a body-published spec.
- When the sync exits non-zero, post one entry with `sync=failed` before the stop.
  Use the same call with the other details unchanged.
  Stop before planning. Report the same command as the retry.
Do not add a `## Revisions` row. Do not bump `revision`. A rename is not a direction change.

Example of the shape, from a spec line that named a function:

```diff
--- <specs-dir>/2026-12-05-quota-design.md
+++ <specs-dir>/2026-12-05-quota-design.md
@@
-- `saveFilter` rejects a duplicate key.
+- `upsertFilter` rejects a duplicate key.
```

Then continue planning unless the sync failed. Nothing else changes in the spec file.

## 6b. Semantic: stop, and route

- A human is present: name the affected sections and route to `grill-to-spec` limited to
  those sections. That run bumps `revision`, and the plan that follows re-plans only the
  affected tasks.
- Nobody is present: park the issue.

```bash
uvx --from chewcw-work-queue@latest work-queue park --to human:triage --reason "spec stale: <what the code contradicts>"
```

- A semantic result posts no chronology entry. The park comment is the entry.

Do not plan, and do not edit the spec alone. A spec that changes meaning with no person in
the loop is worse than a stale one, because the next reader trusts it.

## What this never does

- Never edits a spec without a yes.
- Never plans from a spec whose class is semantic.
- Never compares against `origin/main`. A skill cannot assume a remote exists.
- Never writes beyond the amendment in 6a, the spec sync it calls, and the chronology post in 6a.
  That post sits inside the same yes.
  Clean and unverified entries post as part of the claimed run with no extra yes.
