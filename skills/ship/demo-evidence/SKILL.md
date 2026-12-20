---
name: demo-evidence
description: Capture what a change looks like when it runs, on whichever surface it lives. Hand the pull request a short summary plus the media. Use it when an agent finishes a change and a reviewer would otherwise read a large diff to believe it works. Use it when a change is visual, so the diff shows a renamed class rather than the moved button. Use it when the user says "show me it working", "record a demo", "prove this runs", or "add evidence to the PR". Not for visual regression testing. Not for a committed screenshot. Not for a run with no visible surface, where the run records its absence in one line.
compatibility: Requires ai-path and artefact and skill-msg on PATH or via uvx. Run with uvx --from chewcw-ai-path@latest ai-path && uvx --from chewcw-artefact@latest artefact && uvx --from chewcw-skill-msg@latest skill-msg
---

# Demo Evidence

Message blocks use `skill-msg render <type>` (`render <type> --help` gives values). Use `uvx --from chewcw-skill-msg@latest skill-msg` if missing. If neither `skill-msg` nor `uvx` is available, say once that you fell back and print the same block by hand.

## Defaults

Every question here names one default, marked `[default]` on one option.
Silence takes it. So does a run with no human present.
Say which default you took, and why, in one line.
A gate that decides whether work proceeds defaults to no.
A default never publishes, deletes, tags, merges, or rewrites shared history.

**Announce at start:** "I'm using the demo-evidence skill to capture this change running."

A reviewer of a large or visual diff cannot tell whether the thing runs. One recording fixes
that. The trick is not the recording. It is choosing the surface before choosing the tool: a
browser recorder cannot show a CLI that now prints a URL, and shipping one that pretends
otherwise fails exactly where the diff is least readable.

## When to use

- A change is finished and someone would have to read a diff to believe it works.
- The change is visual: layout, styling, a moved control, a rendered report.
- The change is a behaviour: a command's output, an endpoint's new field, a pipeline's row count.
- The user says "show me it working", "record a demo", or "add evidence to the PR".

## When not to use

- **A visual regression check.** This records one run for a human. It compares nothing.
- **A committed screenshot.** Every bundle stays outside git.
- **A run with no visible surface.** Do not skip the skill: run it, and its first answer is
  "nothing visible", which the bundle records in one line. A missing record is not the same as a
  record of absence.
- **Evidence that gates a merge.** Nothing here gates anything.

## The one rule

**Ask which surface. Never guess.** A diff-to-surface map needs a per-repository feature map
that most repositories do not have, and a wrong guess costs a wasted capture and a noisy pull
request on changes that only touch a migration.

Ask once per run, in one line, with your best guess attached and the command you are about to
run:

Render the question with `skill-msg render demo-evidence-surface`, passing `surface` and `command`.

The surfaces, and the capture method for each, are in `references/surfaces.md`. Read it before
asking. Repeating the answer back with the command attached is the whole safety net: a wrong
surface costs one line of correction, not a wasted session.

Default: take the guessed surface shown above and run the capture. Silence takes it.

**Running the tools.** This skill shows the bare name (`ai-path …`). Run each command
with the uvx prefix — `uvx --from chewcw-ai-path@latest ai-path …` — unless the name is
already on PATH. No local install is needed first.

## Steps

### 1. Check whether there is anything to show

Read the diff. Ask one question: does this change produce a different observable result? A
refactor, a dependency bump, or a migration may not. If nothing is observable, write the bundle
in five lines saying so and stop. That is a finished run, not a skipped one.

### 2. Ask the surface

One question, with your guess and the command. Wait for the answer. Never infer it from the file
extensions in the diff.

### 3. Capture

Use the method `references/surfaces.md` names for that surface. Two rules that override the
table:

- **Text is the floor.** Every surface can be written down. A missing recorder produces a line in
  the bundle naming what was absent and what was lost, and the run continues.
- **A failed capture is reported, never fatal.** It does not stop the commit, the push, or the
  pull request.

**Before and after, when the change has a before.** If the base branch produced a different
observable result, capture both sides and present them adjacent. Name the two worktrees you used
in the summary. A one-sided capture is fine when the base branch had nothing to show, and the
summary says so in one line.

**The example is not the subject.** Run the application's own entry point against a throwaway
working tree. Do not build a demo script that exists only to look good.

### 4. Write the bundle

One directory per run, under the directory `ai-path evidence` prints:

```bash
ai-path evidence --name "$(date +%F)-$(date +%H%M%S)-<slug>"
```

Inside it, four things and no more:

| File | Holds |
|---|---|
| `summary.md` | the entry point: what was checked, what was not, the surface, the medium, the commands |
| `manifest.json` | `branch`, `base`, `head`, `surface`, `medium`, `tool`, `files` |
| the media | one or more files, or none |
| `replay.sh` | the command sequence, so a human reproduces the demo where no recorder exists |

`manifest.json` is the machine-readable half, and `ship` matches on it. Keep the key names
exactly as written above.

`summary.md` opens with the medium name on its own line, so a bundle of text files is legible
alone. Then five lines or fewer:

Render the summary skeleton with `artefact format --kind evidence-summary --target file`. Fill the five labeled lines. Keep the bundle to the same four things.

Fallback lines, for a run with no tool: Medium, Surface, Checked, Not checked, Run.

### 5. Respect the budget

The forge caps a video at ten megabytes on a free plan and one hundred on a paid plan, and any
other file at twenty-five. A WebM does not play inline in a description.

- Prefer a still image. Then a short loop. Then a clip, only when motion is the point.
- Convert a clip to H.264 in an MP4 container.
- Shorten and speed up a clip rather than ship it long. A raw multi-minute recording is never the
  answer: a reviewer skips it, which defeats the purpose.
- Keep the full-size original in the bundle. Write a downscaled copy for the reader.
- A file over budget is reported with its size, and the run falls back to a link or a still.

Check the size before you finish:

```bash
du -h "$(ai-path evidence)"/*/ | sort -h | tail -5
```

### 6. Report

Run `replay.sh` once first. It must exit 0 and rewrite the captures. Fix the script, not the captures, when it fails. Three lines and stop. The bundle path, the medium, and what was not captured:

Render the report with `skill-msg render demo-evidence-report`, passing `bundle_path`, `medium`, and `not_captured`.

Do not commit anything. Do not add the bundle to `.gitignore`. The artefact tree is already
ignored by the `ai-path` convention. Say once that `ship` will attach it, and name the skill only
if it is installed.

## Failure cases

- **Neither `ai-path` nor `uvx` is available.** Use `.ai/evidence/` and say once that you fell back. If
  `.ai/` is not ignored in this repository, say that too and stop: media in git is the one thing
  this skill exists to prevent.
- **The answer names a surface the table does not have.** Treat it as the nearest row and say
  which one you chose. Do not invent a method.
- **The recorder is missing.** Write the text half, name the missing tool in `summary.md`, and
  finish. Exit 0. A machine without `ffmpeg` still produces evidence.
- **The capture shows a crash.** Keep it. A crash on camera is the most useful evidence there is.
  Say in the summary that the run failed and quote the error.
- **The forge rejects the upload.** That is `ship`'s problem, not this skill's. Say the bundle
  path and let `ship` fall back to a link.

## Red flags

- A surface inferred from the diff instead of asked.
- A bundle written anywhere but the kind's directory.
- Media committed, or a bundle copied into the branch.
- A multi-minute recording with no trim.
- A `summary.md` that lists what was checked and omits what was not.
- A capture that shows a hand-built demo program rather than the application's entry point.
- A run that reports success when the recorder was missing and the summary does not say so.
- Evidence used to gate a merge.

## Next skill

- If a pull request or ship step follows: `ship` - pass the bundle path. It matches the bundle on `manifest.json` and attaches it.
