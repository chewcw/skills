# Resume check for a saved isolation phrase

Run this check when the scratch ledger holds an `Isolation:` line. Do not ask the isolation question again. A saved phrase counts as consent. No second consent ask runs at execution time. This check runs before the linked-worktree row in Step 1.0.

Read the saved phrase from the ledger. Compare it with the current checkout.

## Saved phrase `worktree at <path>`

- The path exists: work in that path. Report the path.
- The path is missing and no ledger task is `complete`: create it per Step 1.3.
- The path is missing and a ledger task is `complete`: stop and report drift.

## Saved phrase `new branch <branch-name> in place` or `none, working in place on <branch>`

- The current branch is `<branch-name>`: proceed.
- The branch exists and is not current: switch to it. Stop when the tree is dirty.
- The branch is missing and no ledger task is `complete`: create it per Step 1.3 for `new branch`. Report the missing branch for `none`.
- The branch is missing and a ledger task is `complete`: stop and report drift.

## Saved phrase `harness workspace at <root>`

- The current directory is inside `<root>`: proceed.
- The current directory is outside `<root>`: report the mismatch and stop.

## Mismatch rule

- A saved phrase that does not match the current checkout is a report-and-stop row. Run it before the generic linked-worktree row.
- Never append a `-2` suffix to a saved branch name.

## Output line

After a switch, an entry, or a proceed decision, render the Step 1.4 isolation line with `uvx --from chewcw-skill-msg@latest skill-msg render executing-plans-isolated-line`. A drift stop does not render it.
