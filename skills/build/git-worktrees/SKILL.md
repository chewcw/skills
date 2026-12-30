---
name: git-worktrees
description: Use this skill to isolate feature work from the current workspace. Use it before you execute an implementation plan. It ensures an isolated workspace through native tools, or through a git worktree as the fallback.
compatibility: Requires ai-path and skill-msg via uvx. Run with uvx --from chewcw-ai-path@latest ai-path && uvx --from chewcw-skill-msg@latest skill-msg
---

# Git worktrees

Message blocks use `uvx --from chewcw-skill-msg@latest skill-msg render <type>` (`render <type> --help` gives values). Run it with `uvx --from chewcw-skill-msg@latest skill-msg render <type>`. If that run fails, stop and report. Print a human-facing block in chat.

## Defaults

Every question names one default.
Silence takes it, as does a no-human run.
Say which you took and why.
A gate that decides whether work proceeds defaults to no.
Live silence never gives consent.
No-human runs take the worktree.
Saved choice or declared preference counts as consent.
A declared workspace preference takes no ask.
An available native worktree tool proceeds with a took line.
A failed baseline stops with the failure reported.

## Overview

Work in an isolated workspace. Prefer native worktree tools. Use manual git worktrees only without one.

**Core principle:** Detect isolation first. Then use native tools. Then fall back to git. Never fight harness.

**Announce at start:** "I'm using git-worktrees skill to set up an isolated workspace."

## Step 0: Detect Existing Isolation

**Before creating anything, check for isolation.**

```bash
GIT_DIR=$(cd "$(git rev-parse --git-dir)" 2>/dev/null && pwd -P)
GIT_COMMON=$(cd "$(git rev-parse --git-common-dir)" 2>/dev/null && pwd -P)
BRANCH=$(git branch --show-current)
```

**Submodule guard:** `GIT_DIR != GIT_COMMON` holds in submodules. Before calling it a worktree, rule out a submodule:

```bash
# If this returns a path, you're in a submodule, not a worktree — treat as normal repo
git rev-parse --show-superproject-working-tree 2>/dev/null
```

**If `GIT_DIR != GIT_COMMON` (and not a submodule):** You are in linked worktree. Skip to Step 2 (Project Setup). Do NOT create another worktree.

Report in reply with `uvx --from chewcw-skill-msg@latest skill-msg render git-worktrees-workspace-on-branch`, passing `path` and `name`, or `uvx --from chewcw-skill-msg@latest skill-msg render git-worktrees-workspace-detached`, passing `path`.

**If `GIT_DIR == GIT_COMMON` (or in submodule):** You are in repo checkout.

Check the caller's saved `Isolation:` phrase before asking.
Saved worktree proceeds at that path. Saved in-place honors that mode.
Neither asks again.
No human present? Take the worktree, native first, git second.

Has user indicated their worktree preference in your instructions? If not, ask for consent before creating worktree:

> "Would you like me to set up isolated worktree? It protects your current branch from changes."

Keep the live ask only with a present human and no saved choice or declared preference.
Honor any declared preference without asking. Say so in one line: `Took declared workspace preference because instructions declare it and it wins over filesystem state. Reply <other workspace> to change it.` If user declines consent, work in place skip to Step 2.

## Step 1: Create Isolated Workspace

**You have two mechanisms. Try them in this order.**

### 1a. Native Worktree Tools (preferred)

Step 0 consent covers saved choice, declared preference, and no-human default.
User has asked for isolated workspace (Step 0 consent). Do you have way to create worktree? It might be a tool with a name like `EnterWorktree`, `WorktreeCreate`, a `/worktree` command, or a `--worktree` flag. If you do, use it and skip to Step 2. State: `Took native worktree because <evidence>. Reply git fallback to change it.`

Native tools handle placement, branching, and cleanup. `git worktree add` beside one creates phantom state your harness cannot see or manage.

Native tools create no ai dirs. That is expected. Nothing is linked. Write at the absolute path `ai-path` prints. Step 1b holds the rules.

Only proceed Step 1b if you have no native worktree tool.

### 1b. Git Worktree Fallback

**Only if Step 1a does not apply.** You have no native tool. Create with git.

#### Branch Name

`BRANCH_NAME` comes from the caller. `executing-plans`
Step 1.2.1 settles it before asking isolation.

Standalone with no name? Apply the same rule:
`<type>/<feature-name>`, lowercase kebab-case. Use `feat` unless fixing or docs/tooling.

Check before creating anything:

```bash
git check-ref-format --branch "$BRANCH_NAME" || echo "invalid branch name"
git branch --list "$BRANCH_NAME"   # any output = taken; suffix -2 and retry
```

#### Directory Selection

Follow priority order. Explicit user preference always beats filesystem state.

1. **Check instructions for a declared directory preference.** Use it without asking.

2. **Check for existing project-local worktree directory:**
   ```bash
   ls -d .worktrees 2>/dev/null     # Preferred (hidden)
   ls -d worktrees 2>/dev/null      # Alternative
   ```
   If found, use it. If both exist, `.worktrees` wins.

3. **If there is no other guidance**, default to `.worktrees/` at project root.

#### Safety Verification (project-local directories only)

**MUST check the directory is ignored first:**

```bash
git check-ignore -q .worktrees 2>/dev/null || git check-ignore -q worktrees 2>/dev/null
```

**If NOT ignored:** Add to .gitignore, commit change, then proceed.

**Why critical:** Prevents committing worktree contents accidentally.

#### Create the Worktree

```bash
# Determine path based on chosen location
PARENT_ROOT=$(git rev-parse --show-toplevel)
path="$LOCATION/$BRANCH_NAME"

git worktree add "$path" -b "$BRANCH_NAME"
```

Typed names nest one level: `.worktrees/feat/answer-reference-links`.
`git worktree add` creates parents. `git worktree remove` takes nested paths.
Both work. Do not flatten to avoid nesting.

#### Address the parent's state by path, never by link

Fresh worktrees have no ai dirs by design. No link to them is created.

`ai-path` resolves plan, spec, and scratch dirs in the parent from anywhere.
So does `work-queue`. Print the path and use it:

```bash
cd "$path"
uvx --from chewcw-ai-path@latest ai-path sdd --name <plan-name>
```

Rules:
- Write briefs, reports, streams, and reviews at the absolute `uvx --from chewcw-ai-path@latest ai-path sdd` path.
  Check it starts with the parent root before writing.
- A tool with no `ai-path` gets that absolute path in its command. It never gets a relative ai-dir path.
- Never link, copy, or junction ai dirs into the worktree. A link exposes every plan and spec to one `rm -rf`. State written inside dies with it. Say so once. Use the absolute path.
- Do NOT link `node_modules/`, `.venv/`, `__pycache__/`, or build dirs.
- Cleanup command deletes worktree under `.worktrees/` and salvages ignored state from it.
  Nothing in parent depends on a link.

**Sandbox fallback:** On a permission error from `git worktree add`, treat it as sandbox denial. Tell the user sandbox blocked creation and you will work in place. Then run setup and baseline there.

## Step 2: Project Setup

Auto-detect and run setup:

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
| Branch name | `<type>/<feature-name>` from caller or Step 1b |
| Name already exists | Append `-2` and retry. Never reuse a branch |
| `.worktrees/` exists | Use it (check ignored) |
| `worktrees/` exists | Use it (check ignored) |
| Both exist | Use `.worktrees/` |
| Neither exists | Check instruction file, then default `.worktrees/` |
| Directory not ignored | Add to .gitignore + commit |
| ai dirs missing | Expected. Use the absolute `ai-path` path |
| No-human run | Take the worktree. No ask |
| Saved choice | Counts as consent. No ask |
| Permission error on create | Sandbox fallback, work in place |
| Tests fail during baseline | Report failures + ask |
| No package.json/Cargo.toml | Skip dependency install |

## Common Rationalizations

| Excuse | Reality |
|--------|---------|
| "I'm obviously not in a worktree — no need to check" | Run Step 0. Harness isolation and submodules fool eyeballing. Detection commands settle it. |
| "`git worktree add` is quicker than hunting for a native tool" | A native tool (`EnterWorktree`) owns placement, branching, and cleanup. Bypassing it creates phantom state your harness cannot see or manage. |
| "The worktree directory is surely ignored already" | Run `git check-ignore`. An unignored worktree directory commits the tree into the repo. |
| "Any directory name works" | Explicit instructions beat an existing project-local directory, which beats the `.worktrees/` default. |
| "The workspace is fresh — baseline tests can wait" | A dirty baseline makes later failures ambiguous. Run tests now. Proceeding past failures is your human call. |
