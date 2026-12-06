<!-- Vendored from `grill-to-spec/references/issue-publishing.md`. Keep both copies in sync when the contract changes. This vendored copy keeps `triage` installable on its own. `scripts/publish_spec.sh` commands below run from the spec skills (`grill-to-spec` / `spec-from-issue`), not from this skill. -->

# Publishing the spec to a GitHub issue

Mechanics for Phase C. The rules live in `SKILL.md`; this file holds the contract and the commands. Labels are not here: the rung moves through `work-queue`.

Run everything from the target repo. `GH_REPO=owner/name` overrides the repo.

## Resolve the target first

1. **An issue the user named wins.** A URL, `#12`, an `agent:spec` ticket. No search, no new issue.
2. **Search open issues.** Topic keywords, not the exact title. Show what came back and ask which one, if any.
3. **Create only when nothing matches.**

```bash
scripts/publish_spec.sh search "group enable logging"
```

## Two shapes, pick one, never both

| Target | Where the spec goes |
|---|---|
| No issue exists | New issue. Body = spec, frontmatter stripped. |
| Issue exists (bug report, feature request, `agent:spec` ticket, user-named) | New comment on that issue. Body stays untouched. |

Never overwrite an existing issue body. It holds the reporter's words, or the ticket's Outcome and Boundary. The spec is an addition, so it is a comment.

Run `work-queue init` once first, or `--label` will fail: `gh` refuses to attach a label the repo does not have.

```bash
# existing issue: comment, body untouched
scripts/publish_spec.sh publish --spec .ai/specs/2026-01-01-x-design.md \
  --topic x --issue 12

# new issue: the labels are attached at creation so the fail-closed Action does not
# park it in the human lane for a second. Exactly one kind label is required, because
# an issue tagged at creation never passes the move gate that demands one.
scripts/publish_spec.sh publish --spec .ai/specs/2026-01-01-x-design.md \
  --topic x --new --label kind:feature --label agent:plan
```

`--dry-run` prints what it would do and touches nothing. Use it when the user is watching and you want to show the plan first.

Publishing sets no labels on an existing issue. After it succeeds, move the rung:

```bash
work-queue move --issue 12 --to agent:plan \
  --spec .ai/specs/2026-01-01-x-design.md
```

## The marker

A spec comment starts with a marker on its own first line. The marker is the only addition; the rest is byte-identical to the spec file minus frontmatter.

```
<!-- spec: <topic> -->

## Problem Statement
…
```

Recovery keys on the marker, never on "last comment", so later chatter cannot corrupt it. Re-running compares against the newest marked comment and posts nothing when identical. `work-queue move` also requires the marker before it will move the issue: a spec that was never published is not a published spec.

Only a spec with `gate: passed` in its frontmatter gets a marker. `publish_spec.sh` refuses a file that records `gate: failed`, and it treats an absent `gate:` as passed, so specs written before the field existed still publish.

## Issue fields

| Field | Value |
|---|---|
| Title | `<topic>` when created; leave an existing title alone |
| Labels | none on an existing issue. `--label` applies only at creation |
| Body | spec markdown, nothing else (new issue only) |
| Comment | `<!-- spec: <topic> -->`, blank line, spec markdown (existing issue only) |
| Kind | `--new` requires exactly one `kind:` label. An existing issue already has one from `work-queue kind` |

## Write it back into the file

The script prints the issue URL. Put the number and the shape into the spec's frontmatter — `issue:` and `spec_in:` — as described in the spec-format doc shipped with the spec skills. `work-queue verify` reads `issue:` to prove the label matches an artefact; a wrong number makes the issue look unspecced.

## Failure cases

- **A failed gate.** The script exits 1 when the frontmatter records `gate: failed — …`. That is not a bug to work around: the marker is what makes an issue look specced, so a refused draft does not get one. Answer the recorded line, re-run the gate, then publish.

- **Over 65536 bytes.** GitHub rejects the body or comment. The script stops with an error. Do not truncate: keep the file, open the issue with a link to it, and say the body did not fit.
- **No `gh`, not authenticated, not a GitHub repo, no write access.** The script exits 2. Write the file, set `status: local-only`, skip the issue, and continue. Do not run the `work-queue move` that follows: with no published marker and a status other than `ready` it refuses, and the rung correctly stays where it is. The full contract is `work-queue docs` → No tracker.
- **Repo not found.** `gh` reports it. Check the remote, then retry. Do not fall back to creating a different repo.

## Reading it back

```bash
work-queue list --stage agent:plan
work-queue claim --stage agent:plan     # prints the spec path
scripts/publish_spec.sh recover --issue 12 > .ai/specs/2026-01-01-x-design.md
```

`recover` prints the newest marked spec comment, or the issue body when no marked comment exists. Use it when the file is gone and the issue is all that is left.
