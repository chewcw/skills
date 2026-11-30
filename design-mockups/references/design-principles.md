# Design principles for mockup variants

Adapted and condensed from Anthropic's `frontend-design` skill (github.com/anthropics/skills, Apache License 2.0). Use these when writing mockup variants.

## Ground the design in the subject

Distinctive visual choices come from the subject's industry, materials, and vocabulary. A design for a children's toy reads differently from one for a financial analyst's dashboard. Build with the brief's real content and subject matter throughout; invent placeholder copy that belongs to the domain, not lorem ipsum or generic "Feature one / Feature two" filler.

## The variant's job

Two variants exist to give the user a real choice. Make the difference structural, not cosmetic: different layout concept, different emphasis, different information hierarchy — not just two palettes on the same wireframe. Each variant's `intent` line in the manifest should predict what the user will see.

## Typography

- Typography carries the page's personality. One family or two; if two, make them clearly distinct.
- Choose typefaces deliberately for this brief, not your default families. Set an intentional type scale with considered weights and spacing.
- Keep body line lengths under about 80 characters; serif body text gets slightly more line-height.
- Avoid these generated-page tells: accenting a single word in a headline, all-caps labels, unnecessary labels above content.

## Structure is information

Borders, numbering, dividers, and labels should encode facts about the content, not decorate it. Numbered markers (01/02/03) are only right when the content really is a sequence.

## Motion

One orchestrated moment — a page-load sequence or a single reveal — beats scattered effects. Per-section fade-up entrances and hover transitions on every card read as AI-generated. Motion that answers a user action (opening, expanding, confirming) is welcome when it shows what changed. Always respect `prefers-reduced-motion`.

## Known AI-design clusters to avoid

These are legitimate for some briefs, but they are defaults rather than choices. Where the brief leaves an axis free, don't spend that freedom on one of these:

1. Warm cream background (near #F4F1EA) with high-contrast serif display and a terracotta/clay accent (near #D97757).
2. Near-black background with a single acid-green or vermilion accent.
3. Broadsheet layout: hairline rules, zero border-radius, dense newspaper columns.
4. SaaS-card kit: identical rounded cards, one border-radius everywhere, the same soft grey shadow, gradient washes as decoration.
5. Template chrome regardless of subject: tracked-out ALL-CAPS eyebrow over every heading, meta strings joined with middle dots ("A · B · C"), "WORD — fragment" labels, tinted near-black (#0B0B0B) standing in for black, monospace small labels, a "→" appended to links and buttons.

If the user's brief asks for one of these looks, follow the brief; the brief's words win.

## Process inside each variant

1. Write the token plan (colors, type, layout concept) before code.
2. Review the plan against the brief: would you produce roughly this for any similar page? If yes, revise and note what changed.
3. Build. Watch CSS specificity — generated classes can silently cancel each other, especially section padding and margins.
4. Self-critique from a screenshot. Spend boldness in one place: let one element be the memorable thing and keep everything else quiet. "Remove one accessory before leaving the house."

## Quality floor

Responsive to mobile width, visible keyboard focus states, reduced motion respected, harmonious and accessible color contrast, real content in every slot.

## Copy in the design

Words exist to help the user understand and act. Name things in user language ("Notifications", not "Webhook config"). CTAs say what happens: "Save changes", not "Submit", and the vocabulary stays consistent through the flow. Errors say what went wrong and how to fix it, without apologizing or being vague. Empty states invite the next action. Plain verbs, sentence case, no filler.
