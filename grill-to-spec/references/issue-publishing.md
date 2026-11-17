# Publishing the spec to a GitHub issue

Mechanics for Phase C step 6. The rules live in `SKILL.md`; this file holds the contract and the commands.

Run everything from the target repo. `GH_REPO=owner/name` overrides the repo.

## Resolve the target first

1. **An issue the user named wins.** A URL, `#12`, a `ready-to-spec` ticket. No search, no new issue.
2. **Search open issues.** Topic keywords, not the exact title. Show what came back and ask which one, if any.
3. **Create only when nothing matches.**

```bash
scripts/publish_spec.sh search "group enable logging"
```

## Two shapes, pick one, never both

| Target | Where the spec goes |
|---|---|
| No issue exists | New issue. Body = spec, frontmatter stripped. |
| Issue exists (bug report, feature request, `ready-to-spec` ticket, user-named) | New comment on that issue. Body stays untouched. |

Never overwrite an existing issue body. It holds the reporter's words, or a ticket's Outcome and Boundary. The spec is an addition, so it is a comment.

```bash
# existing issue: comment, body untouched
scripts/publish_spec.sh publish --spec .ai/specs/2026-01-01-x-design.md \
  --topic x --gate pass --issue 12

# new issue
scripts/publish_spec.sh publish --spec .ai/specs/2026-01-01-x-design.md \
  --topic x --gate pass --new
```

`--gate pass` sets `spec` + `ready-for-agent` and clears `needs-triage` / `ready-to-spec`. `--gate fail` sets `spec` + `needs-triage` and clears `ready-for-agent`. Without `--gate`, the script refuses to run.

`--dry-run` prints what it would do and touches nothing. Use it when the user is watching and you want to show the plan first.

## The marker

A spec comment starts with a marker on its own first line. The marker is the only addition; the rest is byte-identical to the spec file minus frontmatter.

```
<!-- spec: <topic> -->

## Problem Statement
…
```

Recovery keys on the marker, never on "last comment", so later chatter cannot corrupt it. Re-running compares against the newest marked comment and posts nothing when identical.

## Issue fields

| Field | Value |
|---|---|
| Title | `spec: <topic>` when created; leave an existing title alone |
| Labels | `spec`, plus `ready-for-agent` if the readiness gate passed, else `needs-triage` |
| Body | spec markdown, nothing else (new issue only) |
| Comment | `<!-- spec: <topic> -->`, blank line, spec markdown (existing issue only) |

Spec file frontmatter, so the link works in both directions:

```yaml
---
topic: <topic>
status: ready-for-agent   # or needs-triage, or local-only
repo: <owner/name>
issue: 0        # number after publishing; 0 = not published
spec_in: body   # or comment, when the issue already existed
intent: <slug>@3   # omit when the work has no intent file
---
```

The script prints the issue URL. Write the number into `issue:` and the shape into `spec_in:`.

## Failure cases

- **Over 65536 bytes.** GitHub rejects the body or comment. The script stops with an error. Do not truncate: keep the file, open the issue with a link to it, and say the body did not fit.
- **No `gh`, not authenticated, not a GitHub repo, no write access.** The script exits 2. Write the file, set `status: local-only`, skip the issue, say so in one line, and continue to the handoff.
- **Repo not found.** `gh` reports it. Check the remote, then retry. Do not fall back to creating a different repo.

## Pickup loop

An agent with no context finds work by label, then recovers the spec:

```bash
gh issue list --label ready-for-agent --state open --json number,title,url

scripts/publish_spec.sh recover --issue 12 > .ai/specs/2026-01-01-x-design.md
```

`recover` prints the newest marked spec comment, or the issue body when no marked comment exists.

After planning, close the loop:

```bash
scripts/publish_spec.sh close-loop --issue 12 --plan .ai/plans/2026-01-01-x/00-index.md
```

That comments the plan path and swaps `ready-for-agent` → `planned`. The issue stays open: it is the record of what was specced and where the plan landed.

An issue that stays `ready-for-agent` after it was planned gets planned twice. Nothing forces a later agent to remember, so the state is checkable:

```bash
scripts/publish_spec.sh scan          # issues still ready-for-agent that carry a Plan: comment
scripts/publish_spec.sh scan --fix    # move them to planned
```

`scan` detects drift by the `Plan:` comment only. A plan written but never recorded is invisible to it, which is why the spec's Further Notes must carry the number and the command: the instruction then travels with the artifact the planner reads.
