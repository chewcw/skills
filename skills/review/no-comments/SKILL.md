---
name: no-comments
description: |
  Delete code comments by default. Keep only five exceptions.

  Use when:
  - you just wrote or edited code with comments
  - the user asks for "no comments" or a "strict comment pass"

  Spawn a fresh sub-agent for the cleanup pass when you can. Run the pass yourself when you cannot. Offer encodings for constraint comments.

  Not for commit messages. The commit skill owns commit messages.
---

# No comments

## Defaults

Every question here names one default, marked `[default]` on one option.
Silence takes it. So does a run with no human present.
Say which default you took, and why, in one line.
A gate that decides whether work proceeds defaults to no.
A default never publishes, deletes, tags, merges, or rewrites shared history.

Code carries the meaning. A comment earns its place only under an exception below.

## Write-time rule

Run this rule right after you write or edit code.
Run it before you consider the change done.

1. Write no comment by default.
2. Delete each comment you added that repeats the code.
3. Delete each comment that states the obvious.
4. Keep a comment only when an exception below applies to that comment.
5. Delete the comment when no exception applies.

## Exceptions

Keep a comment only in these five cases:

- Legal or licence headers.
- Behavior that an external dependency, platform, vendor, or protocol forces on you.
  Keep the comment only with proof from a live code path.
- `// prettier-ignore`.
  Keep style-only suppressions. Keep suppressions for a faulty lint rule.
- Doc comments that define a public API contract.
- Issue or RFC links that explain a constraint code cannot express.

Correctness and safety suppressions do not stay.
Delete the suppression. Fix the code under the suppression.
Mark the exact symbol that needs the fix.

## Spec-only names

A name from a spec or plan is a comment problem in one more form.
Rename the name to the behavior it describes.

- Bad test title: `it('A5 keeps group detection in step with the declared flag')`
- Good test title: `it('keeps group detection in step with the declared flag')`

Apply the same rule to log text, symbol names, and string literals.

## Cleanup pass

Run this pass only when a human asks for it.
Trigger phrases are "no comments" and "strict comment pass".

Scope is the files the caller names.
With no named files, scope is the diff against `main`, plus the working tree.

1. Spawn one fresh sub-agent when a spawn tool exists. Give the sub-agent the scope.
2. Give the sub-agent the prompt in `references/comment-sicko.md`.
Give the sub-agent `references/why.md` too. The prompt names the `why` skill. That file holds the vendored text for that step.
3. The sub-agent writes no application code. The sub-agent reports only.
4. Each flag names one touched file, one comment, and one exact symbol.

If no subagent can be dispatched, run the cleanup pass yourself.
Apply the prompt in `references/comment-sicko.md` as your own flagging checklist.
Apply `references/why.md` for the step the prompt names.
Write your flags first.
Edit no code during that phase.
Mark the pass as a self-run with no subagent dispatched.
Name the reason no subagent was dispatched in that mark.
Steps 5 to 11 then judge and fix the flags from either path.

5. Check each flag against the exceptions above.
6. Reject scope escapes, sub-agent code edits, and false keep claims.
7. Trace the named symbol when a keep claim stays unclear.
8. Fix trivial accepted flags directly.
   Trivial fixes delete a dead path or drop an unused parameter.
9. Make the smallest root-cause fix in scope for each accepted flag.
10. Report each out-of-scope root cause as open work.
11. Report each code reshape need as open work. Do not reshape code in this pass.

Scan a large scope first when the scope holds many files:

1. Extract comments with `scripts/scan_comments.py`.
2. Pipe the output to `scripts/suspicious_patterns.py`.
3. Read each hit yourself. A hit is a lead, not a verdict.

## Constraint comments

Constraint comments say "do not delete", "do not change", or "talk to X first".

1. Offer the cheapest encoding in scope first.
   Choices are a type, a test, a runtime check, or a CI lint rule.
2. Wait for approval before you add the encoding.
   Unattended runs need approval in advance.
3. With approval, add the encoding. Then delete the comment.
4. With no approval, delete the comment. Report the constraint as open.

## Report

Report these items for the cleanup pass:

- Self-run mark with its reason, when no subagent was dispatched.
- Deletion count.
- Kept comments, with the exception for each one.
- Restored comments, with proof for each one.
- Fixes made.
- Encoding offers, encodings added, and constraints left open.
- Reshapes and root causes left open.

## Notes

- Commit messages belong to the commit skill. This skill does not check commit messages.
- This skill does not audit commit history.
- Name the concrete behavior in each remaining comment. A reader with only this repo must understand it.
