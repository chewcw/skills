---
name: ship
description: Produce the shipping artifacts for finished work. These are the PR description from the commit range, the changelog entry, and the release notes. Verify the merge landed green. Clean up the branch and worktree after it merges. Use it when a PR is about to be created (finish-branch option 2). Use it when the user says "open the PR", "write the release notes", or "ship it". Use it when someone asks for a changelog entry or the changelog for a feature, or after a merge to verify. It owns the changelog, the PR description, and the release notes. The tag, publish, and deploy belong to release.
compatibility: Requires work-queue and ai-path and artefact and skill-msg via uvx. Run with uvx --from chewcw-work-queue@latest work-queue && uvx --from chewcw-ai-path@latest ai-path && uvx --from chewcw-artefact@latest artefact && uvx --from chewcw-skill-msg@latest skill-msg
---

# Ship

Message blocks use `skill-msg render <type>` (`render <type> --help` gives values). Run it with `uvx --from chewcw-skill-msg@latest skill-msg render <type>`. If that run fails, stop and report. A human-facing rendered block is chat text to print in the reply.

## Defaults

Every question names one default, marked `[default]`.
Silence takes it, and so does a run with no human present.
Say which default you took, and why, in one line.
A gate that decides whether work proceeds defaults to no.
A default never publishes, deletes, tags, merges, or rewrites shared history.

The work is verified and reviewed. This skill makes it legible outside session. Tagging, publishing, and deploying wait for explicit human request this session.

## Preconditions

- Search session and repo for work to ship. Sources: a named branch or PR, or current branch when its work is finished or shippable. An open PR proves it. Otherwise no candidate.
- With a named branch or PR, or one candidate, use it with no ask. State inferred input in one line: `Took <input> because <evidence>. Reply <other input> to change it.` With no human, line goes in the report.
- With zero or several candidates, stop and ask: "What should I ship? Name the branch or PR." Never guess from `git log`.
- Run `uvx --from chewcw-artefact@latest artefact proof require` before merge, PR, or done report. On failure, run printed rerun command.
- Run `verify-completion` when it has not run on this tree. Red suite stops everything.

Stop rule: this skill writes text. Never run `git tag`, `npm publish`, or deploy. Say draft is ready.

**If human asks for release, that is `release` skill. Say which release skill you are switching to. Do steps by hand from this file's stop rule.

**Running the tools.** Every command runs in uvx form. `uvx --from chewcw-artefact@latest artefact …`.

## 1. PR Description

Write from repo evidence:

- `git log --oneline <base>..HEAD` — commit list.
- `git diff --stat <base>..HEAD` — scope.
- The plan's `00-index.md` goal line, or spec's `## Problem Statement`,
  or issue body — "why".

Structure:

Render PR body with `uvx --from chewcw-skill-msg@latest skill-msg render pr-body`, passing `what`, `why`, `closes` once per issue, `how`, `tests`, `review`, and `evidence` for matching bundle.

Fill fields from repo evidence. Keep creation command unchanged.

Under What, one paragraph in behavior terms.
Under Why, one or two sentences with issue link.
Under How, three to five load-bearing bullets, not file list.
Under Tests, exact command and counts from last green run.
Under Review, loop and open findings, or `clean`.
Evidence only for matching bundle. See 1b.

When `finish-branch` passes `merge_strategy`, insert after `## How` and before `## Tests`:

```
## Merge
Preferred merge strategy: <value>.
```

Fallback headings with no tool: What, Why, How, Tests, Review. Add Merge and Evidence when this step calls for them. With no handed-off strategy, insert nothing.

Run the drift gate before PR creation.

1. Resolve the spec file from the plan index `spec:` field. Call that index file `<plan-index-file>`. With no plan, resolve the spec file that names this issue in the specs directory.
2. Refresh the target. Run `git fetch origin <base-branch>` when `origin` exists. The target ref is `origin/<base-branch>` after that run. Without that run, the target ref is `<base-branch>`. The `<base-branch>` here is the `--base` value in the create command below.
3. Run `uvx --from chewcw-artefact@latest artefact spec drift <spec-file> --target <target-ref>`. When a plan index resolved the spec, add `--plan-index <plan-index-file>`. With no plan, omit `--plan-index`.
4. On exit 1, stop. Do not create the PR. Leave the branch in place.
5. On exit 0, continue. A `CLASS: unverified` result proceeds. Name the class in the PR report.

With no passed `branch_size`, count the branch before creation. Run `git diff --shortstat <base-branch>..HEAD`.
Say: "Branch size: <files> files, <lines> changed lines."
With a passed `branch_size`, say that counts line and ask nothing more.
Above 10 files or 400 lines, run `stacked-prs` with `<base-branch>` first.
On yes, stop here. `stacked-prs` owns the split and each handoff.
On no, create below. With no `stacked-prs` skill, say the recommendation, name the skill, and create below.

Create it with:

```bash
gh pr create --base <base-branch> --title "<what>" --body "$(cat PR_BODY.md)"
```

Command sets no merge method.

No `gh` CLI? Use creation URL from push output.

Trace every claim to artifacts.

## 1b. Demo Evidence (only when a bundle matches)

When a bundle matches **this branch and this head commit**, PR carries what was and was not verified, plus media. When nothing matches, pass no `evidence` value. Template renders `(empty)`.

Find it:

```bash
head_sha=$(git rev-parse HEAD)
for m in "$(uvx --from chewcw-ai-path@latest ai-path evidence)"/*/manifest.json; do
  [ -f "$m" ] || continue
  dir=$(dirname "$m")
  [ "$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1])).get("branch",""))' "$m")" = "$(git rev-parse --abbrev-ref HEAD)" ] || continue
  [ "$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1])).get("head",""))' "$m")" = "$head_sha" ] && echo "$dir"
done
```

Bundle for another commit is not evidence. Use newest match.

`finish-branch` Step 4a owns capture offer. If asked why PR has no evidence, answer in one line. No bundle matched this branch and head. Capture needs `gh pr edit`. Attach media with `--attach` and paste text files into body. Only when asked.

Append to PR body, before `## Review` block:

```markdown
## Evidence

**Checked:** <from summary.md>
**Not checked:** <from summary.md>
**Reproduce:** `bash <bundle-relative path>/replay.sh`
```

Text files go in body, not in `--attach`. `gh` uploads only images and video and rejects `.txt` files.

For each manifest text file, paste its contents under `## Evidence`:

````markdown
### capture.txt

```text
<file contents>
```
````

Clean contents before you paste them:

- Strip ANSI escape codes and carriage returns.
- Drop first `Script started on ...` line `script` writes.
- Cap pasted text at 12,000 characters per file.
- If you cut text, say how much.
- If text contains triple backtick, use four-backtick fence.
- Never pass `.txt` file to `--attach`.

Then attach images and video with `--attach`, at creation:

```bash
gh pr create --base <base-branch> --title "<what>" --body-file PR_BODY.md \
  --attach "<bundle>/shot-display.png" \
  --attach "<bundle>/clip.mp4"
```

Body reference naming attached file, such as `![before](shot-display.png)`, becomes uploaded address. Write file name as bundle holds it. Alt text follows `#` (`--attach "<bundle>/shot.png#The blocked count"`). Video renders as player with no alt text. Up to 50 files per command.

Four rules:

- **Still image before clip.**
- **Report size** over megabyte. Fall back to link over budget.
- **Never commit bundle.** It stays in ignored tree. Nothing in section writes git.
- **Evidence gates nothing.** A pull request without a bundle is complete and ships the same way.

A fix after the PR opened adds a run. Attach images and video on the edit. Paste text files into the edited body:

```bash
gh pr edit <n> --body-file PR_BODY.md --attach "<bundle>/shot-display.png"
```

Say which bundle was used, or that none matched.

## 2. Changelog

Only if the repo keeps one (`CHANGELOG.md` or `changelog/`):

- Add one entry per user-visible change under the unreleased heading.
- Behavior language, not commit language: "Search now matches partial
  words", not "fix search regex bug".
- Internal changes get no entry. An unclear format follows recent entries.

## 3. Release Notes (only on explicit human request)

On a release request, draft notes from the changelog range and merged PRs since the last tag. Show the draft. The human cuts the tag and publishes. This skill never runs `git tag`, `npm publish`, or a deploy command.

## Secrets pass

Run before push or PR create. Scan the diff for keys, tokens, and passwords:

```bash
git diff --stat <base>..HEAD
git diff <base>..HEAD | grep -iE "api[_-]?key|secret|token|password" || true
```

A hit stops the push. Delete the secret, clean history for that file, and scan.

## 4. Post-Merge: hand it to finish-branch

Merge ends branch, not only the review. `finish-branch` step 6 owns verification and cleanup. Do not run its cleanup script from here.

**Read spec against main first.** Read each user story against the merged tree. A failed step means the landing is not done.

    Revert. Then triage cause. Do not clean up the branch.

Say that line and stop. A revert with no follow-up leaves the issue closed at `done`. Run `retrospective`, because the cause names the missed gate. The reopen route under `## A revert` is printed by `uvx --from chewcw-work-queue@latest work-queue docs`.

Say one line: "Merge reported. Run `finish-branch` step 6 for the post-merge
verification and cleanup." Then stop.

**If `finish-branch` is not installed**, do it by hand:

```bash
uvx --from chewcw-work-queue@latest work-queue wait --pr <n> --timeout 600 --interval 60
```

Green exits 0. Red names failing test. Investigate. Timeout names the recheck. Report and stop. Do not loop. Anything but a merged PR stops before the wait. Set the tool timeout above the wait timeout plus margin. Treat a killed tool call as a timeout.

Run cleanup with `--delete-branch`. Copy its `copied`, `identical`, `conflict`, and `blocked` lines into reply. The script accepts three proofs that the work is on base. Ancestry covers a merge commit, a rebase, or a fast-forward. An identical patch covers a squash merge. The same tree as base covers a rebase that rewrites every commit. A branch with a commit after the squash prints `kept (content not on <base>)` and stays. It holds work base does not. When the local base only lags `origin/<base>`, the line says so and names the pull. A forge merge reaches the remote first.

Do not claim agent state lives in main checkout unless those lines show it copied or identical.

## Common Rationalizations

| Excuse | Reality |
|--------|---------|
| "I remember what this feature is for" | You have session context. The PR reader does not. Write from the plan, spec, or issue. Same rule as `no-comments`. |
| "I'll add the changelog entry later" | Later never carries the behavior language this merge just taught you. Write it or not at all. |
| "It merged, we're done" | A red merge commit poisons every branch that forks from it. Verify. |
| "No bundle was found, so I'll offer to record one now" | This section attaches what exists and stops. The offer is `finish-branch` Step 4a, made while the branch still holds the commit. |
| "Merged means released" | Merging changes a branch. Releasing changes an environment. The `release` skill owns the second. |
| "The branch is merged, so deleting it is safe" | Only when the merge is proved. Use the script's `--delete-branch`, not `git branch -D`. |

## Next skill

- If the human asks for release itself: `release` - say you switch to that skill. It owns version, tag, publish, and deploy.
- After a merge is reported: `finish-branch` step 6 - pass merge result. It owns post-merge verification and cleanup.
