---
name: subagent-driven-development
description: Use this skill to run a sealed implementation plan in this session. Each task gets one fresh subagent with a clean context. The plan can also have several tasks that do not depend on each other. Use executing-plans instead when one session runs every task, with review checkpoints between them.
compatibility: Requires work-queue and ai-path on PATH or via uvx. Run with uvx --from chewcw-work-queue@latest work-queue && uvx --from chewcw-ai-path@latest ai-path
---

# Subagent-Driven Development

## Defaults

Every question here names one default, marked `[default]` on one option.
Silence takes it. So does a run with no human present.
Say which default you took, and why, in one line.
A gate that decides whether work proceeds defaults to no.
A default never publishes, deletes, tags, merges, or rewrites shared history.

Execute the plan one task at a time. Dispatch one fresh implementer subagent for each task. Dispatch one task review after each task. Dispatch one whole-branch review at the end.

**Why subagents:** You delegate tasks to specialized agents with isolated context. You write exact instructions and context for each agent. The agent stays focused on its task. The agent never inherits your session context or history. You keep your own context for coordination work.

**Core principle:** One fresh subagent for each task. One item, one runner: if the plan belongs to an issue, claim it first with `work-queue claim --stage agent:build`. The issue closes only after the work lands, through the tool's landing-evidence gate. Never start a task set whose issue is claimed by someone else. One task review for spec and quality after each task. The queue is the `work-queue` command: run it with `uvx --from chewcw-work-queue@latest
work-queue` first (no local install needed), or by the bare name if it is already on
`PATH`. Check it with `uvx --from chewcw-work-queue@latest work-queue --version`. Install
locally (`uv tool install chewcw-work-queue@latest`) only when uvx is missing. Commands
in this skill show the bare name. Run each with the uvx prefix unless `work-queue` is
already on PATH. One broad final review at the end. This gives high quality and fast iteration.

Read the project glossary once at start with `ai-path get glossary --name GLOSSARY.md`. Name its path in each implementer brief so tasks use the preferred terms. Where neither `ai-path` nor `uvx` is available, use `docs/glossary/GLOSSARY.md` and say once that you fell back to it. If the glossary skill is not installed, read `docs/glossary/GLOSSARY.md` directly and continue. Do not write the glossary here.

**Narration:** Between tool calls, write at most one short line. The ledger and the tool results hold the record.

**Continuous execution:** Do not pause between tasks. Do not ask your human partner for approval between tasks. Execute all tasks from the plan without stopping. Stop only for three reasons. You cannot resolve a BLOCKED status. Ambiguity blocks progress. All tasks are complete. Do not ask "Should I continue". Do not write progress summaries. Your partner asked you to execute the plan.

## Entry gate

- If the chat has no plan dir (`00-index.md` path) and no issue number at `agent:build`, stop and ask: "Which plan should I run? Give me the plan dir or the issue number." Do not move on until you get it.
- Do not glob plan dirs. Do not list recent plans. Do not pick one.

## Claim first

**Claim gate (before any dispatch).** Read the `issue:` field from the plan index frontmatter now. If it holds a non-zero number, claim the issue at the build rung before isolation and before any dispatch.

```bash
work-queue claim --stage agent:build --issue <n>
```

Run each command with the uvx prefix unless `work-queue` is on PATH (see Core principle).
Compare the printed artefact path with the plan directory you were handed. Stop on a mismatch. Two plans for one issue is drift.
A claim at an earlier rung never counts for the build rung. Claim again at `agent:build` even when you hold the earlier claim in this session.
Exit 1 means another runner holds the issue. Stop.
A dispatch the user named (a named runner, a named model, controller-as-reviewer) replaces only the part the user named. It does not waive this claim, the Step 1 scratch dir and ledger, or the Task Loop report and stream files.

**Claim receipt.** When the plan index names a non-zero `issue:`, write the receipt in the ledger at Step 1. Line 3 records the claim output: `Claim: #<n> at agent:build, artefact: <path>`. Copy the path from the claim output. Do not write it from memory.

## When the plan is gone

The claim line names a plan directory. A missing directory, or a `SEAL.sha256` that fails, is not a build failure. The item belongs one rung lower.

1. Run `work-queue move --issue <n> --to agent:plan --spec <the spec from the claim> --reason "plan lost: <what is missing>"`.
2. Hand off to `writing-plans`. It writes a fresh plan and seals it.
3. Do not release the claim. The item stays yours until the move.

Never re-seal a plan that is already gone. Re-planning from the spec is the next step.

## When to Use

```dot
digraph when_to_use {
    "Have implementation plan?" [shape=diamond];
    "Tasks mostly independent?" [shape=diamond];
    "Stay in this session?" [shape=diamond];
    "subagent-driven-development" [shape=box];
    "executing-plans" [shape=box];
    "Manual execution or brainstorm first" [shape=box];

    "Have implementation plan?" -> "Tasks mostly independent?" [label="yes"];
    "Have implementation plan?" -> "Manual execution or brainstorm first" [label="no"];
    "Tasks mostly independent?" -> "Stay in this session?" [label="yes"];
    "Tasks mostly independent?" -> "Manual execution or brainstorm first" [label="no - tightly coupled"];
    "Stay in this session?" -> "subagent-driven-development" [label="yes"];
    "Stay in this session?" -> "executing-plans" [label="no - parallel session"];
}
```

**vs. Executing Plans (parallel session):**
- You stay in the same session. You avoid a context switch.
- You dispatch one fresh subagent for each task. This avoids context pollution.
- You review after each task for spec compliance and code quality. You run one broad review at the end.
- You iterate faster. No human approval occurs between tasks.

## The Process

```dot
digraph process {
    rankdir=TB;

    subgraph cluster_per_task {
        label="Per Task";
        "Dispatch implementer subagent (./implementer-prompt.md)" [shape=box];
        "Implementer asks questions?" [shape=diamond];
        "Answer questions, provide context" [shape=box];
        "Implementer implements, tests, commits, self-reviews" [shape=box];
        "Generate review package, dispatch task reviewer (./task-reviewer-prompt.md)" [shape=box];
        "Spec ✅ and quality approved?" [shape=diamond];
        "Finding conflicts with plan text?" [shape=diamond];
        "Ask human partner which governs" [shape=box];
        "Fix round R of 5: R≤3 resume implementer; R≥4 fresh implementer, more capable model" [shape=box];
        "Dispatch scoped re-review (./re-review-prompt.md)" [shape=box];
        "All findings addressed?" [shape=diamond];
        "R = 5?" [shape=diamond];
        "Adjudicate each open finding" [shape=box];
        "Any load-bearing finding?" [shape=diamond];
        "STOP: report BLOCKED to human partner" [shape=box];
        "Park findings in ledger with rulings" [shape=box];
        "Append completion to ledger, mark todo complete" [shape=box];
    }

    "Setup: claim issue at agent:build, git isolation, scratch dir, ledger check, read plan, pre-flight review" [shape=box];
    "More tasks remain?" [shape=diamond];
    "Dispatch final code reviewer (code-review skill)" [shape=box];
    "Final findings? ONE fix dispatch, one scoped re-review, adjudicate residuals" [shape=box];
    "Final review clean: archive this plan's scratch dir" [shape=box];
    "Use finish-branch" [shape=box style=filled fillcolor=lightgreen];

    "Setup: claim issue at agent:build, git isolation, scratch dir, ledger check, read plan, pre-flight review" -> "Dispatch implementer subagent (./implementer-prompt.md)";
    "Dispatch implementer subagent (./implementer-prompt.md)" -> "Implementer asks questions?";
    "Implementer asks questions?" -> "Answer questions, provide context" [label="yes"];
    "Answer questions, provide context" -> "Implementer implements, tests, commits, self-reviews";
    "Implementer asks questions?" -> "Implementer implements, tests, commits, self-reviews" [label="no"];
    "Implementer implements, tests, commits, self-reviews" -> "Generate review package, dispatch task reviewer (./task-reviewer-prompt.md)";
    "Generate review package, dispatch task reviewer (./task-reviewer-prompt.md)" -> "Spec ✅ and quality approved?";
    "Spec ✅ and quality approved?" -> "Append completion to ledger, mark todo complete" [label="yes"];
    "Spec ✅ and quality approved?" -> "Finding conflicts with plan text?" [label="no"];
    "Finding conflicts with plan text?" -> "Ask human partner which governs" [label="yes"];
    "Ask human partner which governs" -> "Fix round R of 5: R≤3 resume implementer; R≥4 fresh implementer, more capable model";
    "Finding conflicts with plan text?" -> "Fix round R of 5: R≤3 resume implementer; R≥4 fresh implementer, more capable model" [label="no"];
    "Fix round R of 5: R≤3 resume implementer; R≥4 fresh implementer, more capable model" -> "Dispatch scoped re-review (./re-review-prompt.md)";
    "Dispatch scoped re-review (./re-review-prompt.md)" -> "All findings addressed?";
    "All findings addressed?" -> "Append completion to ledger, mark todo complete" [label="yes"];
    "All findings addressed?" -> "R = 5?" [label="no"];
    "R = 5?" -> "Fix round R of 5: R≤3 resume implementer; R≥4 fresh implementer, more capable model" [label="no - next round"];
    "R = 5?" -> "Adjudicate each open finding" [label="yes - breaker trips"];
    "Adjudicate each open finding" -> "Any load-bearing finding?";
    "Any load-bearing finding?" -> "STOP: report BLOCKED to human partner" [label="yes"];
    "Any load-bearing finding?" -> "Park findings in ledger with rulings" [label="no"];
    "Park findings in ledger with rulings" -> "Append completion to ledger, mark todo complete";
    "Append completion to ledger, mark todo complete" -> "More tasks remain?";
    "More tasks remain?" -> "Dispatch implementer subagent (./implementer-prompt.md)" [label="yes"];
    "More tasks remain?" -> "Dispatch final code reviewer (code-review skill)" [label="no"];
    "Dispatch final code reviewer (code-review skill)" -> "Final findings? ONE fix dispatch, one scoped re-review, adjudicate residuals";
    "Final findings? ONE fix dispatch, one scoped re-review, adjudicate residuals" -> "Final review clean: archive this plan's scratch dir";
    "Final review clean: archive this plan's scratch dir" -> "Use finish-branch";
}
```

Kept as-is: semicolons inside the dot graphs above remain. Dot syntax requires them.

## Setup

The build claim runs in Claim first, before this section.

### Step 0: Git isolation (blocking)

Read `executing-plans` SKILL.md Steps 1.0-1.4 now and execute them in order. That step is the single source of truth for the isolation question. Do not paraphrase its question block. Do not trim its option set. Do not skip it because this skill also has a scratch directory (Step 1 below — different thing).

1. Run the Step 1.1 detection commands (`GIT_DIR` vs `GIT_COMMON`, submodule guard, `BRANCH`, `STATUS`).
2. Apply the Step 1.0 skip table (existing worktree, harness-owned workspace, declared preference, non-interactive run). A non-interactive run takes the default: option 2, a new branch in place.
3. Otherwise ask the Step 1.2 block verbatim and act per Step 1.3 (option 1 via `git-worktrees`, option 2 via `git checkout -b`, option 3 in place). Fill `<branch-name>` from Step 1.2.1 — do not invent your own. Default: option 2, a new branch in place.
4. Run Steps 2-3 of `git-worktrees` (Project Setup and its clean-baseline step) regardless of the option you chose.
5. Emit the Step 1.4 `Isolated: ...` line in transcript before doing anything else.

Gate: do not run `scripts/sdd-workspace`, ledger check, plan read, pre-flight scan, or `task-brief` until the `Isolated:` line exists. One exception runs before it: read the `issue:` field from `00-index.md` frontmatter for Claim first above, and nothing else from the plan. Never start implementation on `main` / `master` / `develop` without explicit consent from your human partner.

### Step 1: Plan scratch dir + ledger

Conversation memory does not survive compaction. Controllers that lost their place have re-dispatched entire completed task sequences. That is the most expensive failure observed. Track progress in a ledger file. Do not rely only on todos.

- A plan is a directory (the directory `ai-path plans` names, then `<plan-name>/`) holding `00-index.md` and one `NN-<task>.md` per task. Each plan owns a scratch dir for SDD artifacts (not a git checkout — see Step 0 for git isolation). At skill start, run this skill's `scripts/sdd-workspace PLAN_DIR`. It prints the plan's scratch-dir path. The path is `ai-path sdd --name <plan-name>`, named after the plan directory. Run it with `uvx --from chewcw-ai-path@latest ai-path` first, or by the bare name if it is already on `PATH`. Install locally (`uv tool install chewcw-ai-path@latest`) only when uvx is missing. Where neither is available, `scripts/sdd-workspace` falls back to `.ai/sdd/` and says so. Pass the plan directory, its index, or any task file — all resolve to the same scratch dir. That directory holds every artifact for THIS plan. It holds the ledger. It holds briefs. It holds reports. It holds review packages. It holds the progress ledger (`progress.md`). Never create `progress.md` in the plan directory. That directory is the sealed artefact. Never read another plan's directory. Never write to another plan's directory. Never add `.ai/` to `.gitignore` — the user decides whether to commit it.
- Check for this plan's ledger at `<scratch-dir>/progress.md`. Read its first line. If the first line names your plan, the ledger belongs to you. Tasks with a `Task <N>: complete` line count as DONE. Do not re-dispatch them. Resume at the first task without that line. A task whose last line names a fix round is mid-loop. Resume the loop at the next round. A ledger whose first line names a different plan belongs to another plan. Leave it in place. Start your own ledger. A stray ledger at the old flat path `$(ai-path sdd)/progress.md` also belongs to another plan. Leave it in place. Start your own ledger.
- Create the ledger with its identity as the first two lines. Line 1 is `# SDD ledger — plan: <plan directory path>`. Line 2 is `Isolation: <worktree path | new branch <name> in place | in place on <branch>>` (copy of Step 0 `Isolated:` line).
- When the plan index names a non-zero `issue:`, Line 3 is ``Claim: #<n> at agent:build, artefact: <path from claim output>``. Copy the path from the claim output. Do not write it from memory. On a resumed run, a ledger with no Line 3 stops the dispatch gate until the claim runs and the line lands.
- The ledger is your recovery map. The commits it names exist in git. They exist even when your context no longer remembers them. After compaction, trust the ledger and `git log`. Do not trust your own recollection.
- `git clean -fdx` destroys the scratch dir. The scratch dir is git-ignored scratch. If that happens, recover from `git log`.
- Snapshot before each dispatch. `cp -a "$(dirname "$(ai-path plans)")" "/tmp/ai-<plan-name>"` copies the parent's `.ai/` before a subagent starts. After the task reports, compare the two and restore anything missing from the snapshot. A deleted plan is then a one-line copy, not a recovery.

Read the plan's index once (`00-index.md`). Note its context and Global Constraints. Create one todo for each task. Do not read task files here. `task-brief` extracts each one for its implementer.

Before you dispatch Task 1, scan the plan's task files once for conflicts. Look for tasks that contradict each other. Look for tasks that contradict the plan's Global Constraints. Look for plan mandates that the review rubric treats as defects. One example is a test that asserts nothing. Another example is verbatim duplication of a logic block.

Then run the plan facts step from `executing-plans`, before the first dispatch. It
re-reads the tag series, the published version, the merge state, and the files and
symbols each task names. Without `executing-plans`, run `git ls-remote --tags origin`
and the registry read yourself. Record one ledger line for it. Amend a mechanical
mismatch in the task brief. Stop on a semantic one, because that is a plan revision.

Present everything you find to your human partner as one batched question. Show each finding beside the plan text that mandates it. Ask which governs. Ask before execution starts. Do not send one interrupt for each discovery mid-plan. If the scan is clean, proceed without comment. The review loop still catches conflicts that emerge from implementation.

## Model Selection

Use the least powerful model that handles each role. This conserves cost. This increases speed.

**Mechanical implementation tasks:** Use a fast, cheap model. These tasks use isolated functions. They have clear specs. They touch 1 to 2 files. Most implementation tasks are mechanical when the plan states them well.

**Integration and judgment tasks:** Use a standard model. These tasks coordinate multiple files. They match patterns. They debug failures.

**Architecture and design tasks:** Use the most capable available model. The final whole-branch review is one of these tasks. Dispatch it on the most capable available model. Do not use the session default.

**Review tasks:** Choose the model for the diff size and complexity and risk. A small mechanical diff does not need the most capable model. A subtle concurrency change needs it. Scoped re-checks of small fix diffs take a cheap-to-mid tier.

**Fix-loop escalation (rounds 4 to 5):** Use a model at least one tier above the implementer that stalled.

**Always state the model explicitly when you dispatch a subagent.** An omitted model inherits your session model. That model is often the most capable and most expensive one. That inheritance silently defeats this section.

**Smoke-test a named model before Task 1.** Dispatch it with the same dispatch shape Task 1 will use. Use the same runner and model. Use a long first prompt built like a real task dispatch. The prompt asks for one read-only tool call. The model must complete that tool call. A plain-text reply does not prove that the model can take a task. Record the model for each task in the ledger. Record any fallback and its reason with the task completion line.

**Turn count beats token price.** Wall-clock cost and context cost scale with subagent turns. The cheapest models routinely take 2 to 3 times the turns on multi-step work. That costs more overall. Use a mid-tier model as the floor for reviewers. Use a mid-tier model as the floor for implementers that work from prose descriptions. When the plan text holds the complete code to write, the work is transcription plus testing. Use the cheapest tier for that implementer. Single-file mechanical fixes also take the cheapest tier.

**Task complexity signals (implementation tasks):**
- The task touches 1 to 2 files with a complete spec. Use the cheap model.
- The task touches multiple files with integration concerns. Use the standard model.
- The task requires design judgment or broad codebase understanding. Use the most capable model.

## The Task Loop

Everything you paste into a dispatch prompt stays in your context for the rest of the session. Everything a subagent returns also stays in your context. The system re-reads this context on every later turn. Send artifacts as files. Do not paste artifact text.

### 1. Dispatch the implementer

Gate: the Step 0 `Isolated:` line must already be in transcript. When the plan index names a non-zero `issue:`, the ledger must also hold the Line 3 claim receipt. Stop with the missing claim named until both facts exist. Then record BASE before you dispatch. Run `git rev-parse HEAD` inside the isolated checkout. Snapshot `.ai` in the same step, so the base commit and the copy travel together. The review package and fix-round diffs need BASE.

- **Task brief:** Before you dispatch an implementer, run this skill's `scripts/task-brief PLAN_DIR N`. It extracts the full task text to a uniquely named file. It prints the path. Keep the brief as the single source of requirements. Your dispatch holds six items. State one line on where this task fits in the project. Name the brief path. Introduce it as "read this first. It is your requirements. Use the exact values verbatim". State interfaces and decisions from earlier tasks that the brief cannot know. Name the ADR path from the plan index Decisions line when the task touches the area an ADR governs. Implementers never create, accept, or edit an ADR. A missing ADR file or a conflict with an Accepted ADR is a blocker to the controller. Invent no decision. State your resolution of any ambiguity you saw in the brief. State the report-file path and the report contract. State the stream-file path and the append-only stream contract. Exact values appear only in the brief. Exact values include numbers and magic strings and signatures and test cases. Never make a subagent read the whole plan.
- **Report file:** Name the implementer's report file after the brief. Brief `…/task-N-brief.md` maps to report `…/task-N-report.md`. Put the report path in the dispatch prompt. The implementer writes the full report there. It returns only status and commits and a one-line test summary and concerns. The implementer writes that file itself, in the scratch dir. Capturing its stdout through a shell redirect (for example `task-N-output.txt`) is dispatch capture, not its report. It does not replace the report file or the stream file.
- **Stream file:** Name it after the brief too. Brief `…/task-N-brief.md` maps to stream `…/task-N-stream.md`. Put the stream path in the dispatch prompt. The implementer appends timestamped one-line progress entries there. It never rewrites the file. It never pastes the stream into its report or final message.
- The same four paths apply when the controller dispatches through an external runner, a task runner, or a background shell. Do not move briefs, reports, streams, or review packages to `/tmp` because the dispatcher changed. Do not drop the report-file or stream-file ask because an external runner returns only stdout text. Put both scratch-dir paths in the dispatch prompt you hand it, and require the implementer to write them before it replies. Use `/tmp` for screenshots and throwaway probes only.
- Name sessions the dispatcher creates `impl-<plan-slug>-t<N>`. The plan slug is the plan directory feature name without its leading timestamp.
- A dispatch prompt describes one task. It does not describe the session history. Do not paste accumulated prior-task summaries into later dispatches. Do not paste text such as "state after Tasks 1 to 3". In one real session, a dispatch reached 42k chars. Pasted history formed 99 percent of those chars. A fresh subagent needs its task. It needs the interfaces it touches. It needs the global constraints. It needs nothing else.
- If an earlier task parked a finding in the area this task touches, include a pointer to that ledger entry in the dispatch.
- Record the implementer's agent identity from the dispatch result. Fix-loop rounds 1 to 3 resume this agent.
- **Code-block file labels:** When the brief reproduces source code from a target-project file, keep the file label. When the implementer report reproduces source code, keep the file label. Put the label on the first line inside the code block. Use the project-relative path when you know it. Otherwise use the available filename. Use valid language-native comment syntax. Generic commands and diagrams and logs and output and documentation examples do not need labels.
- Never dispatch multiple implementation subagents in parallel. Parallel dispatch causes conflicts.

Template: [implementer-prompt.md](implementer-prompt.md)

### 2. Handle the report

Implementer subagents report one of four statuses. Handle each status as follows.

**DONE:** Generate the review package. Run `scripts/review-package PLAN_DIR BASE HEAD` from this skill's directory. It prints the unique file path it wrote. BASE is the commit you recorded before you dispatched the implementer. Never use `HEAD~1`. `HEAD~1` silently drops all but the last commit of a multi-commit task. Then dispatch the task reviewer with the printed path.

**DONE_WITH_CONCERNS:** The implementer completed the work but flagged doubts. Read the concerns before you proceed. If the concerns address correctness or scope, resolve them before review. If the concerns are observations, note them and proceed to review. One example of an observation is "this file is getting large". When a concern needs chronology, read the stream file first. It holds the step-by-step record without the report's bulk.

**NEEDS_CONTEXT:** The implementer needs information you did not provide. Provide the missing context and re-dispatch.

**BLOCKED:** The implementer cannot complete the task. Assess the blocker.
1. If the blocker is a context problem, provide more context. Re-dispatch with the same model.
2. If the task requires more reasoning, re-dispatch with a more capable model.
3. If the task is too large, break it into smaller pieces.
4. If the plan itself is wrong, escalate to the human.

**Never** ignore an escalation. **Never** force the same model to retry without changes. If the implementer states that it is stuck, change something.

If the implementer asks questions, answer clearly and completely. Provide added context if needed. Do not rush the implementer into implementation. Answer before it starts. Answer mid-task.

### 3. Check the task

Per-task checks are task-scoped gates. The broad check happens once at the final whole-branch review. Never skip the task check. Never accept a report that misses a verdict. You need spec compliance AND task quality. Implementer self-check never replaces the task check. You need both.

- Send the reviewer its diff as a file. Run this skill's `scripts/review-package PLAN_DIR BASE HEAD`. Pass the reviewer the file path it prints. Without bash, redirect `git log --oneline` and `git diff --stat` and `git diff -U10` for the range to one uniquely named file. The output never enters your own context. The reviewer sees the commit list and stat summary and full diff with context in one Read call. Use the BASE you recorded before you dispatched the implementer. Never use `HEAD~1`. `HEAD~1` silently truncates multi-commit tasks. Never dispatch a task reviewer without a diff file.
- **Reviewer inputs:** The task reviewer gets three paths. It gets the same brief file. It gets the report file. It gets the review package. It also gets the global constraints that bind the task.
- The global-constraints block you send the reviewer is its attention lens. Copy the binding requirements verbatim from the plan's Global Constraints section or the spec. Include exact values and exact formats. Include the stated relationships between components. One example is "same layout as X". Another example is "matches Y". The reviewer template already holds the process rules. Those rules include YAGNI and test hygiene and check method. The constraints block holds what THIS project spec demands.
- A code block that shows source code from a target-project file must identify that file on its first line inside the code block. Treat a missing project-relative path or known filename as a finding. The task-level `Files:` list does not replace the in-block label. Generic commands and diagrams and logs and output and documentation examples are exempt.
- Do not add open-ended directives without a concrete, task-specific reason. One example is "check all uses". Another example is "run race tests if useful".
- Do not ask a reviewer to re-run tests that the implementer already ran on the same code. The implementer's report holds the test evidence.
- Do not pre-judge findings for the reviewer. Never instruct a reviewer to ignore a specific issue. Never instruct a reviewer to not flag a specific issue. If you think a finding is a false positive, let the reviewer raise it. Adjudicate it in the check loop. If the prompt you write holds "do not flag", stop. If it holds "don't treat X as a defect", stop. If it holds "at most Minor", stop. If it holds "the plan chose", stop. You pre-judge, usually to spare yourself a check loop.
- The task reviewer may report "⚠️ Cannot check from diff" items. These are requirements that live in unchanged code or span tasks. These items do not block the rest of the check. You must resolve each one yourself before you mark the task complete. You hold the plan and cross-task context. The reviewer lacks that context. If you check an item and find a real gap, treat it as a failed spec check. It enters the fix loop with the other findings.

Template: [task-reviewer-prompt.md](task-reviewer-prompt.md)

### 4. The fix loop

The loop starts when the check reports spec ❌. It starts when the check reports any Critical or Important finding. It starts when you check a ⚠️ item and find a real gap.

Before the loop starts, two routes leave it immediately.

- Record Minor findings in the progress ledger as you go. Use the form `Task <N>: minor (deferred): <one-liner>`. Point the final whole-branch check at that list. The final check triages which minors need a fix before merge. A roll-up that nobody reads is a silent discard. Minor findings never enter the loop.
- A finding labeled plan-mandated leaves the loop. Any finding that conflicts with what the plan text requires also leaves the loop. The human decides, like any plan contradiction. Present the finding and the plan text. Ask which governs. Do not dismiss the finding because the plan mandates it. Do not dispatch a fix that contradicts the plan without asking.

Default: the plan wins. Record the finding in the progress ledger and continue.

Everything else enters the loop. One fix round is one fix dispatch plus one scoped re-check. Five rounds maximum for each task.

**Rounds 1 to 3 — resume the original implementer.** Send it the open findings verbatim. Its context is intact. It knows the task and the code and its own choices. If your harness cannot send another message to a live subagent, dispatch a fresh implementer. Include the brief path and the report-file path and the stream-file path and the findings. The report file is the persistent memory either way. The implementer appends fix-round entries to the same stream file.

**Rounds 4 to 5 — dispatch a fresh implementer on a more capable model** (see Model Selection). Include the brief path and the report-file path and the stream-file path and the open findings. Include this framing: "A prior implementer attempted this task [N] times. You own it now. Read the report file for what the prior implementer tried. Read the stream file for the chronology." A loop that survives three resumes usually means the implementer cannot see its own problem. Fresh eyes plus a capability increase fix that in one move.

**Every round, either way:** The implementer fixes the code. It re-runs the tests that cover the amended code. It appends its fix report to the same report file. It appends a fix-round entry to the same stream file. It returns the short contract. Before you re-dispatch the reviewer, check the fix report. It must hold the covering tests and the command run and the output. Dispatch the re-check only when all three are present. Name the covering test files in the fix message. A one-line fix does not need the whole suite.

**The re-check has a limited scope.** Run `scripts/review-package PLAN_DIR FIX_BASE HEAD`. FIX_BASE is the head the previous check saw. Dispatch [re-review-prompt.md](re-review-prompt.md) with the findings list and the brief and the report file and the printed diff path. The re-reviewer verdicts each finding as ADDRESSED or NOT ADDRESSED. It flags new breakage in the fix diff only. New Critical or Important breakage in the fix diff joins the open findings list. Out-of-scope observations go to the ledger as deferred minors. They never extend the loop.

**After each round,** append to the ledger. Use the form `Task <N>: fix round <R>/5 (<X> addressed, <Y> open — <finding one-liners>. commits <a7>..<b7>)`.

Never fix findings yourself in the controller session. Your context stays clean for coordination. Controller fixes skip review.

**The breaker.** When round 5 re-check still leaves findings open, stop dispatching. Adjudicate each open finding yourself. You hold the plan and the cross-task context. The reviewer lacks that context.

- **The reviewer is wrong, or the point is contestable:** Park it. Use the form `Task <N>: parked — <finding> — ruling: <why the code stands>`. The final check sees both sides.
- **Real, but nothing downstream uses it:** Park it the same way. State in the ruling that it is real and deferred.
- **Real and load-bearing:** A later task uses it. Or it reveals a plan defect. STOP. Append `Task <N>: BLOCKED — <reason>`. Report to your human partner with the finding and the plan text it collides with and the fix history. Parking a structural failure lets every dependent task use it. The final check cannot fix it either.

Adjudicate only at the cap. Adjudication before the cap ends a loop early. That is pre-judging with a different name. Every adjudication is a ledger entry. A silent discard is forbidden.

### 5. Complete the task

When the check returns clean, close the task. When every open finding has a parked ruling at the cap, close the task. Append the completion line to the ledger in the same message as your other bookkeeping.

- `Task <N>: complete (commits <base7>..<head7>, review clean)`
- `Task <N>: complete (commits <base7>..<head7>, <K> parked)` after a tripped breaker

Append the stream path only when you need it for recovery. The stream file is named `task-<N>-stream.md` in the plan scratch dir.

Then mark the todo complete and move on. Never move to the next task while open Critical or Important issues remain. Close them by fix. Or park them with a ruling at the cap.

## Final Check

The final whole-branch check also gets a package. Run `scripts/review-package PLAN_DIR MERGE_BASE HEAD`. MERGE_BASE is the commit the branch started from. One example is `git merge-base main HEAD`. Include the printed path in the final check dispatch. The final reviewer then reads one file. It does not re-derive the branch diff with git commands. Dispatch on the most capable available model (see Model Selection). Use the `code-review` skill for the final whole-branch check. If that skill is not installed, review the diff package against the plan index yourself with the same payload. The payload is the diff package, the plan index with Global Constraints as conventions, and the ledger's deferred-minor and parked lines as the deferred list. Point it at the ledger deferred-minor and parked lines. It triages which need a fix before merge.

If the final whole-branch check returns findings, dispatch ONE fix subagent with the complete findings list. Do not dispatch one fixer for each finding. Each fixer rebuilds context and re-runs suites. In one real session, the final-check fix wave cost more than all its tasks combined. Then run exactly one scoped re-check of the fix wave. Run `scripts/review-package PLAN_DIR FIX_BASE HEAD` over the fix range. Use [re-review-prompt.md](re-review-prompt.md). Adjudicate any residual findings as in the task loop breaker. Park with rulings. Or stop on load-bearing ones. There is no second fix wave. Residual load-bearing findings go to your human partner when finish-branch presents the options.

## Finish

When the final whole-branch check is clean and you merged its fixes, run the `verify-completion` skill on the tree once. It runs the full suite, re-checks the plan Deliverables, and puts the evidence block in the transcript. If that skill is not installed, run the full suite and re-check every Deliverable manually with the same evidence block. Then archive this plan's scratch dir instead of deleting it. Run `scripts/sdd-workspace --archive PLAN_DIR`. It moves the dir beside the live ones and prints the new path. A plan name that starts with `YYYY-MM-DD-` keeps its name. Other plan names get the current date in front. The ledger, the briefs and the review packages are the evidence for what this branch did. `rm -rf` throws that away. With `ai-path` installed, the scratch dir is the main checkout's. So `rm -rf` reaches into the parent. Sibling directories under `ai-path sdd` belong to other plans. Leave them alone.

- Announce: "I'm using the finish-branch skill to complete this work."
- **REQUIRED SUB-SKILL:** Use finish-branch (if it is not installed, check tests, present the merge/PR options, and clean up manually)

## Common Rationalizations

| Excuse | Reality |
|--------|---------|
| "Close enough on spec compliance" | Reviewer found spec gaps. The task is not done. Fix the gaps or reach the cap and adjudicate. Those are the only exits. |
| "I will fix it myself, dispatching is overhead" | Controller fixes pollute your context and skip review. Resume the implementer. |
| "One more round converges" | Past the cap, rounds do not converge. The failure is structural. Adjudicate and route. |
| "The reviewer finds something new anyway" | Scoped re-checks check fixes. They do not wander. New findings on untouched code go to the ledger. They do not enter the loop. |
| "This finding is wrong, I will drop it" | You adjudicate only at the cap. Every ruling is a ledger entry. Silent discards are forbidden. |
| "The fix was small, skip the re-check" | Unchecked fixes cause regressions. Every round ends with a scoped re-check. |
| "Reviews slow the loop" | The loop without checks is raw churn without direction. Checks are the loop brakes and steering. |
| "Ledger bookkeeping is overhead" | The ledger survives compaction. Controllers without one have re-dispatched entire completed task sequences. |
| "Isolation is delegated to executing-plans, so I can skip it" | Delegation means execute Steps 1.0-1.4 verbatim in order. No `Isolated:` line, no Task 1 dispatch. |
| "sdd-workspace resolved, so workspace is settled" | `sdd-workspace` only resolves the `ai-path sdd` scratch dir. Git isolation (worktree / branch / in-place) is Step 0 and comes first. |
| "The scratch dir is scratch, so `rm -rf` is fine" | It holds the ledger and the review packages, which are this branch's evidence. `--archive` keeps them for the cost of one move. |
| "The user named the dispatch tool and models (`hc`/`pi`), so SDD setup is replaced" | The override replaces only what it names. Claim, scratch dir, brief/report/stream files, and ledger still apply. An external runner gets the same dispatch contract, with its paths filled in. |
| "Captured the implementer's output by redirect, so no report file is needed" | A redirect captures stdout. The report file is the implementer's own test evidence. The stream file is its step chronology. The implementer writes both in the scratch dir. |

## Example Workflow

```
You: I use Subagent-Driven Development to execute this plan.

[Claim first: read issue: from 00-index.md, claim at agent:build when non-zero, compare printed artefact]
[Setup Step 0: ask isolation question verbatim, act on answer, emit Isolated: line]
[Read plan directory once: the directory `ai-path plans` names, 2026-11-09-auth-refresh/00-index.md]
[Resolve scratch dir: scripts/sdd-workspace <plans-dir>/2026-11-09-auth-refresh — no ledger inside, fresh start, write Isolation: line 2]
[Create todos for all tasks]

Task 1: Hook installation script

[Run task-brief for Task 1. Dispatch implementer with brief plus report paths plus context]

Implementer: "Before I start - must the hook install at user or system level?"

You: "User level (~/.config/ccw-superpowers/hooks/)"

Implementer: [Later]
  - Implemented install-hook command
  - Added tests, 5/5 passing
  - Self-check: Found missed --force flag, added it
  - Committed

[Run review-package PLAN_DIR BASE HEAD. Dispatch task reviewer with the printed path]
Task reviewer: Spec ✅ - all requirements met, nothing extra.
  Strengths: Good test coverage, clean. Issues: None. Task quality: Approved.

[Ledger: Task 1: complete (commits a1b2c3d..d4e5f6a, review clean)]

Task 2: Recovery modes

[Run task-brief for Task 2. Dispatch implementer with brief plus report paths plus context]

Implementer: [No questions]
  - Added check and repair modes
  - 8/8 tests passing
  - Committed

[Run review-package PLAN_DIR BASE HEAD. Dispatch task reviewer with the printed path]
Task reviewer: Spec ❌:
  - Missing: Progress reporting (spec states "report every 100 items")
  Issues (Important): Magic number (100)

[Fix round 1: resume the implementer with both findings]
Implementer: Added progress reporting, extracted PROGRESS_INTERVAL constant.
  Re-ran test/recovery.test.js — 10/10 passing. Fix report appended.

[Run review-package PLAN_DIR FIX_BASE HEAD. Dispatch scoped re-check]
Re-reviewer: Missing progress reporting — ADDRESSED (src/recovery.js:41).
  Magic number — ADDRESSED (src/recovery.js:7). New breakage: none.
  Verdict: all findings addressed.

[Ledger: Task 2: fix round 1/5 (2 addressed, 0 open. commits d4e5f6a..b7c8d9e)]
[Ledger: Task 2: complete (commits d4e5f6a..b7c8d9e, review clean)]

...

[After all tasks]
[Run review-package PLAN_DIR MERGE_BASE HEAD. Dispatch final code-reviewer, most capable model]
Final reviewer: All requirements met. Deferred minors triaged: none block merge.

[Archive this plan's scratch dir — sdd-workspace --archive]

I'm using the finish-branch skill to complete this work.
```

## Next skill

Run these in order at the end of the plan:

1. `code-review` - for the final whole-branch check. Pass the diff package path and the plan index.
2. If that check is clean and its fixes are merged: `verify-completion` - pass the current tree once.
3. `finish-branch` - announce it, then follow it to complete the work.
