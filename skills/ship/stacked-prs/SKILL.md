---
name: stacked-prs
description: Use this skill when a finished branch will open one large PR that is too big to review. Triggers include "split this PR", "stacked PRs", "one PR per logical change", and "too big to review". Not for opening a single PR. The ship skill owns that. Not for deciding merge against PR. The finish-branch skill owns that.
compatibility: Git runs the count and the split. You install the ship skill for PR bodies.
---

# Stacked PRs

## Defaults

Every question names one default on one option, marked `[default]`.
Silence takes it, and so does a run with no human present.
Say which default you took, and why, in one line.
A gate that decides whether work proceeds defaults to no.
A default never publishes, deletes, tags, merges, or rewrites shared history.
Say: "I'm using the stacked-prs skill to check this branch size."

## Step 1: Resolve the base branch

Take the base branch from the caller.
With no caller base, take it from the plan, then the chat, then the branch upstream.
Read upstream with `git rev-parse --abbrev-ref --symbolic-full-name @{upstream}` when present.
Run a fork-point test on every candidate with `git merge-base --is-ancestor <candidate> <branch>`.
Passing candidates survive, and zero or several surviving candidates stop the run with a report.
Name every candidate considered and the survivors in that report.
Take one surviving candidate.

## Step 2: Count the branch

Run:

```bash
git diff --shortstat <base>..<branch>
```

Read the file count and the insertion and deletion counts from that line, and add insertions and deletions for the changed line count.

## Step 3: Apply the threshold

The threshold is more than 10 changed files, or more than 400 changed lines.
Either count trips the threshold.

Below the threshold, report nothing and return control, with no counts, no recommendation, and no question.

Above the threshold, report the counts, each on its own line.
Then recommend stacked PRs in one line.
Ask yes or no with default no, then wait.
Silence takes no.

Silence takes no split.
The split proposal states default no before the question.

On no, change nothing.
Create no branch, push nothing, and return control.

## Step 4: Split the branch on yes

Read the shape of the work first.

```bash
git log --oneline <base>..<branch>
git diff --stat <base>..<branch>
```

Group the changes into layers, one logical change per layer.
Order layers by dependency, not by ease.
A refactor or config change goes before the feature that uses it.
Docs for a layer go with that layer when the layer needs them.

Create one branch per layer, with names derived from the source branch name.
Add a layer suffix that names the change.
The first layer branches from the base branch.
Each later layer branches from the layer before it.
Move only that layer changes onto its branch.
Leave the source branch unchanged.

Run the test command on each layer branch, taken from the plan or the chat.
With no command, use the project default, such as `npm test`, `cargo test`, `pytest`, or `go test ./...`.
A red layer stops the split.
Report the failing layer and its output.
Leave the branches in place for inspection.

Compare the top layer tree with the source branch.

```bash
git diff --stat <top-branch> <source-branch>
```

An empty diff proves the stack holds the full change.
A non-empty diff stops the split before any push.
Report the diff stat lines.

## Step 5: Push and hand off PR text

Push each layer branch to origin.

```bash
git push -u origin <layer-branch>
```

Hand PR creation for each branch to the `ship` skill.
The first branch targets the base branch.
Each later branch targets the branch before it.
Pass the branch name and its target branch to `ship`.
If `ship` is not installed, build each PR body by hand from repo evidence.
Use the same body shape `ship` section 1 defines.

Report each branch in stack order, one line per branch.

## Stop rules

- Never split, push, or open a PR without an explicit yes.
- Never change, delete, or force-push the source branch.
- Never push a stack whose top tree differs from the source branch.

## Common Rationalizations

| Excuse | Reality |
|--------|---------|
| "Silence means yes to the split" | Silence takes no. The split needs an explicit yes. |
| "Push first, check the tree later" | A tree mismatch after push leaves wrong branches on origin. Check before push. |

## Next skill

- `ship` - pass one layer branch at a time with its target branch. It owns the PR body.
  With no `ship` skill, build the body by hand per Step 5.
