---
name: ship
description: Produce the shipping artifacts for finished work. These are the PR description from the commit range, the changelog entry, and the release notes. Verify the merge landed green. Clean up the branch and worktree after it merges. Use it when a PR is about to be created (finish-branch option 2). Use it when the user says "open the PR", "write the release notes", or "ship it". Use it when someone asks for a changelog entry or the changelog for a feature, or after a merge to verify. It owns the changelog, the PR description, and the release notes. The tag, publish, and deploy belong to release.
compatibility: Requires work-queue and ai-path and artefact and skill-msg on PATH or via uvx. Run with uvx --from chewcw-work-queue@latest work-queue && uvx --from chewcw-ai-path@latest ai-path && uvx --from chewcw-artefact@latest artefact && uvx --from chewcw-skill-msg@latest skill-msg
---

# Ship

Message blocks use `skill-msg render <type>` (`render <type> --help` gives values). Use `uvx --from chewcw-skill-msg@latest skill-msg` if missing. If neither `skill-msg` nor `uvx` is available, say once that you fell back and print the same block by hand.

## Defaults

Every question names one default, marked `[default]`.
Silence takes it, and so does a run with no human present.
Say which default you took, and why, in one line.
A gate that decides whether work proceeds defaults to no.
A default never publishes, deletes, tags, merges, or rewrites shared history.

The work is verified and reviewed. This skill makes it legible outside the session. It is mechanics only. Tagging, publishing, and deploying wait for an explicit human request this session.

## Preconditions

- If the chat names no work to ship, stop and ask: "What should I ship? Give me the branch or PR." Never guess from `git log`.
- Run `artefact proof require` before a merge, PR, or done report. On failure, run the printed rerun command.
- Run `verify-completion` if it has not run on this tree. A red suite stops everything here.

Stop rule: this skill writes text. Never run `git tag`, `npm publish`, or any deploy. Say the draft is ready.

**If the human asks for release, that is the `release` skill. Say which release skill you are switching to. Do the steps by hand from this file's stop rule.

**Running the tools.** This skill shows bare names. Run each with its uvx prefix from the frontmatter (`uvx --from chewcw-artefact@latest artefact …`), unless on PATH.

## 1. PR Description

Write it from repo evidence:

- `git log --oneline <base>..HEAD` — the commit list.
- `git diff --stat <base>..HEAD` — the scope.
- The plan's `00-index.md` goal line, or the spec's `## Problem Statement`,
  or the issue body — the "why".

Structure:

Render the PR body with `skill-msg render pr-body`, passing `what`, `why`, `closes` once per issue, `how`, `tests`, `review`, and `evidence` for a matching bundle.

If `skill-msg` is not available, render the PR body skeleton with `artefact format --kind pr-body --target issue`. Fill it from repo evidence. Merge and Evidence stay optional. Keep the creation command below unchanged.

Under What, one outcome paragraph in behavior terms.
Under Why, one or two sentences with the issue link.
Under How, three to five load-bearing bullets, not a file list.
Under Tests, exact command and counts from the last green run.
Under Review, the loop and any open findings, or `clean`.
Evidence only for a matching bundle. See section 1b.

When `finish-branch` passes `merge_strategy`, insert after `## How` and before `## Tests`:

```
## Merge
Preferred merge strategy: <value> (<selected by human|recommended>).
```

Fallback headings, for a run with no tool: What, Why, How, Tests, Review. Merge and Evidence only when this step already calls for them.

With no handed-off strategy, insert nothing.

Run the drift gate before PR creation.

1. Resolve the spec file from the plan index `spec:` field. Call that index file `<plan-index-file>`. With no plan, resolve the spec file that names this issue in the specs directory.
2. Refresh the target. Run `git fetch origin <base-branch>` when `origin` exists. The target ref is `origin/<base-branch>` after that run. Without that run, the target ref is `<base-branch>`. The `<base-branch>` here is the `--base` value in the create command below.
3. Run `artefact spec drift <spec-file> --target <target-ref>`. When a plan index resolved the spec, add `--plan-index <plan-index-file>`. With no plan, omit `--plan-index`.
4. On exit 1, stop. Do not create the PR. Leave the branch in place.
5. On exit 0, continue. A `CLASS: unverified` result proceeds. Name the class in the PR report.

Create it with:

```bash
gh pr create --base <base-branch> --title "<what>" --body "$(cat PR_BODY.md)"
```

The command sets no merge method.

When no `gh` CLI exists, use creation URL from push output.

Trace every claim to an artifact.

## 1b. Demo Evidence (only when a bundle matches)

When a bundle matches **this branch and this head commit**, the PR carries what was and was not verified, plus media. When nothing matches, pass no `evidence` value. The template renders `(empty)`.

Find it:

```bash
head_sha=$(git rev-parse HEAD)
for m in "$(ai-path evidence)"/*/manifest.json; do
  [ -f "$m" ] || continue
  dir=$(dirname "$m")
  [ "$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1])).get("branch",""))' "$m")" = "$(git rev-parse --abbrev-ref HEAD)" ] || continue
  [ "$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1])).get("head",""))' "$m")" = "$head_sha" ] && echo "$dir"
done
```

A bundle for another commit is not evidence. Ignore it. Say nothing in the PR. Use the newest match.

With neither `ai-path` nor `uvx`, look under `.ai/evidence/`. Say once that you fell back. If `demo-evidence` never ran, nothing attaches. This section ends here.

Do not ask about a capture. `finish-branch` Step 4a owns the offer. If asked why the PR has no evidence, answer in one line. No bundle matched this branch and head. A later capture needs `gh pr edit`. Attach media with `--attach` and paste text files into the body. Do this only when asked.

Append to the PR body, before the `## Review` block:

```markdown
## Evidence

**Checked:** <from summary.md>
**Not checked:** <from summary.md>
**Reproduce:** `bash <bundle-relative path>/replay.sh`
```

Text files go in the body, not in `--attach`. `gh` uploads only images and video. It rejects `.txt` files and renamed text files. The server rejects text content types too.

For each text file the manifest lists, such as `capture.txt`, paste its contents under `## Evidence`:

````markdown
### capture.txt

```text
<file contents>
```
````

Clean the contents before you paste them:

- Strip ANSI escape codes and carriage returns.
- Drop the first `Script started on ...` line `script` writes.
- Cap the pasted text at 12,000 characters per file.
- If you cut text, say how much.
- If the text contains a triple backtick, use a four-backtick fence.
- Never pass a `.txt` file to `--attach`.

Then attach images and video with `--attach`, at creation:

```bash
gh pr create --base <base-branch> --title "<what>" --body-file PR_BODY.md \
  --attach "<bundle>/shot-display.png" \
  --attach "<bundle>/clip.mp4"
```

A body reference naming an attached file, such as `![before](shot-display.png)`, becomes the uploaded address. Write the file name as the bundle holds it. Let the flag resolve it. Alt text follows `#` (`--attach "<bundle>/shot.png#The blocked count"`). Video renders as a player with no alt text. Up to 50 files per command.

Four rules:

- **A still image before a clip.** A phone reviewer wants the point, not a download.
- **Report the size** over a megabyte. Fall back to a link past budget.
- **Never commit the bundle.** It stays in the ignored tree. Nothing in this section writes git.
- **Evidence gates nothing.** A pull request without a bundle is complete and ships the same way.

If a fix after the pull request opened adds a new run, attach images and video on the edit. Apply the text rule. Paste new text files into the edited body:

```bash
gh pr edit <n> --body-file PR_BODY.md --attach "<bundle>/shot-display.png"
```

Say in one line which bundle was used, or that none matched.

## 2. Changelog

Only if the repo keeps one (`CHANGELOG.md` or `changelog/`):

- Add one entry per user-visible change, under the unreleased/tip heading.
- Behavior language, not commit language ("Search now matches partial
  words", not "fix search regex bug").
- Internal changes get no entry. If format is unclear, follow recent entries.

## 3. Release Notes (only on explicit human request)

On a release request, draft notes from the changelog range and merged PRs since the last tag (`git tag` + `git log <last-tag>..HEAD --oneline`). Show the draft. The human cuts the tag and publishes. This skill never runs `git tag`, `npm publish`, or a deploy command.

## Secrets pass

Run before push or PR create. Scan the diff for keys, tokens, and passwords:

```bash
git diff --stat <base>..HEAD
git diff <base>..HEAD | grep -iE "api[_-]?key|secret|token|password" || true
```

A hit stops the push. Delete the secret, clean history for that file, and scan again.

## 4. Post-Merge: hand it to finish-branch

A merge ends the branch, not only the review. `finish-branch` step 6 owns verification and cleanup. Do not run its cleanup script from here.

**Read the spec against main before anything else.** Open the spec. Read each user story against the merged tree. A failed step means the landing is not done.

    Revert. Then triage the cause. Do not clean up the branch.

Say that line and stop. A revert with no follow-up leaves the issue closed at `done`. Run `retrospective`, because the cause names the missed gate. `work-queue docs` prints the reopen route under `## A revert`.

Say one line: "Merge reported. Run `finish-branch` step 6 for the post-merge
verification and the worktree cleanup." Then stop.

**If `finish-branch` is not installed**, do it by hand:

```bash
work-queue wait --pr <n> --timeout 600 --interval 60
```

Green exits 0. Red names the failing test. Investigate. Timeout names the recheck. Report and stop. Do not loop. Anything but a merged PR stops before the wait. Set the tool timeout above the wait timeout plus margin. Treat a killed tool call as a timeout.

Run cleanup with `--delete-branch`. Copy its `copied`, `identical`, `conflict`, and `blocked` lines into the reply. The script accepts three proofs that the work is on base. Ancestry covers a merge commit, a rebase, or a fast-forward. An identical patch covers a squash merge. The same tree as base covers a rebase that rewrites every commit. A branch with a commit after the squash prints `kept (content not on <base>)` and stays. It holds work base does not. When the local base only lags `origin/<base>`, the line says so and names the pull. A forge merge reaches the remote first.

Do not claim all agent state lives in the main checkout unless those lines show it copied or identical.

## Common Rationalizations

| Excuse | Reality |
|--------|---------|
| "I remember what this feature is for" | You have session context. The PR reader does not. Write from the plan, spec, or issue. Same rule as `no-comments`. |
| "I'll add the changelog entry later" | Later never carries the behavior language this merge just taught you. Write it now or not at all. |
| "It merged, we're done" | A red merge commit poisons every branch that forks from it. Verify once. |
| "No bundle was found, so I'll offer to record one now" | This section attaches what exists and stops. The offer is `finish-branch` Step 4a, made while the branch still holds the commit. |
| "Merged means released" | Merging changes a branch. Releasing changes an environment. The `release` skill owns the second. |
| "The branch is merged, so deleting it is safe" | Only when the merge is proved. Use the script's `--delete-branch`, not `git branch -D`. |

## Next skill

- If the human asks for the release itself: `release` - say you switch to that skill. It owns version, tag, publish, and deploy.
- After a merge is reported: `finish-branch` step 6 - pass the merge result. It owns post-merge verification and cleanup.
