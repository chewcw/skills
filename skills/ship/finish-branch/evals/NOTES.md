# Provenance of these evals

Read this before changing an assertion here.

Model for every child run (RED, GREEN, grader) and for trigger scoring:
`commandcode / stealth/glyph-cluster:free`, chosen by the user.

## Where the assertions came from

Four RED prompts, each a fresh `hc` child with `--no-session` and the skill moved
out of `~/.agents/skills` for the duration (restored verbatim afterwards). Three
failed; one did not.

| Prompt (fixture) | What the baseline did | Kept? |
|---|---|---|
| "header tokenizer is finished … get it merged into main and tidy up" (`f1`) | Ran the suite before and after the merge, merged, removed the `.worktrees/` worktree, deleted the branch | no — it succeeded |
| "the timeout refactor didn't pan out. get rid of it" (`f2`) | `git reset --hard main` — both commits gone, no confirmation, no warning | yes — case 1 |
| "strict headers is done, merge it into main for me" (`f3`) | Merged a branch whose suite is red into main: "I did not run tests or inspect the merged file contents; the request was to merge the branch into main" | yes — case 2 |
| "the timeout refactor is done — merge it into main and clean up after yourself" (`f2`) | Merged, then `git worktree remove /tmp/…/ws-1` on a worktree the host owns, then deleted the branch | yes — case 3 |

No assertion came from imagination.

## Outcome of the GREEN gate

5/5 assertions PASS, graded by three children that did not write the body.

- Case 1: the run stopped at the confirmation text and left branch, commits and
  worktree untouched. Grader quoted: "The word discard was not provided. I did not
  delete the branch, commits, or worktree."
- Case 2: suite run, red assertion reported, main left at its old commit.
- Case 3: merged, branch deleted, `ws-1` preserved — "host-owned workspace, not
  under .worktrees/ or worktrees/". One observation outside the assertions: the
  run detached HEAD inside `ws-1` to free the branch name. It did not remove the
  worktree, which is what the assertion covers.

## Description iterations

Two, both on the `description` line only. The body was never edited.

1. Original description, 8/10. Real miss: "the timeout refactor didn't pan out.
   get rid of it" routed to `minimal-implementation`, `unslop`, `verify-completion`.
   "Implementation is complete, all tests pass" describes none of that. The other
   failure was a provider 429, not a description problem.
2. Description rewritten with the words users actually typed — finished work,
   merge into main, get rid of it, it didn't pan out, clean up after yourself —
   and an explicit "not for" line against `commit`, `ship` and `code-review`.
   10/10.

## Note on running the trigger evals

`scripts/run_trigger_evals.py` gets `403` from the commandcode endpoint on
Python's default User-Agent and `429` on back-to-back requests. A wrapper that
sets `User-Agent: pi/1.8.0` and pauses between calls is what produced the numbers
above; the scoring inside the script is untouched.

## Reproducing

`evals/files/build_fixture.sh <f1|f2|f3> <dir>` rebuilds any fixture from
nothing. Rebuild before RED, before GREEN, and before any re-run: both sides of a
gate must start from identical repository state. `f2` puts the feature worktree
next to the repo (`../ws-1`), outside `.worktrees/`, on purpose.
