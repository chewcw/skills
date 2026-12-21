# Surfaces, and the cheapest honest capture for each

`SKILL.md` holds the workflow. This file holds the table: one row per surface, the cheapest
capture that shows the change honestly, the richer capture when the cheap one is not enough, and
what to write when no recorder is available.

Every tool named here is optional. The text floor in the third column works on any machine, and
the run continues when a tool is missing.

## The table

| Surface | Cheapest honest capture | Richer, when the point is motion | When no recorder exists |
|---|---|---|---|
| Web UI | one full-page screenshot of the changed state | a ten-second loop of the interaction, trimmed to the moment | the rendered HTML, or the JSON the page fetches, quoted |
| Terminal, CLI | `script -qec "<command>" capture.txt` — writes a transcript with no screen needed | `asciinema rec capture.cast`, then `agg capture.cast capture.gif` | the command, its full stdout and stderr, quoted verbatim in a fenced block |
| TUI | the terminal transcript, which preserves the frames in order | `asciinema rec` of the one interaction | a hand-written description of the before and after frames, plus the keys pressed |
| Native window, X11 | `xdotool search --name "<title>" getwindowgeometry` then `import -window <id> shot.png` | `ffmpeg -f x11grab -video_size <WxH> -i :0.0+<X>,<Y> -t 10 clip.mp4` | the window geometry before and after, quoted, since a moved control is a geometry change |
| Native window, Wayland | `grim shot.png` for the whole output, cropped to the window | `wf-recorder -g "<X>,<Y> <W>x<H>" -f clip.mp4 -d 10` | the toolkit's own dump, or the geometry numbers. Say the recorder was unavailable |
| Mobile device or emulator | `adb exec-out screencap -p > shot.png` | `adb shell screenrecord --time-limit 10 clip.mp4` | the screen's view hierarchy: `adb shell uiautomator dump` and quote the changed node |
| Service and API | `curl -s <url> > body.json`, then quote the changed field | a request and its response, in order, as two fenced blocks | the response body, quoted. An API already produces text |
| Library and tooling | the call, its return value, and the assertion that changed, as text | not applicable — a library has no motion | this row *is* text. There is nothing to fall back from |
| Data pipeline | the row count or the aggregate before and after, as text | the same query against both branches, side by side | this row *is* text |
| Build and performance | the two numbers, timed, as text: `time <command>` on each branch | a repeated run, three times, with the spread | this row *is* text |
| Nothing visible | one line saying so | not applicable | not applicable — this is the absence record |

## Before and after

When the base branch produced a different observable result, capture both and present them
adjacent. Two worktrees are the cheap way:

```bash
git worktree add /tmp/before "$(git merge-base HEAD origin/main)"
```

Name both paths in `summary.md`. A one-sided capture is fine when the base branch had nothing to
show, and the summary says which side is missing and why. The summary lines are Medium:, Surface:, Checked:, Not checked:, and Run:.

## Command shapes worth getting right

**Terminal, the one that always works.** `script` is in util-linux, so it is on nearly every
Linux and macOS machine:

```bash
script -qec "uvx --from chewcw-work-queue@latest work-queue list --stage agent:build" capture.txt
```

`-q` drops its own banner, `-e` returns the command's exit status, `-c` is the command. The
transcript keeps carriage returns, so a progress bar reads correctly in a fenced block.

**Browser, the most common.** Use `agent-browser` when it is installed:

```bash
agent-browser open "http://localhost:8000/the-page" \
  && agent-browser screenshot --full-page shot.png
```

When `agent-browser` is not installed, the fallback is to quote the served HTML and the JSON the
page fetches, and say in `summary.md` that the visual half was not captured. Do not install a
browser stack to make one screenshot.

**Clip to MP4.** A WebM does not play inline in a forge description, so a clip becomes H.264:

```bash
ffmpeg -i clip.webm -vf "scale=trunc(iw/2)*2:trunc(ih/2)*2" -c:v libx264 -pix_fmt yuv420p -t 10 clip.mp4
```

`-t 10` keeps it to ten seconds. Trim to the moment instead of keeping the setup: `-ss 00:00:03
-to 00:00:08` selects five seconds from the middle.

**Downscale for the reader, keep the original.**

```bash
ffmpeg -i shot.png -vf "scale=1280:-1" shot-display.png
```

## Degradation, stated the same way every time

When a tool is missing, `summary.md` carries one line in this shape:

```markdown
Not captured: the recorded interaction — `ffmpeg` is not installed, so the still image and the transcript stand in.
```

Three rules:

- The tool's name appears in the line, so the reader knows what to install if they want more.
- What was lost is named, not just what was run.
- The run exits 0. A missing recorder never blocks a pull request.

## The media budget

| Medium | Limit | Why |
|---|---|---|
| video | 10 MB free plan, 100 MB paid | the forge rejects the comment above it |
| image, transcript, anything else | 25 MB | the same per-file cap |

A still image beats a clip. A ten-second loop beats a minute. A clip beats a long clip. Check the
size before finishing:

```bash
du -h "$(uvx --from chewcw-ai-path@latest ai-path evidence)"/*/ | sort -h | tail -5
```

When a file is over the cap, report its size in `summary.md`, write a downscaled copy, and let
`ship` fall back to a link rather than an inline render.
