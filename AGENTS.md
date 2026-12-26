# AGENTS.md — working in this skills repo

## The one rule

- Each skill must work when installed alone.
- A skill is one folder (e.g. `skills/intake/triage/`). Copying that folder alone to `~/.agents/skills/` must be enough.
- Never reference files outside the skill folder.

## Code first

- When you add or change a skill, prefer code over prose.
- If a rule can be checked by a script, a validator, or a test, enforce it in code.
- Put the check in `scripts/validate_skills.py`, in the skill's own `scripts/` folder, or in a test such as `scripts/test_validate_skills.sh`.
- Do not rely on `SKILL.md` prose alone for layout, paths, names, budgets, vendored copies, or other rules a script can check.
- Keep prose for judgement, order of work, and decisions code cannot make.
- When you add a new prose rule, first ask whether code can check it.
  - If yes, add the check and a test that proves the check can fail.
  - If no, keep the rule in prose and say why a script cannot check it.

## No backward compatibility

- When a change renames or moves a name, path, field, format, flag, or tool interface, update every caller, test, doc, and vendored copy in the same change.
- Delete the old form in that change.
- Break the old form cleanly. Do not keep an alias, a shim, a dual path, an old-and-new branch, a deprecation period, or a fallback default to protect old callers.
- Do not add a fallback, a default, or a try-old-first branch just because old input, old files, or old callers might exist.
- Old input that the new form no longer accepts fails with a clear error.
- Add no migration shim and no old-format reader unless the user or an approved spec asks for one by name.
- If keeping the old form looks necessary for safety or for published users, stop and put the trade-off in the spec. Do not add compat code on your own.
- For `dev-tools/`, a dropped or renamed public name or a changed default takes the existing major bump kind. The bump replaces a compat shim. It does not sit beside one.
- This rule lives in prose only. A script cannot tell a compat shim from a real fallback or error handling. A keyword ban on "fallback" would also hit the skill-not-installed fallback this file already requires.

## Two directories

- `skills/` holds every skill. `dev-tools/` holds the Python tools the skills call.
- `scripts/` holds the gate and the tool-reference bump script.

## Layout

- `skills/<stage>/<skill>/SKILL.md`. The stage folder is for readers; it is never part of a path
  inside a skill, and it is never the install unit.
- The stage folders are `meta`, `intake`, `define`, `plan`, `build`, `review`, `ship`,
  `knowledge`, `writing`, `output`. A new skill goes in the stage that owns its trigger, not a new
  folder. Add a stage only when no existing one fits, and never one that holds a single skill.
- A skill folder name matches its frontmatter `name:`. Renaming one means renaming both, plus the
  `name:` of every skill that cites it.
- Never nest a skill inside a skill. One `SKILL.md` per folder, and no `SKILL.md` beneath another.

## Paths

- Use `references/foo.md`, `scripts/foo.sh`, `assets/foo.html`. These resolve inside the skill.
- Never use `../other-skill/...` in `SKILL.md`, `references/`, or scripts.
- Never use `skills/name/...` prefixes. Use the bare file name (`visual-companion.md`, not `skills/define/grill-to-spec/references/visual-companion.md`).
- Never hard-code the skill folder name in paths (`study-codebase/assets/...`). Use `assets/...` or `<skill-dir>/...`.
- `../study.html` is only OK for generated output folders (e.g. `.study/answers/x.html` pointing at `.study/study.html`). It is never OK for skill source files.
- Scripts must not walk above the skill dir (`path.join(__dirname, '../../..')`). Stay at or below the skill root.
- Relative links inside `references/` resolve from that file. `references/spec-format.md` saying `../scripts/publish.sh` is fine only if `scripts/publish.sh` exists in the same skill.

## Artefact paths

- A flat kind is one file per name. Read it with `ai-path get`, write it with `ai-path put`,
  enumerate it with `ai-path list`. Never turn it into a directory.
- Only `plans`, `sdd`, `evidence` and `brainstorm` may be interpolated as `$(ai-path <kind>)`,
  because each is a tree. `scripts/validate_skills.py` fails on any other kind.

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

## dev-tools versioning

- Version lives in one place per tool: `dev-tools/<tool>/<pkg>/__init__.py` as `__version__`.
- Every shipped change under `dev-tools/<tool>/` (code, CLI, behaviour, README) carries one bump kind:
  - patch: a bug fix, an error message, or docs, with no new flag or command.
  - minor: a new command, a flag, or behaviour callers depend on.
  - major: a dropped or renamed public name, or a changed default.
- Record the kind, not the number. A spec names the kind per tool. A plan carries the kind in Global Constraints. The release step picks the number.
- No caller sync. Skills run every tool through uvx at `@latest` and name no version, so a release needs no skill edit.
  Do not pin a version in a skill: `python3 scripts/bump_tool_ref.py --audit` fails on a pin.
- At release time, resolve the next number and tag for that tool:
  - `git fetch --tags`, then `git tag --list '<tool>-v*'` to list the tool tag series.
  - Pick the next number above the highest tag. Stop and report if the computed tag already exists.
  - Write `__version__` in `dev-tools/<tool>/<pkg>/__init__.py`. Update the `--version` assertion in `dev-tools/<tool>/tests/test.sh`. Run the tool tests. Then commit.
- Then tag per tool so CI publishes to PyPI (one workflow per tag prefix: `release-ai-path.yml` on `ai-path-v*`, `release-work-queue.yml` on `work-queue-v*`, `release-artefact.yml` on `artefact-v*`, `release-skill-msg.yml` on `skill-msg-v*`, `release-ste-lint.yml` on `ste-lint-v*`):
  - `git tag ai-path-v<next>`, `git tag work-queue-v<next>`, `git tag artefact-v<next>`, `git tag skill-msg-v<next>`, `git tag ste-lint-v<next>` — tag only the tool you changed.
  - The gate (`bump_tool_ref.py --check`, `--audit`) fails on a hand-edited uvx reference or a pin.

## Prompt budget

- Each skill body is at most 1,500 words, counted after the closing frontmatter marker.
- Each skill description is at most 1,024 characters. This cap has no baseline.
- `scripts/prompt_baseline.json` holds one body count for each skill over 1,500 words.
- The gate fails when a body grows above its baseline or drops below its baseline.
- `python3 scripts/prompt_budget.py --update` lowers counts and removes an entry at or under the cap. It refuses growth.
- Run the budget gate with `python3 scripts/prompt_budget.py`.
- Run the validator in CI mode with `python3 skills/meta/author-skill/scripts/validate_evals.py --all --ci`.
- Run the trigger dry-run with `python3 skills/meta/author-skill/scripts/run_trigger_evals.py --dry-run`.

## Before you finish

Run the gate (stdlib only, no network):

```bash
python3 scripts/validate_skills.py            # all skills
python3 scripts/validate_skills.py --skill triage   # one skill
python3 scripts/generate_skill_catalog.py --check   # catalog matches the roster
bash scripts/test_generate_skill_catalog.sh   # the check can fail
```

Check README freshness before you finish.
It must hold only information that changes rarely.
A change to a tool, a workflow, a script, a stage folder, or an install command can make the README stale.
Update the README in the same change when you find stale text.
Say why no update is needed when the README stays unchanged.

For an edit to a skill, run `python3 scripts/validate_skills.py --skill <name>` as the edit-time check. It compares the vendored reference bodies across all skills, so a drifted copy fails in about 0.1 seconds.

It checks, per skill: no file refs escape the skill folder (`../`, `skills/...`,
`other-skill/...` prefixes), every referenced `references/`/`scripts/`/`assets/`/
`examples/` file exists, scripts parse (`bash -n`, `node --check`, `py_compile`),
the skill still resolves after a solo copy to a temp dir, and — for `writing-plans`,
`executing-plans`, and `subagent-driven-development` — the behaviour contracts in
`CONTRACTS` (`scripts/validate_skills.py`): the `agent:build` claim gate, the
`sdd` scratch-dir `progress.md` (never bare, never in the plan dir), and the
implementer report/stream files. It also holds the `link --parent` instruction needles for `intent-to-scopes`, `triage`, `capture`, `code-review`, and `retrospective`.
`bash scripts/test_validate_skills.sh` proves
each contract check can fail; CI runs it. Exit 0 required.

Every skill's prose is also checked as a prompt, not as documentation: no
semicolons, no sentence over 25 words, no rotating synonyms for one action.
The check runs the `ste-lint` tool source in `dev-tools/ste-lint/` against
`STE_BASELINE` in
`scripts/validate_skills.py`. A file with no entry must score zero. An entry is
a frozen count for a file not cleaned yet, and it may only go down. Cleaning a
file means fixing its findings and deleting its baseline line. The same test
script proves the ratchet: a baseline of N tolerates N findings, fails at N+1,
and fails when the file drops below N, so slack has to be given back.
