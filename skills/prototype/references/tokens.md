# The token block

One marked block per prototype holds every value the user may want to change
later. It lives at the top of the prototype's `.css` file. `tune.py` reads and
writes only this block, so the HTML is never touched.

```css
/* tune:begin */
:root{
  --c-accent:      #1f7ae0;  /* button — fill */
  --c-accent-tint: #e8f1fc;  /* button — tint of accent | @from accent 10% */
  --c-surface:     #ffffff;  /* page — background */
  --c-text:        #123d6b;  /* page — text */
  --radius-btn:    8px;      /* button — shape */
  --pad-btn:       9px 16px; /* button — size */
  --shadow-btn:    none;     /* button — lift */
  --opacity-scrim: 0.45;     /* dialog — backdrop */
}
/* tune:end */
```

## Line rules

| Part | Rule |
|---|---|
| Name | `--<property>-<component>`, lowercase, hyphens: `--radius-btn`, `--c-accent`, `--opacity-scrim` |
| Value | One CSS value. Lengths in `px`/`rem`, colours as hex or `rgba()`, ratios as bare numbers |
| Label | `/* <component> — <what> */`, em dash or hyphen. The component groups tokens in `list` and drives `comp` |
| Derived | `| @from <token> <mix>%` after the label: recomputed whenever the source changes |

Everything outside the block refers to these with `var(...)`. A hex literal
anywhere else is a value the user cannot reach, and `tune.py gaps` will name it.

## Choosing labels

The label is what the user reads. Name the thing on screen, not the CSS
property:

- `button — fill` not `accent colour 1`
- `table row — divider` not `border-bottom`
- `dialog — backdrop` not `opacity 45`

A label with no component part — `/* accent */` — still works, but it lands in
`ungrouped` and `comp` cannot reach it. Give every token a component.

## Derived values

CSS cannot lighten a variable on its own, so declare the relationship:

```css
--c-accent-tint: #e8f1fc;  /* button — tint | @from accent 10% */
```

`@from accent 10%` means "10% of the accent mixed over white". `tune.py set
accent …`, `shade`, `alpha` and `comp` all recompute this automatically.

Without the annotation the tint stays the old hue after a colour change, and the
badge keeps a blue background under a purple button. That is the most common way
a token refactor looks finished and is not.

For dark surfaces, declare a second token rather than reusing the light tint:
`--c-accent-tint-dark`. Do not try to make one tint fit both.

## Minimum inventory

Emit a token for every decision the build made in these groups:

| Group | At least |
|---|---|
| Colours | accent, accent tint, surface, raised surface, text, muted text, divider |
| Shape | radius for each rounded component, border width |
| Size | padding and gap for each control, control height |
| Type | family, base size, heading size and weight (when the direction sets them) |
| Elevation | one shadow token per raised element, `none` allowed |
| States | scrim/overlay opacity, disabled opacity, hover tint |
| Motion | duration and easing, only when the prototype animates |

Skip a group the prototype genuinely does not have. Never emit a token nothing
references: `tune.py gaps` reports unused names in spirit, and the user learns to
distrust a list that does nothing.

## Scope overrides

For "only this button", keep overrides out of the token block:

```css
/* tune:scope:begin */
.btn-ghost { --radius-btn: 999px; }
/* tune:scope:end */
```

Custom properties inherit, so a rule on the element's selector overrides the
token for that element only. `tune.py scope '.btn-ghost' radius=999` appends
here. Ten rules is the practical ceiling — past that the override layer is
harder to read than the markup it corrects.

## Command reference

| Command | Use |
|---|---|
| `list` | every token grouped by component, with current value and label |
| `set <token> <value>` | exact value; a bare number inherits the token's unit |
| `shade <token> <±%>` | lighten or darken in HSL, keeps alpha |
| `alpha <token> <0-1>` | on a colour: rewrites as `rgba()`; on an opacity token: replaces the number |
| `comp <component> <k=v> …` | several tokens of one component: `comp button radius=2 pad=10x14` |
| `scope <selector> <k=v> …` | override tokens for one selector |
| `gaps` | literals outside the block: any colour, and px values in border-radius, padding, gap, margin, font-size, letter-spacing and line-height. Media-query breakpoints are listed separately as advisory, not failures. Exits 1 when it finds one, so it can gate a handoff |
| `serve [port]` | serves the `.html` and tunes the block in the `.css` beside it; the tuner page is at `/__tune`. Reloads on change, safe to restart straight after ctrl-c |
| `diff` / `undo` / `reset` | pending changes, step back, back to the baseline |
| `finalize` | current values become the new baseline |

Token names resolve by exact match, then by scored near match, preferring the
short base over its derived tint: `accent` finds `--c-accent`, not
`--c-accent-tint`. Genuine ties are refused with the candidates listed.

## What the tool will not write

`gaps` exiting 1 is the only failure signal in the tool; every other command
either succeeds or refuses before touching the file.

Values containing `;`, newlines, or comment markers are refused, so a mis-typed
argument cannot break out of the block. Invalid colours and unknown tokens exit
1 and leave the file byte-identical. Every write goes to a temp file and is
renamed into place, so an interrupted run cannot leave a half-written file.

## What is not a token

Screens, flow order, copy, and behaviour are not tunable. When the user asks for
one, update `BRIEF.md` and rebuild that part. `tune.py gaps` reporting nothing
is not the same as the prototype being right — it only means every *value* is
reachable.
