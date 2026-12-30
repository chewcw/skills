---
name: git-worktrees
description: Use this skill to isolate feature work from the current workspace. Use it before you execute an implementation plan. It ensures an isolated workspace through native tools, or through a git worktree as the fallback.
compatibility: Requires ai-path and skill-msg via uvx. Run with uvx --from chewcw-ai-path@latest ai-path && uvx --from chewcw-skill-msg@latest skill-msg
---

# Git worktrees

Message blocks use `uvx --from chewcw-skill-msg@latest skill-msg render <type>` (`render <type> --help` gives values). Run it with `uvx --from chewcw-skill-msg@latest skill-msg render <type>`. If that run fails, stop and report. A human-facing rendered block is chat text to print in reply.

## Defaults

Every question names one default.
Silence takes it. So does a run with no human present.
Say which default you took, and why.
A gate that decides whether work proceeds defaults to no.
Silence in a live session never gives consent.
A no-human run takes the worktree.
A saved isolation choice counts as consent.
A declared preference counts as consent.
A declared workspace preference takes no ask.
An available native worktree tool proceeds with a took line.
A failed baseline stops with the failure reported.

## Overview

Ensure work happens in isolated workspace. Prefer your platform's native worktree tools. Fall back to manual git worktrees only when no native tool is available.

**Core principle:** Detect isolation first. Then use native tools. Then fall back to git. Never fight harness.

**Announce at start:** "I'm using git-worktrees skill to set up an isolated workspace."

## Step 0: Detect Existing Isolation

**Before creating anything, check if you are in isolated workspace.**

```bash
GIT_DIR=$(cd "$(git rev-parse --git-dir)" 2>/dev/null && pwd -P)
GIT_COMMON=$(cd "$(git rev-parse --git-common-dir)" 2>/dev/null && pwd -P)
BRANCH=$(git branch --show-current)
```

**Submodule guard:** `GIT_DIR != GIT_COMMON` is true inside git submodules. Before concluding "already in a worktree," check that you are not in submodule:

```bash
# If this returns a path, you're in a submodule, not a worktree — treat as normal repo
git rev-parse --show-superproject-working-tree 2>/dev/null
```

**If `GIT_DIR != GIT_COMMON` (and not a submodule):** You are in linked worktree. Skip to Step 2 (Project Setup). Do NOT create another worktree.

Report in reply with `uvx --from chewcw-skill-msg@latest skill-msg render git-worktrees-workspace-on-branch`, passing `path` and `name`, or `uvx --from chewcw-skill-msg@latest skill-msg render git-worktrees-workspace-detached`, passing `path`.

**If `GIT_DIR == GIT_COMMON` (or in submodule):** You are in repo checkout.

Before any consent ask, check the caller's saved `Isolation:` phrase.
A saved worktree phrase proceeds at that path.
A saved in-place phrase honors that mode.
Neither form asks again.
With no human present, take the worktree.
Native tools come first.
The git fallback comes second.

Has user indicated their worktree preference in your instructions? If not, ask for consent before creating worktree:

> "Would you like me to set up isolated worktree? It protects your current branch from changes."

Keep that live ask for a present human with no saved choice.
Keep it also with no declared preference.
Honor any declared preference without asking. Say so in one line: `Took declared workspace preference because instructions declare it and it wins over filesystem state. Reply <other workspace> to change it.` It wins over filesystem state. If user declines consent, work in place skip to Step 2.

## Step 1: Create Isolated Workspace

**You have two mechanisms. Try them in this order.**

### 1a. Native Worktree Tools (preferred)

Step 0 consent covers a saved isolation choice.
It also covers a declared preference or the no-human default.
User has asked for isolated workspace (Step 0 consent). Do you have way to create worktree? It might be a tool with a name like `EnterWorktree`, `WorktreeCreate`, a `/worktree` command, or a `--worktree` flag. If you do, use it and skip to Step 2. State: `Took native worktree because <evidence>. Reply git fallback to change it.`

Native tools handle directory placement, branch creation, cleanup. Using `git worktree add` when you have native tool creates phantom state your harness can't see or manage.

Native tools do not create ai dirs in new worktree. That is expected. Nothing is linked. Write at absolute path `ai-path` prints. Step 1b below holds rules.

Only proceed Step 1b if you have no native worktree tool.

### 1b. Git Worktree Fallback

**Only use this if Step 1a does not apply** — you have no native worktree tool. Create worktree using git.

#### Branch Name

`BRANCH_NAME` comes from caller. `executing-plans`
Step 1.2.1 settles it before it asks isolation question.

Called standalone with no name handed to you? Apply that same rule:
`<type>/<feature-name>`, lowercase kebab-case, `feat` unless work is a fix
or a docs/tooling change.

Check before creating anything:

```bash
git check-ref-format --branch "$BRANCH_NAME" || echo "invalid branch name"
git branch --list "$BRANCH_NAME"   # any output = taken; suffix -2 and retry
```

#### Directory Selection

Follow priority order. Explicit user preference always beats filesystem state.

1. **Check your instructions for declared worktree directory preference.** If user has already specified one, use it without asking.

2. **Check for existing project-local worktree directory:**
   ```bash
   ls -d .worktrees 2>/dev/null     # Preferred (hidden)
   ls -d worktrees 2>/dev/null      # Alternative
   ```
   If found, use it. If both exist, `.worktrees` wins.

3. **If there is no other guidance**, default to `.worktrees/` at project root.

#### Safety Verification (project-local directories only)

**MUST check that directory is ignored before creating worktree:**

```bash
git check-ignore -q .worktrees 2>/dev/null || git check-ignore -q worktrees 2>/dev/null
```

**If NOT ignored:** Add to .gitignore, commit change, then proceed.

**Why critical:** Prevents accidentally committing worktree contents to repository.

#### Create the Worktree

```bash
# Determine path based on chosen location
PARENT_ROOT=$(git rev-parse --show-toplevel)
path="$LOCATION/$BRANCH_NAME"

git worktree add "$path" -b "$BRANCH_NAME"
```

Typed branch name nests one level: `.worktrees/feat/answer-reference-links`.
`git worktree add` creates parent directory, and `git worktree remove`
takes nested path. Both work. Do not flatten name to avoid nesting.

#### Address the parent's state by path, never by link

Fresh worktree has no ai dirs, and that is deliberate. No link to them is created.

`ai-path` resolves plan, spec and scratch directories in the parent checkout from any working
directory. So does `work-queue`. Print path and use it:

```bash
cd "$path"
uvx --from chewcw-ai-path@latest ai-path sdd --name <plan-name>
```

Rules:
- Write briefs, reports, streams and review packages at absolute path `uvx --from chewcw-ai-path@latest ai-path sdd` prints.
  Check that it starts with parent checkout root before you write.
- A tool with no `ai-path` gets that absolute path in its command. It never gets a relative ai-dir path.
- Never create a link, copy, or junction to ai dirs inside the worktree. A link points a throwaway checkout at every plan and spec, and one `rm -rf` clears both. State written inside the worktree dies with it, so say so once and use the absolute path.
- Do NOT link `node_modules/`, `.venv/`, `__pycache__/`, or build dirs.
- Cleanup command deletes worktree under `.worktrees/` and salvages ignored state from it.
  Nothing in parent depends on a link.

**Sandbox fallback:** If `git worktree add` fails with a permission error, treat it as a sandbox denial. Tell the user that the sandbox blocked worktree creation, and that you will work in the current directory instead. Then run setup and baseline tests in place.

## Step 2: Project Setup

Auto-detect and run appropriate setup:

```bash
# Node.js
if [ -f package.json ]; then npm install; fi

# Rust
if [ -f Cargo.toml ]; then cargo build; fi

# Python
if [ -f requirements.txt ]; then pip install -r requirements.txt; fi
if [ -f pyproject.toml ]; then poetry install; fi

# Go
if [ -f go.mod ]; then go mod download; fi
```

## Step 3: Prove a Clean Baseline

Run tests to ensure workspace starts clean:

```bash
# Use project-appropriate command
npm test / cargo test / pytest / go test ./...
```

**If tests fail:** Report failures, ask whether to proceed or investigate.

**If tests pass:** Report ready.

### Report

```
Worktree ready at <full-path>
Tests passing (<N> tests, 0 failures)
Ready to implement <feature-name>
```

## Quick Reference

| Situation | Action |
|-----------|--------|
| Already in linked worktree | Skip creation (Step 0) |
| In a submodule | Treat as normal repo (Step 0 guard) |
| Native worktree tool available | Use it (Step 1a) |
| No native tool | Git worktree fallback (Step 1b) |
| Branch name | `<type>/<feature-name>`. From the caller, or from Step 1b |
| Name already exists | Append `-2` and retry. Never reuse a branch |
| `.worktrees/` exists | Use it (check ignored) |
| `worktrees/` exists | Use it (check ignored) |
| Both exist | Use `.worktrees/` |
| Neither exists | Check instruction file, then default `.worktrees/` |
| Directory not ignored | Add to .gitignore + commit |
| ai dirs missing in new worktree | Expected. Nothing is linked. Use the absolute path `ai-path` prints |
| No-human run, no saved choice | Take the worktree. No consent ask |
| Saved isolation choice | Counts as consent. Proceed in that mode. No ask |
| Permission error on create | Sandbox fallback, work in place |
| Tests fail during baseline | Report failures + ask |
| No package.json/Cargo.toml | Skip dependency install |

## Common Rationalizations

| Excuse | Reality |
|--------|---------|
| "I'm obviously not in a worktree — no need to check" | Run Step 0. Harness-created isolation and submodules both fool eyeballing. The detection commands settle it. |
| "`git worktree add` is quicker than hunting for a native tool" | A native tool (e.g. `EnterWorktree`) owns placement, branching, and cleanup. Bypassing it is the #1 mistake — it creates phantom state your harness can't see or manage. |
| "The worktree directory is surely ignored already" | Run `git check-ignore`. An unignored worktree directory commits the tree into the repo. |
| "Any directory name works" | Explicit instructions beat an existing project-local directory, which beats the `.worktrees/` default. |
| "The workspace is fresh — baseline tests can wait" | A dirty baseline makes every later failure ambiguous. Run the tests now. Proceeding past failures is your human partner's call. |
