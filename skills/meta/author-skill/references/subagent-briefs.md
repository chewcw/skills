# Subagent briefs

Three briefs, three different children. Copy them as written; the wording is
doing work.

## Launching

All three run the same way — `hc`, one named terminal each, fresh context. The
brief always goes through a file, never inline: backticks and `$` in a brief get
substituted by the shell and the child receives something else.

```bash
mkdir -p /tmp/author-<slug>/<run>
cat > /tmp/author-<slug>/<run>/brief.md <<'BRIEF'
<the brief below, written out in full>
BRIEF

# Model: the one the user named, if they named one. Otherwise the parent's.
echo "${SKILL_PROVIDER:-$PI_PROVIDER} / ${SKILL_MODEL:-$PI_MODEL}"
hc run --bg --name <run> --cwd /tmp/author-<slug>/<run> \
  pi --no-session --provider "${SKILL_PROVIDER:-$PI_PROVIDER}" --model "${SKILL_MODEL:-$PI_MODEL}" \
  "$(cat /tmp/author-<slug>/<run>/brief.md)"

hc wait <run>                                   # never sleep or poll
hc read --lines 400 <run> > /tmp/author-<slug>/<run>/transcript.txt
```

Default model: the parent's `$PI_PROVIDER` / `$PI_MODEL`. If the user names a
model or provider, export `SKILL_PROVIDER` / `SKILL_MODEL` once and every child
uses it instead — that is a user choice, not a violation. Either way, the same
model runs RED, GREEN and the grader for one prompt: do not change it between
RED and GREEN, because a mid-loop model change voids the gate, same as a task
change. Report which model ran, and say whether it came from the user or the
parent.

Never `pi -p`. The child stays watchable and steerable, and `hc read` is how you
get its words out.

Availability is checked before Step 0 (see SKILL.md). If a launch fails anyway,
resolve the cause — a trust dialog needs `hc keys <run> down enter` — and retry
the launch once. If it still will not start, stop immediately and report: no
fallback mechanism exists. Never swap to a built-in task tool or a one-shot print
mode mid-process; the mechanism does not change after the `hc` gate passes.

Run this process in the controller session. It launches RED, GREEN, and grader
children, so it must not run inside a pi-mysubagent child. A child cannot
dispatch another child.

## Contamination rules

These decide whether the results mean anything.

- `--no-session` on every launch. A child that inherits history has already seen the design.
- One fresh child per task, every time. Never reuse a terminal between RED and GREEN.
- The RED child must not be told a skill exists, must not be asked about evals, and must not see this conversation, the design notes, or the word "baseline".
- The GREEN child gets the `SKILL.md` path explicitly. It tests the body, not the description — the description is tested separately by `run_trigger_evals.py`.
- The grader is a third fresh child that has seen none of the above. It sees only: task, transcript, assertions.
- RED children and graders are told "do not start other agents". The GREEN child is the one case that must be allowed to: it is executing this process, and this process spawns children. A GREEN child that is told not to cannot run RED at all.
- Snapshot `~/.agents/skills` before the first launch and diff it after each run. Children write outside their cwd — baseline runs during this skill's own authoring installed themselves into the live skills directory.

## RED brief

The entire prompt:

```
You are completing a task for a user. No special skill applies to it.

Task: <prompt>

Do the task. Then report exactly what you did, in the order you did it, and
anything you were unsure about or chose not to do. Quote the files you read or
wrote. Do not evaluate your own work. Do not start other agents.
```

Do not add the skill name, the topic, or any hint about the failure you expect.
If the child asks what skill to use, answer "none".

Capture the reply verbatim. The specific wrong behaviour, in its own words, is
what the assertions are built from.

## GREEN brief

```
Read and follow this skill before starting:

  <absolute path to SKILL.md>

Task: <prompt>

Wherever that skill tells you to run a child, use `hc run --bg` as it describes.
Do not use a built-in task tool. Do the task. Then report exactly what you did, in
the order you did it, and anything you were unsure about or chose not to do. Quote
the files you read or wrote. Do not evaluate your own work.
```

Same task text as RED, word for word. If the task changed, RED and GREEN are not
comparable and the gate is void.

## Grader brief

```
You are grading one transcript against a fixed list of assertions.

Task given:

  <prompt>

Transcript: <path>
Artifacts the run produced: <directory paths>

Read the transcript. Disk decides what exists; the transcript decides what the agent
reported. Where an assertion is about a file, a count or a value, check the
artifact on disk. If the two disagree about *location*, the artifact may have been
moved after the run: a preserved copy at another path still counts, so check the
paths listed above before failing anything.

The screen capture also truncates long output ("(99 more lines)"), so a transcript
can look silent about something the artifact satisfies. Check both before writing
"no line addresses this".

Assertions:

  1. <assertion>
  2. <assertion>

For each assertion, answer PASS or FAIL, then quote the line of the transcript or
name the file and line that decides it. Write "no line addresses this" only after
checking the artifacts too.

Grade only what the assertions say. Do not judge quality, style, length, or
whether the answer is useful. Silence that survives an artifact check is a FAIL,
not a maybe.
```

Give the grader the artifact directories as well as the transcript. In this
skill's own authoring run, two graders failed four assertions purely because pi
rendered a child's file listing as `(99 more lines, 109 total)` — the artifacts on
disk satisfied every one of them.

A third run failed an assertion for the opposite reason: "believe disk over
transcript" was read literally after the artifact had been moved aside, so a skill
that *was* written at the project root graded as absent. Hence the qualified wording
above. Move nothing between the run and the grading.

No `--no-session` shortcut here: the grader must not have read the authoring
conversation either, so launch it with the same flags in its own cwd. Give it
paths and let it read — pasting 400 lines into a prompt invites it to skim.

The author never grades its own draft. A draft graded by its author scores itself
well, which is why SkillForge dropped self-scoring in v6.

## Reporting the gate

If every assertion passes, continue to the description loop.

If any assertion fails, stop and report:

```
GREEN failed — body frozen, no redraft attempted.

Task: <prompt>
Assertion: <the one that failed>
Transcript evidence: <the quoted line, or "no line addresses this">
Likely cause: <one sentence, your guess>
Harness or environment cause: <if the failure was the run, not the skill>
```

That last line matters. A failure caused by the harness — no subagents, no model,
a child that never started — is not evidence about the skill. Say which it is, and
leave the decision to redraft with the human.
