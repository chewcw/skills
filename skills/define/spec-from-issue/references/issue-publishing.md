<!-- Vendored copy of a shared contract. The contract originally lived in `grill-to-spec`. Keep this copy in sync with the other two copies. The three copies live in `spec-to-issue`, `spec-from-issue`, and `triage`. This copy keeps its own skill installable on its own. -->

# Publishing the spec to a GitHub issue

Mechanics for publishing a spec that already exists. The rules live in `SKILL.md`. This file holds the contract and the commands. Publishing and the rung both go through `work-queue`: one owner for the issue, one owner for the label.

Run everything from the target repo. `GH_REPO=owner/name` overrides the repo.

## Resolve the target first

1. **An issue the user named wins.** A URL, `#12`, an `agent:spec` ticket. No search, no new issue.
2. **Search open issues.** Topic keywords, not the exact title. Show what came back and ask which one, if any.
3. **Create only when nothing matches.**

```bash
uvx --from chewcw-work-queue@latest work-queue search --query "group enable logging"
```

## Two shapes, pick one, never both

| Target | Where the spec goes |
|---|---|
| No issue exists | New issue. Body = spec, frontmatter stripped. |
| Issue exists (bug report, feature request, `agent:spec` ticket, user-named) | New comment on that issue. Body stays untouched. |

Never overwrite an existing issue body. It holds the reporter's words, or the ticket's Outcome and Boundary. The spec is an addition, so it is a comment.

Run `uvx --from chewcw-work-queue@latest work-queue init` once first, so the queue labels exist for the route.

```bash
# existing issue: comment, body untouched
uvx --from chewcw-work-queue@latest work-queue publish-spec --spec "$(uvx --from chewcw-ai-path@latest ai-path specs)/2026-01-01-120000-x-design.md" \
  --topic x --issue 12

# new issue: the labels are attached at creation. --kind and --priority are required.
uvx --from chewcw-work-queue@latest work-queue publish-spec --spec "$(uvx --from chewcw-ai-path@latest ai-path specs)/2026-01-01-120000-x-design.md" \
  --topic x --new --kind kind:feature --priority priority:high

# generic shape
uvx --from chewcw-work-queue@latest work-queue publish-spec --spec <file> --new --kind <kind> --priority priority:<value>
```

`--dry-run` goes anywhere in the command line, prints what it would do and touches nothing. Use it when the user is watching and you want to show the plan first.

`publish-spec` completes the route: it appends the close-out line, checks it, and prints the report. No separate `uvx --from chewcw-work-queue@latest work-queue move` is needed.

`--label` takes extra labels only from the effective repo list. An unlisted label stops the publish before any write.

`sync-spec` is the later sync for a spec already published.
For a body-published spec it rewrites that issue body from the amended spec file.
For a comment-published spec it posts one new marked comment when the newest marked comment differs.
Run `uvx --from chewcw-work-queue@latest work-queue sync-spec --spec <spec> [--outside-reason TEXT]` for that sync.
It changes no label or rung.
An identical sync posts nothing.

Exit 3 names the missing step and the retry command. Run the retry command without posting duplicate comments or close-out lines.

## The marker

A spec comment starts with a marker on its own first line. The marker is the only addition. The rest is byte-identical to the spec file minus frontmatter.

```
<!-- spec: <topic> -->

## Problem Statement
…
```

Recovery keys on the marker, never on "last comment", so later chatter cannot corrupt it. Re-running compares against the newest marked comment and posts nothing when identical. `uvx --from chewcw-work-queue@latest work-queue move` also requires the marker before it will move the issue: a spec that was never published is not a published spec.

Only a spec with `gate: passed` in its frontmatter gets a marker. `publish-spec` refuses a file that records `gate: failed`. It also refuses a file with no `gate:` line at all, because a missing verdict is not a pass. Run the readiness gate and write `gate: passed`, or keep `status: needs-triage`.

## Issue fields

| Field | Value |
|---|---|
| Title | Humanized `<topic>` when created. Hyphens and underscores become spaces. Only the first letter is capitalized. Leave an existing title alone |
| Labels | publish-spec applies the queue label and fills a missing kind or priority label. Existing labels win. |
| Body | spec markdown, nothing else (new issue only) |
| Comment | `<!-- spec: <topic> -->`, blank line, spec markdown (existing issue only) |
| Kind | `--new` requires `--kind kind:*`. An existing issue already has one from `uvx --from chewcw-work-queue@latest work-queue kind` |

## Write it back into the file

The command's last line names the number and the shape it used:

```
issue: <url>
spec: <resolved specs dir>/2026-01-01-120000-x-design.md
route: human:approve
triage: posted
close-out: Issue #12: once the plan is sealed, ...
next: work-queue approve-spec --issue <n> --spec <file>
work-queue: <version>
```

`publish-spec` writes `issue:` and `spec_in:` into the file itself, replacing those lines when they exist and adding them to the frontmatter block when they do not. Every other byte of the file stays as it was, and a `--dry-run` writes nothing. Do not hand-edit the two fields after a publish. `uvx --from chewcw-work-queue@latest work-queue verify` reads `issue:` to prove the label matches an artefact. A hand-typed wrong number makes the issue look unspecced. A spec that names a different, non-zero issue than `--issue` was refused before anything was posted.

## Failure cases

- **A failure after the issue exists.** `publish-spec --new` records `issue:` and `spec_in:` in the spec file before labels attach. A label failure exits 3 and the error names the retry command with `--kind` and `--priority`. A rerun of `--new` adopts the open issue whose body is the same marked spec body. Two or more matching open issues exit 1. Do not create or delete an issue by hand.

- **A failed gate.** Exit 1 when the frontmatter records `gate: failed — …`. That is not a bug to work around: the marker is what makes an issue look specced, so a refused draft does not get one. Answer the recorded line, re-run the gate, then publish.

- **Over 65536 bytes.** GitHub rejects the body or comment. The command stops with an error. Do not truncate: keep the file, open the issue with a link to it, and say the body did not fit.
- **No `gh`, not authenticated, not a GitHub repo, no write access.** Exit 2. Write the file, set `status: local-only`, skip the issue, and continue. No tracker write happened. Keep the file with `status: local-only` and stop. The full contract is `uvx --from chewcw-work-queue@latest work-queue docs` → No tracker.
- **Repo not found.** Exit 2, same as above. Check the remote, then retry. Do not fall back to creating a different repo.

## Where the file lives

`publish-spec` and `move --spec` accept a spec file in the directory `uvx --from chewcw-ai-path@latest ai-path specs` prints.
The command refuses a file outside that directory, and the message names both paths. A
linked worktree also accepts the main checkout's copy of the same directory.

`--outside-reason TEXT` accepts a spec from anywhere else and prints the reason. Use it for
a vendored spec or a document from another repo. Never use it to avoid moving a file.

## Reading it back

```bash
uvx --from chewcw-work-queue@latest work-queue list --stage human:approve
uvx --from chewcw-work-queue@latest work-queue approve-spec --issue 12 --spec "$(uvx --from chewcw-ai-path@latest ai-path specs)/2026-01-01-120000-x-design.md"
uvx --from chewcw-work-queue@latest work-queue claim --stage agent:plan     # prints the spec path after approval
uvx --from chewcw-work-queue@latest work-queue recover-spec --issue 12 --write
```

`recover-spec` reads the newest marked spec comment, or the issue body when no marked comment
exists. `--write` puts it back in the specs directory and refuses an issue that already has a
file. Use it when the file is gone and the issue is all that is left. Without `--write` the
command prints the text and writes nothing.

The recovered file carries evidence, not a guess. An issue at `human:approve`, `agent:plan` or `agent:build`
already passed the gate, so the file says `status: ready` and `gate: passed — recovered <date>
from tracker`. Any other rung gets `status: draft` and `gate: needs-recovery`. The `revision`
comes from a plan index that recorded it, and `base` is the recovery commit. That base is not
the commit the gate passed at, so check the spec again before you plan.
