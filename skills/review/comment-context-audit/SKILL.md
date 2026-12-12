---
name: comment-context-audit
description: |
  Audit code comments and git commit messages so they stay clear when the agent's context (spec, plan, chat) is gone.

  Use when:
  - you just wrote or edited code with comments
  - you are about to finalize a commit message
  - the user asks to audit comments or commit messages

  Flags orphaned references ("per the plan", "see the design doc", ticket/session IDs) and identifiers only a spec defines (`A5`, `R3`, `task 4`).

  Not for general code review, linting, or style enforcement.
---

# Comment Context Audit

## Defaults

Every question here names one default, marked `[default]` on one option.
Silence takes it. So does a run with no human present.
Say which default you took, and why, in one line.
A gate that decides whether work proceeds defaults to no.
A default never publishes, deletes, tags, merges, or rewrites shared history.

Catches a specific failure mode of AI coding agents. A comment or a commit message reads fine to the agent in the moment. The agent holds the spec, the plan, or the conversation in its context window. The same text becomes confusing or misleading once that context disappears.

## The two problems this catches

1. **Unclear to a human.** The comment/message is jargon-heavy, elliptical, or written in a shorthand that made sense mid-generation but doesn't stand alone.
2. **Orphaned references.** The text points at something that is not in the repository. Examples are a spec or plan file that was never checked in, a ticket number with no accessible tracker, and a session or thread reference. The list continues with a phrase like "as discussed," "per the plan," "per our conversation," "as previously outlined," or "see the design doc". It also covers a vague "this" or "that approach" with no resolvable antecedent in the code. Another example is an **identifier** whose defining document is not in the repository, such as an assertion number, a requirement ID, or a task number.

The test for both is one question. Assume a human or a fresh agent has only this repository checked out, with no chat history and no external docs. **Can that reader fully understand this comment or commit message?** If no, it is a hit.

## Two axes: target × mode

|              | Code comments                                             | Commit messages                                                |
|--------------|-------------------------------------------------------------|------------------------------------------------------------------|
| **Self-review** | Right after writing/editing a file, before considering the change done | Right before finalizing a commit message, before running `git commit` |
| **Audit**       | Manually triggered scan of existing comments in a file/dir/repo | Manually triggered scan of `git log`, manually triggered only |

Self-review is proactive and automatic. Do it whenever you just wrote code or are about to write a commit message, without being asked. Audit mode is reactive. Run it only when the user asks, for example "audit the comments in src/" or "check our commit history for this kind of thing".

## Mode 1: Self-review — code comments

Run this right after you finish writing or editing code, before you consider the task done.

1. Re-read every comment you just added or modified (not the whole file — just your diff).
2. For each one, apply the test above. Specifically check for:
   - A reference to "the spec," "the plan," "the design doc," or "our discussion". The same applies to a ticket ID, a session, or any artifact not present in the current repo.
   - Shorthand or internal jargon that assumes context only you have (e.g., "per approach B" with no approach A/B ever defined in-repo).
   - An identifier that only a spec, a plan, or a chat defines, such as `A5`, `R3`, `task 4`, or `decision 2`. This applies to test titles, log messages, symbol names, and string literals, not only to comments. An identifier is a reference like any other, and the reader cannot resolve it. Name the behaviour instead: `it('keeps group detection in step with the declared flag')`.
   - A comment that explains *what* the code does when the code is already self-evident. The same applies to a comment that explains *why* with an unresolvable reference instead of the actual reason.
3. Fix in place. Rewrite the comment so it carries the reasoning ("why") directly. If the "why" genuinely lives in an external doc, do one of two things. Inline the relevant one or two sentences of that reasoning. Or reference it by a stable identifier that will remain resolvable. One example is a URL to a tracked issue, or a path to a file that IS checked into the repo. Never reference a conversation or an ephemeral session.
4. If a comment is fine, leave it untouched. Don't rewrite comments outside your diff in this mode — that's audit mode's job.

## Mode 2: Self-review — commit messages

Run this right before finalizing a commit message you're about to write.

1. Apply the same test: would this message make sense to someone with only `git log` and the diff, no other context?
2. Flag or rewrite a message that says "per the plan discussed," "implements the approach from our chat," or "as specified". The same applies to "final fix" with no indication of what was tried before. It also applies to a ticket or session ID with no way to look it up.
3. Since the commit hasn't happened yet, just rewrite the message directly — there's no "flag only" case here.
4. A good replacement states the *what* and the *why* in the message itself. It names what changed and the concrete reason: a bug symptom, a requirement, or a tradeoff. It never points at something outside the repo.

## Mode 3: Audit — code comments (manual trigger only)

1. Ask the user (if not already specified) which scope to scan: a file, a directory, or the whole repo. Default: the scope this session touched.
2. Extract comments with `scripts/scan_comments.py`, which does simple language-aware extraction for common languages (see `--help`). Then pre-filter with the `scripts/suspicious_patterns.py` heuristics, which hold the orphan-reference phrases and jargon markers. This keeps you from reading every comment by hand in a large codebase.
3. For each pre-filter candidate, apply the test above yourself. The heuristics are a net, not a verdict. False positives are expected, and you can dismiss them.
4. Present findings to the user as a list: file, line, the comment text, and why it's a hit (unclear vs. orphaned reference).
5. Offer to fix them in place. Fix only the ones the user approves, or all of them when the user says "fix everything you found". Do not rewrite a whole codebase's comments without confirmation. Audit mode can surface a large volume of changes. Default: report only. No comment is rewritten.

## Mode 4: Audit — commit messages (manual trigger only)

1. Ask the user for the scope: how many commits back, a branch, or a date range. Default: the commits this branch added over its base.
2. Use `scripts/check_push_status.sh` first to determine, for the commits in scope, which are unpushed (exist only in the local branch, not in the upstream tracking branch) vs. pushed/shared.
3. Scan the messages in scope (via `git log`) against the same suspicious-pattern heuristics used for comments.
4. Present findings, tagged as **pushed** or **unpushed**.
5. For **unpushed** commits, offer to fix them with an interactive rebase (`git rebase -i` + `reword`). Do that only with explicit user confirmation. Even a local history rewrite changes commit hashes. Default: no rewrite. Flag the message and leave it.
6. For **pushed** commits, flag only. Rewriting shared history breaks other people's clones and any deployed reference to those hashes. Never rewrite a pushed commit's message, even when someone asks in the moment. If a fix is truly warranted, suggest an intentional history rewrite, communicated separately and outside this skill's scope. Usually better: accept the message as it is, and add a note in a follow-up commit when the context must be preserved.

## What "good" looks like (examples)

**Bad comment:** `// per the plan, use approach B here`
**Good comment:** `// Batch these updates instead of writing one row at a time — the naive version took 40s on the 50k-row fixture in testing`

**Bad commit message:** `fix stuff as discussed`
**Good commit message:** `Fix race condition in session cleanup: cleanup timer could fire before the write lock was released, dropping in-flight writes`

**Bad comment:** `// see spec.md for details` (when spec.md is not tracked in the repo)
**Good comment:** inline the one or two sentences of actual reasoning, or point to a tracked, stable artifact. One example is an issue URL. Another is a doc that IS in the repo.

**Bad test title:** `it('A5 keeps group detection in step with the declared flag')` — `A5` lives in a spec the repository does not contain
**Good test title:** `it('keeps group detection in step with the declared flag')`

**Bad issue body:** "conformance assertion A5 keeps the flag and the behaviour in step"
**Good issue body:** "the conformance suite's group-detection assertion keeps the flag and the behaviour in step"

A published issue or PR body counts as shipped text. It outlives the plan the identifier came from.

## Notes

- This skill is about clarity and self-containedness. It does not cover comment *quantity* or general style, such as "add more comments" or "follow the Google C++ style guide". Leave those concerns to other tools and skills.
- Don't flag comments just for being terse — a short comment that's still fully self-contained ("// guards against divide-by-zero on empty input") is fine.
- When in doubt about a reference, ask one question. Will this still make sense to a reader a year from now, with only this repo checked out?
