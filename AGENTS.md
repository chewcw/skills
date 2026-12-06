# AGENTS.md — working in this skills repo

## The one rule

- Each skill must work when installed alone.
- A skill is one folder (e.g. `skills/triage/`). Copying that folder to `~/.agents/skills/` must be enough.
- Never reference files outside the skill folder.

## Two directories

- `skills/` holds every skill. `dev-tools/` holds the Python tools the skills call.
- `scripts/` holds the gate and the tool-reference bump script.

## Paths

- Use `references/foo.md`, `scripts/foo.sh`, `assets/foo.html`. These resolve inside the skill.
- Never use `../other-skill/...` in `SKILL.md`, `references/`, or scripts.
- Never use `skills/name/...` prefixes. Use the bare file name (`visual-companion.md`, not `skills/brainstorming/visual-companion.md`).
- Never hard-code the skill folder name in paths (`study-codebase/assets/...`). Use `assets/...` or `<skill-dir>/...`.
- `../study.html` is only OK for generated output folders (e.g. `.study/answers/x.html` pointing at `.study/study.html`). It is never OK for skill source files.
- Scripts must not walk above the skill dir (`path.join(__dirname, '../../..')`). Stay at or below the skill root.
- Relative links inside `references/` resolve from that file. `references/spec-format.md` saying `../scripts/publish.sh` is fine only if `scripts/publish.sh` exists in the same skill.

## Sharing content between skills

- Do not share by reference. Vendor by copy.
- Example: `spec-from-issue` and `triage` each carry their own copy of `grill-to-spec` docs.
- Mark each vendored copy at the top: where it came from, and "keep both in sync".
- When you change the original, update every vendored copy in the same change.
- Check for transitive refs: if the file you vendor mentions a sibling file (`issue-publishing.md`), vendor that too or the new copy still breaks.

## Skill-to-skill mentions

- Naming another skill (`Use the code-review skill...`) is a soft dependency, not a file break. Still, add a fallback: "If it is not installed, do X instead."
- The `using-git-worktrees` pattern is the model: "single source of truth, fallback to `.worktrees/` if not found."
- `REQUIRED SUB-SKILL` lines always need a fallback sentence.

## Do not ship junk

- Every file in a skill folder ships. Do not leave dev history (`CREATION-LOG.md`) or one-off test fixtures (`test-pressure-*.md`) in skill folders.
- Every `scripts/*` file must be referenced by `SKILL.md`, or delete it.
- Every `references/*`, `assets/*`, `examples/*` file named in `SKILL.md` must exist. Check names exactly.
- Placeholder paths (`<skillforge>/scripts/...`) must say "example only, not bundled".

## Before you finish

Run the gate (stdlib only, no network):

```bash
python3 scripts/validate_skills.py            # all skills
python3 scripts/validate_skills.py --skill triage   # one skill
```

It checks, per skill: no file refs escape the skill folder (`../`, `skills/...`,
`other-skill/...` prefixes), every referenced `references/`/`scripts/`/`assets/`/
`examples/` file exists, scripts parse (`bash -n`, `node --check`, `py_compile`),
and the skill still resolves after a solo copy to a temp dir. Exit 0 required.

- Do not commit unless asked. Leave changes in the working tree for review.
