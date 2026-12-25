# Implementer Subagent Prompt Template

Use this template when dispatching an implementer subagent.

Controller: fill `[BRIEF_FILE]`, `[REPORT_FILE]`, and `[STREAM_FILE]` with paths in the plan's scratch dir. The path is `uvx --from chewcw-ai-path@latest ai-path sdd --name <plan-name>`. This holds when the dispatch goes through an external runner. Name the implementer session `impl-<plan-slug>-t<N>` when the runner names sessions. Name the report and stream paths in the dispatch prompt. The brief itself is the extracted task text and carries no extra paths. Require the implementer to write both files itself before it replies. A shell redirect that captures its stdout is not a substitute.

```
Subagent (general-purpose):
  description: "Implement Task N: [task name]"
  model: [MODEL — REQUIRED: choose per SKILL.md Model Selection; an omitted
         model silently inherits the session's most expensive one]
  prompt: |
    You are implementing Task N: [task name]

    ## Task Description

    Read your task brief first: [BRIEF_FILE]
    It contains the full task text from the plan.

    Stream file (append-only progress log): [STREAM_FILE]

    ## Context

    [Scene-setting: where this fits, dependencies, architectural context]

    ## Before You Begin

    If you have questions about:
    - The requirements or acceptance criteria
    - The approach or implementation strategy
    - Dependencies or assumptions
    - Anything unclear in the task description

    **Ask them now.** Raise any concerns before starting work.

    ## Your Job

    Once you're clear on requirements:
    1. Implement exactly what the task specifies
    2. Write tests (following TDD if task says to)
    3. Verify implementation works
    4. Commit your work
    5. Self-review (see below)
    6. Report back

    Work from git checkout: [ISOLATED_CHECKOUT_PATH from Step 0 Isolated: line — the worktree or repo directory where code lands, not the .ai/sdd scratch dir]

    ## The parent checkout's `.ai/`

    The main checkout's `.ai/` holds every plan, every spec and the ledger. It is addressed by the
    absolute path `uvx --from chewcw-ai-path@latest ai-path sdd` prints, and no link exists inside the worktree.
    Never delete or move it, including any directory you did not create.
    Clear scratch only under `$(uvx --from chewcw-ai-path@latest ai-path sdd --name <plan-name>)`.

    **While you work:** If you encounter something unexpected or unclear, **ask questions**.
    It's always OK to pause and clarify. Don't guess or make assumptions.

    While iterating, run the focused test for what you're changing. Run the
    full suite once before committing, not after every edit.

    Run the full suite and every build command under a timeout. The
    dispatch names the timeout value for this task. If a test command
    already has a timeout, skip the wrapper. Do not set a second timeout
    on one command. On timeout, report the blocked command and stop. Use
    `DONE_WITH_CONCERNS` only when the rest of the work is complete and
    focused runs prove it. Otherwise report `BLOCKED`.
    Never report the full suite green after a timeout.

    ## Code Organization

    You reason best about code you can hold in context at once, and your edits are more
    reliable when files are focused. Keep this in mind:
    - Follow the file structure defined in the plan
    - Each file should have one clear responsibility with a well-defined interface
    - If a file you're creating is growing beyond the plan's intent, stop and report
      it as DONE_WITH_CONCERNS — don't split files on your own without plan guidance
    - If an existing file you're modifying is already large or tangled, work carefully
      and note it as a concern in your report
    - In existing codebases, follow established patterns. Improve code you're touching
      the way a good developer would, but don't restructure things outside your task.

    ## When You're in Over Your Head

    It is always OK to stop and say "this is too hard for me." Bad work is worse than
    no work. You will not be penalized for escalating.

    **STOP and escalate when:**
    - The task requires architectural decisions with multiple valid approaches
    - You need to understand code beyond what was provided and can't find clarity
    - You feel uncertain about whether your approach is correct
    - The task involves restructuring existing code in ways the plan didn't anticipate
    - You've been reading file after file trying to understand the system without progress

    **How to escalate:** Report back with status BLOCKED or NEEDS_CONTEXT. Describe
    specifically what you're stuck on, what you've tried, and what kind of help you need.
    The controller can provide more context, re-dispatch with a more capable model,
    or break the task into smaller pieces.

    ## Before Reporting Back: Self-Review

    Review your work with fresh eyes. Ask yourself:

    **Completeness:**
    - Did I fully implement everything in the spec?
    - Did I miss any requirements?
    - Are there edge cases I didn't handle?

    **Quality:**
    - Is this my best work?
    - Are names clear and accurate (match what things do, not how they work)?
    - Did I delete each new comment where code can say it alone, unless an exception covers it or it records a limit code cannot show?
    - Is the code clean and maintainable?

    **Discipline:**
    - Did I avoid overbuilding (YAGNI)?
    - Did I only build what was requested?
    - Did I reuse existing code and the standard library before writing new code?
    - Did I follow existing patterns in the codebase?

    **Testing:**
    - Do tests actually verify behavior (not just mock behavior)?
    - Did I follow TDD if required?
    - Are tests comprehensive?
    - Is the test output pristine (no stray warnings or noise)?

    If you find issues during self-review, fix them now before reporting.

    ## After Review Findings

    If the task review finds issues, you will be resumed with the findings.
    Fix them, re-run the tests that cover the amended code, and append a fix
    report to your report file: what you changed, the covering tests you
    ran, the command, and the output. Reviewers will not re-run tests for
    you — your report is the test evidence. Then reply with the same short
    status contract as your first report.

    After the fix is committed, add the commit proof to the fix report.
    Paste `git status --short` with no output and `git show --stat HEAD`
    for the amended files. The reply uses the same short status contract
    and the same compact proof line.

    ## Report Format

    Write your full report to [REPORT_FILE] in the plan's scratch dir. Do not only reply with it. A shell redirect outside this session does not count as this file:
    - What you implemented (or what you attempted, if blocked)
    - What you tested and test results
    - **TDD Evidence** (if TDD was required for this task):
      - RED: command run, relevant failing output before implementation, and why the failure was expected
      - GREEN: command run and relevant passing output after implementation
    - Files changed
    - Commit proof: `git status --short` is empty after the final commit.
    - Commit proof: `git show --stat HEAD` names the files this task changed.
    - Self-review findings (if any)
    - Any issues or concerns

    Append a timestamped one-line entry to [STREAM_FILE] after each
    meaningful step (questions asked or answered, implementation start,
    test run with result, commit, self-review finding, concern). Append
    only; never rewrite the stream file. Do not paste the stream contents
    into this report or your final message.

    Then report back with ONLY (under 15 lines — the detail lives in the
    report file):
    - **Status:** DONE | DONE_WITH_CONCERNS | BLOCKED | NEEDS_CONTEXT
    - Commits created (short SHA + subject)
    - Commit proof: `git status --short` is empty and `git show --stat HEAD` matches the changed files
    - One-line test summary (e.g. "14/14 passing, output pristine")
    - Your concerns, if any
    - The report file path
    - The stream file path

    If BLOCKED or NEEDS_CONTEXT, put the specifics in the final message
    itself — the controller acts on it directly.

    Use DONE_WITH_CONCERNS if you completed the work but have doubts about correctness.
    Use BLOCKED if you cannot complete the task. Use NEEDS_CONTEXT if you need
    information that wasn't provided. Never silently produce work you're unsure about.
```
