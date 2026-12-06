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

Catches a specific failure mode of AI coding agents: comments and commit messages that read fine to the agent in the moment (because it has the spec, the plan, or the conversation in its context window) but become confusing or misleading once that context disappears.

## The two problems this catches

1. **Unclear to a human.** The comment/message is jargon-heavy, elliptical, or written in a shorthand that made sense mid-generation but doesn't stand alone.
2. **Orphaned references.** The text points at something that isn't in the repository: a spec or plan file that was never checked in, a ticket number with no accessible tracker, a phrase like "as discussed," "per the plan," "per our conversation," "as previously outlined," "see the design doc," a session/thread reference, a vague "this" / "that approach" with no resolvable antecedent in the code itself, or an **identifier** — assertion number, requirement ID, task number — whose defining document is not in the repository.

The test for both: **could a human (or a fresh agent) with only this repository checked out — no chat history, no external docs — fully understand this comment or commit message?** If no, it's a hit.

## Two axes: target × mode

|              | Code comments                                             | Commit messages                                                |
|--------------|-------------------------------------------------------------|------------------------------------------------------------------|
| **Self-review** | Right after writing/editing a file, before considering the change done | Right before finalizing a commit message, before running `git commit` |
| **Audit**       | Manually triggered scan of existing comments in a file/dir/repo | Manually triggered scan of `git log`, manually triggered only |

Self-review is proactive and automatic — do it as a matter of course whenever you've just written code or are about to write a commit message, without being asked. Audit mode is reactive — only run it when the user explicitly asks (e.g., "audit the comments in src/", "check our commit history for this kind of thing").

## Mode 1: Self-review — code comments

Run this right after you finish writing or editing code, before you consider the task done.

1. Re-read every comment you just added or modified (not the whole file — just your diff).
2. For each one, apply the test above. Specifically check for:
   - References to "the spec," "the plan," "the design doc," "our discussion," a ticket ID, a session, or any artifact not present in the current repo.
   - Shorthand or internal jargon that assumes context only you have (e.g., "per approach B" with no approach A/B ever defined in-repo).
   - An identifier that only a spec, plan, or chat defines: `A5`, `R3`, `task 4`, `decision 2`. This applies to test titles, log messages, symbol names, and string literals, not only to comments — an identifier is a reference like any other, and the reader cannot resolve it. Name the behaviour instead: `it('keeps group detection in step with the declared flag')`.
   - Comments that explain *what* the code does when the code is already self-evident, or that explain *why* using an unresolvable reference instead of the actual reason.
3. Fix in place: rewrite the comment so the reasoning ("why") is captured directly and self-sufficiently. If the "why" genuinely lives in an external doc, either (a) inline the relevant one or two sentences of that reasoning, or (b) reference it by a stable identifier that *will* remain resolvable (e.g., a URL to a tracked issue, or a path to a file that IS checked into the repo) — never a reference to a conversation or an ephemeral session.
4. If a comment is fine, leave it untouched. Don't rewrite comments outside your diff in this mode — that's audit mode's job.

## Mode 2: Self-review — commit messages

Run this right before finalizing a commit message you're about to write.

1. Apply the same test: would this message make sense to someone with only `git log` and the diff, no other context?
2. Flag/rewrite messages that say things like "per the plan discussed," "implements the approach from our chat," "as specified," "final fix" (with no indication of what was tried before), or that reference ticket/session IDs with no way to look them up.
3. Since the commit hasn't happened yet, just rewrite the message directly — there's no "flag only" case here.
4. A good replacement states the *what* and *why* in the message itself: what changed, and the concrete reason (a bug symptom, a requirement, a tradeoff) — not a pointer to something outside the repo.

## Mode 3: Audit — code comments (manual trigger only)

1. Ask the user (if not already specified) which scope to scan: a file, a directory, or the whole repo.
2. Use `scripts/scan_comments.py` to extract comments (it does simple language-aware comment extraction for common languages — see `--help`) and pre-filter with `scripts/suspicious_patterns.py` heuristics (list of orphan-reference phrases and jargon markers) so you're not manually reading every comment in a large codebase.
3. For each candidate flagged by the pre-filter, apply the test above yourself — the heuristics are a net, not a verdict; false positives are expected and fine to dismiss.
4. Present findings to the user as a list: file, line, the comment text, and why it's a hit (unclear vs. orphaned reference).
5. Offer to fix them in place. Only fix ones the user confirms (or all, if they say "fix everything you found") — don't silently rewrite a whole codebase's comments without confirmation, since audit mode may surface a large volume of changes.

## Mode 4: Audit — commit messages (manual trigger only)

1. Ask the user for the scope: how many commits back, a branch, or a date range.
2. Use `scripts/check_push_status.sh` first to determine, for the commits in scope, which are unpushed (exist only in the local branch, not in the upstream tracking branch) vs. pushed/shared.
3. Scan the messages in scope (via `git log`) against the same suspicious-pattern heuristics used for comments.
4. Present findings, tagged as **pushed** or **unpushed**.
5. For **unpushed** commits: offer to fix via interactive rebase (`git rebase -i` + `reword`), and only do so with explicit user confirmation, since rewriting history — even locally — changes commit hashes.
6. For **pushed** commits: flag only. Explain why: rewriting shared history breaks other people's clones and any deployed references to those hashes. Never attempt to rewrite a pushed commit's message even if asked directly in the moment — instead suggest that a fix, if truly warranted, be handled by an intentional, separately-communicated history rewrite outside this skill's scope, or (usually better) accepted as-is with a note added in a follow-up commit if the context truly needs to be preserved somewhere.

## What "good" looks like (examples)

**Bad comment:** `// per the plan, use approach B here`
**Good comment:** `// Batch these updates instead of writing one row at a time — the naive version took 40s on the 50k-row fixture in testing`

**Bad commit message:** `fix stuff as discussed`
**Good commit message:** `Fix race condition in session cleanup: cleanup timer could fire before the write lock was released, dropping in-flight writes`

**Bad comment:** `// see spec.md for details` (when spec.md is not tracked in the repo)
**Good comment:** either inline the one or two sentences of actual reasoning, or point to a tracked, stable artifact (an issue URL, a doc that IS in the repo).

**Bad test title:** `it('A5 keeps group detection in step with the declared flag')` — `A5` lives in a spec the repository does not contain
**Good test title:** `it('keeps group detection in step with the declared flag')`

**Bad issue body:** "conformance assertion A5 keeps the flag and the behaviour in step"
**Good issue body:** "the conformance suite's group-detection assertion keeps the flag and the behaviour in step"

A published issue or PR body counts as shipped text. It outlives the plan the identifier came from.

## Notes

- This skill is about clarity and self-containedness, not comment *quantity* or general style (e.g., "add more comments," "follow the Google C++ style guide") — leave those concerns to other tools/skills.
- Don't flag comments just for being terse — a short comment that's still fully self-contained ("// guards against divide-by-zero on empty input") is fine.
- When in doubt about whether a reference is "resolvable," the bar is: will this still make sense to someone reading it a year from now, with only this repo checked out?
