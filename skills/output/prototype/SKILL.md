---
name: prototype
description: Build or adjust a clickable HTML prototype of a UI screen or flow. Use when the user asks for a clickable prototype, a click-through, or a demo of a flow as one html file, or says to follow a brand or style guide for the look; and when they ask to change an existing prototype's accent colour, shade, button shape, transparency, spacing or type, to tweak those values themselves from the command line, to insert a step in a prototype flow, or to fill an empty sidebar or nav. Not for side-by-side design options awaiting approval (design-mockups), production frontend code, or diagrams.
---

# Prototype

## Defaults

Every question names one default, marked `[default]` on one option.
Silence takes it. So does a run with no human present.
Say which default you took, and why, in one line.
A gate that decides whether work proceeds defaults to no.
A default never publishes, deletes, tags, merges, or rewrites shared history.

A prototype is a clickable HTML file a person can open and walk through. It is not production code, and not a design-options review — that is `design-mockups`.

Six rules:

1. **Never build from an unanswered request.** Ask first. An invented vendor name, an invented approval rule, an invented flow step are failures, even when they look good.
2. **The design direction is the spec.** If the request names a brand guide, a style guide, or tokens, every colour, radius, and spacing value comes from it. Values you invent are review findings waiting to happen.
3. **One token block, no stray literals.** Every adjustable value lives in one marked block, named and labelled, so the user can retune it later without you.
4. **Ship the tuning tool with the prototype**, every time. The user will want a deeper accent or squarer buttons, and they want to do it themselves.
5. **The screen carries product copy, not notes about the build.** No "this is a prototype", no sample-data banner, no instruction to the reviewer, no markdown pasted as text, no TODO. Those are notes for the user, and they belong in `BRIEF.md` and the handoff line, not on the page. `tune.py copy` is the check.
6. **Evidence lives beside the prototype, at handoff only.** Final screenshots go in an `evidence/` folder beside the html file. No screenshots on every tune change.

## Step 1 — Interview

Ask before writing anything. Ask in one message, numbered, and keep it to what the build cannot proceed without:

- **Who opens it and what they must decide.** Not "the finance team" — what they are looking at it for.
- **The real content.** Vendor names, amounts, statuses, labels. If the user cannot supply them, ask whether to use clearly-marked sample data and say so in the file.
- **The rules behind the flow.** What makes something appear in the queue, who can approve, what happens after. These are the rules people invent wrongly.
- **The design direction**, if it was not given: a brand guide, an existing app to match, or "pick something calm".
- **Scope.** Which screens, and what is explicitly out. Confirm the count.

Stop and wait. Do not draft while waiting.

Default: judged — sample data when content is missing, and a calm design when no direction is given.
Every invented item is listed as an assumption in the report.
Marked sample data never presents as real content.

**The questions come first, on their own, before any prototype file exists.** Write the numbered list and nothing else. Every path below goes through that list — a run with nobody listening writes the questions first, then answers them itself:

- The user answers → build what they described.
- No answer can arrive, or the user says "just use your judgement" → answer each question yourself under `Assumed:` in `BRIEF.md`, then build on those answers.

Skipping the list is the one failure this skill exists to prevent: a build with no questions is a build full of invented content.

## Step 2 — Brief

Write `BRIEF.md` beside the prototype before the build, and update it on every later change. A task that adjusts an existing prototype writes one: update it if it is there, create it if it is not.

```
# Brief
Screens: queue → detail → confirmation      (3, fixed)
Opens in: finance ops, deciding what to release for payment
User: <what they must decide, in their words>
Content: sample data supplied by user | clearly-marked sample data
Flow rules: <the answers from the interview>
Direction: brand.md | existing app | "calm, utilitarian"
Out of scope: <named>
```

`Assumed:` lists every value you invented that the user or the direction did not supply — colours, radii, sizes, breakpoints, copy, counters, flow rules — one entry each. An invented value recorded as fact is the failure this file prevents, and the prototype file cannot tell you which is which afterwards.

Every later change updates this file. It is the only record of the decisions, so nothing lives only in the chat.

## Step 3 — Build

**Shape: exactly two files.** `<name>.html` and `<name>.css`, side by side. The HTML holds the markup, one `<link rel="stylesheet" href="<name>.css">`, and the JavaScript inline in one `<script>`. The CSS file holds every rule and the token block. No third file: no `data.js`, no `views.js`, no `ui.js`, no assets folder. No build step, no framework, no network request. The user opens the HTML file.

**Scope is fixed.** Deliver exactly the screens in the brief. A control ships only if a named flow step needs it. These never ship unasked, however natural they look: search, filters, sort, reset-demo, settings, extra nav, an extra screen, an invented flow step. When you believe one is missing, say so in one line at the end and let the user ask for it.

**Design direction.** When a brand guide is given, take its palette, type, radius, and spacing scale verbatim, and stay on its scale for padding, gap, margin, and radius. No optical 3px/9px/10px values. No exception for small parts: a badge, chip, tooltip or status pill uses the same scale and the same radii as everything else. When no direction is given, use one accent, neutral greys, a system font stack.

**Content.** Real-shaped names, amounts, dates, and statuses. Never lorem ipsum, never "John Doe", never "Example Corp", never a rule you invented presented as fact.

**Every link resolves.** Every nav item, tab, and button opens a screen or state that renders. A nav item that goes nowhere is worse than no nav item.

**Tokens.** All adjustable values go in one marked block at the top of the `.css` file, with a label on every line. Full format and worked example: `references/tokens.md`.

```css
/* tune:begin */
:root{
  --c-accent:      #1f7ae0;  /* button — fill */
  --c-accent-tint: #e8f1fc;  /* button — tint of accent | @from accent 10% */
  --radius-btn:    8px;      /* button — shape */
  --opacity-scrim: 0.45;     /* dialog — backdrop */
  --shadow-btn:    none;     /* button — lift */
}
/* tune:end */
```

**Responsive.** No horizontal scrolling of the page at 390px, toolbars and tables included. Narrow tables reflow; they do not scroll sideways.

Copy `scripts/tune.py` from this skill into the prototype folder and make it executable. It serves `<name>.html` and tunes the block in `<name>.css`.

**Run `python3 tune.py copy` on the page you just wrote.** It reads the words a person sees: text nodes, `aria-label`, `alt`, `title`, and CSS `content:` strings. A failing line is one that talks about the build instead of being the product: "This is a prototype", "Sample data only", "Let me know", `**bold**`, `TODO`, "Screen 1 of 3", a flow written in arrows. Remove every failing line. It also prints review lines, which are judgement calls: a helper sentence, a note-shaped class, a long `aria-label`, or with `--style`, an em dash and AI vocabulary. Read those and decide, one line each. `data-copy` on an element means the words belong in the product, so leave them. Do not reach for it to silence a real leak, and do not add it to a whole screen.

## Step 4 — Tune loop

Tell the user the tool is there, then let them drive:

```bash
python3 tune.py serve                  # the prototype, plus the tuner page at /__tune
python3 tune.py list                   # every token, grouped by component
python3 tune.py set accent "#17518f"   # exact value
python3 tune.py shade accent -12       # darker by 12%
python3 tune.py alpha scrim 0.6        # transparency
python3 tune.py comp button radius=2 pad=10x14
python3 tune.py scope .btn-ghost radius=999
python3 tune.py gaps                   # values still stuck in the file
python3 tune.py diff | undo | reset
python3 tune.py finalize               # this is the baseline now
```

The served page carries an **Amend** pill in the bottom right. Open it, write what should change, and press **Copy prompt**. The copied text names the screen you were on, the two files, your note, and the token values you changed in the tuner. Paste it into the chat. The box exists only while `tune.py serve` runs. It does not send anything.

Run `tune.py gaps` before handing over: it must report zero stray literals. Anything it reports is a value the user cannot reach, and that is the defect the tune loop exists to prevent. Run `tune.py copy`: it must report no failing line. A change that leaves `**marked down**` or "I've added the reject step" on the page is not finished.

Derived values carry `@from <token> <mix%>` so changing the base recomputes them. A tint that stays the previous accent after a colour change is a bug, not a nuance.

When a request cannot be expressed as a token — a new screen, a reordered flow, different copy — say so in one line, then do it as a rebuild with the brief updated. Do not fake it as a token and do not silently edit markup behind the tool.

## Step 5 — Verify

Before saying it works:

1. Open the file in a real browser. Not a parser, not a guess. If the agent-browser skill is installed, use it. Run `agent-browser skills get core` first and follow that workflow. If it is not installed, use whatever browser tool the host has. If no browser tool exists, say the prototype is unverified and stop claiming otherwise.
2. Walk the flow end to end, clicking every link and button.
3. Look at 390px width. Confirm no horizontal scroll.
4. Confirm the console is clean.
5. Run `python3 tune.py copy`. Zero failing lines, and every review line either removed or kept on purpose. A clean run is not a substitute for reading the screen: the checker knows the phrases, you know whether the words make sense.
6. Report what you saw, in your words, including anything that looked wrong.
7. With `tune.py serve` running, open the page, write a note, press **Copy prompt**, and paste it into a scratch buffer. Confirm the paste names the screen, both files, the note, and the pending token changes. Check the panel at 390px and close it with Escape.
8. At final handoff only, save two screenshots in an `evidence/` folder beside the html file. One at desktop width, one at 390px width. Use clear names such as `evidence/queue-desktop.png` and `evidence/queue-390px.png`. Take extra shots only when one screen cannot show the flow. Do not record video unless motion needs it, and do not take shots on every tune change.

## Step 6 — Handoff

Report: the two files to open and keep (`<name>.html`, `<name>.css`), the screen list, the files in `evidence/`, the command to start the tuner, and anything left unresolved. `BRIEF.md` carries the decisions. Do not commit, and do not delete the prototype — the user keeps it or not.

The Amend pill exists only in the served page. Opening `<name>.html` shows the prototype without it.

## What this is not

| Request | Goes to |
|---|---|
| "Show me two or three design options and let me pick" | `design-mockups` |
| "Prototype the real component inside our app" | the project's code, not this skill |
| "Split the CSS into modules" | no — two files is the ceiling |
| "What should the page look like" with no flow and no direction | `design-mockups` |
| "Write the production frontend" | a normal build task |
