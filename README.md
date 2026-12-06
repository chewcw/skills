# skills

Agent skills, and the two tools they call.

| Directory | What is in it |
|---|---|
| `skills/` | 37 Agent Skills. Each one works when its folder is copied alone to `~/.agents/skills/`. |
| `dev-tools/` | `chewcw-work-queue` and `chewcw-ai-path`: stdlib-only Python CLIs, published to PyPI. |
| `scripts/` | The standalone-install gate, and the script that keeps every skill on the released tool version. |

## Install a skill

This repository is private. Either clone it and copy one folder to your agent's skill directory:

    git clone git@github.com:chewcw/skills.git
    cp -r skills/triage ~/.agents/skills/

Or, where the account has access, let the skills CLI fetch it:

    npx skills add chewcw/skills --skill triage

## Install the tools

Skills that write to the work queue, or place an artefact, need their tool on `PATH`:

    uv tool install chewcw-work-queue==0.3.0
    uv tool install chewcw-ai-path==0.2.0

The commands stay `work-queue` and `ai-path`, so a skill's instructions read the same before and
after the install. `uv tool install` writes its shim to `~/.local/bin`; that directory has to be on
`PATH`. Each skill's `compatibility:` line states which tool it needs.

Without installing anything, `uvx` runs one command in a throwaway environment:

    uvx --from chewcw-work-queue==0.3.0 work-queue docs

## Check the repo

    python3 scripts/validate_skills.py          # every skill installs alone
    python3 scripts/bump_tool_ref.py --check    # every skill names the released version
    bash scripts/test_bump_tool_ref.sh
    bash dev-tools/work-queue/tests/test.sh
    bash dev-tools/ai-path/tests/test.sh

CI runs the same commands, plus a packaging job that installs both tools the way a stranger would.
`AGENTS.md` carries the rules for changing a skill.

## Cutting a release

1. Bump `__version__` in `dev-tools/<tool>/<module>/__init__.py`.
2. Move the assertions in that tool's test suite, then `python3 scripts/bump_tool_ref.py` so every
   skill names the new version.
3. Tag `work-queue-v<version>` or `ai-path-v<version>` and push the tag. A workflow per project
   publishes to PyPI over OIDC trusted publishing — no token anywhere.

## History

The tools lived in `chewcw/dev-tools` until they moved here. That repository is archived and its
tags are intact, so an older pinned install still resolves.
