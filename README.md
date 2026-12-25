# skills

Agent Skills, and the CLIs they call.

`skills/` holds the skills, `dev-tools/` the published tools, `scripts/` the repository checks.

Skills are grouped by lifecycle stage, one folder per stage. The grouping is for readers; the
install unit is still the single skill folder.

| Folder | Stage |
|---|---|
| `meta/` | writing skills |
| `intake/` | inbound work |
| `define/` | intent, scope, spec, design |
| `plan/` | plans and handoff packs |
| `build/` | implementation |
| `review/` | review, debug, verification |
| `ship/` | commit, merge, release, retro |
| `knowledge/` | documentation, study, research |
| `writing/` | prose quality |
| `output/` | prototypes, mockups, readers |

## Install a skill

    git clone git@github.com:chewcw/skills.git
    cp -r skills/intake/triage ~/.agents/skills/

Copy the one skill folder, not the stage folder: a stage folder holds several skills, and each
one has to be able to work alone.

## Install the tools

The tool folders live in `dev-tools/`.
Each folder name takes the `chewcw-` prefix as its distribution name.
Replace `<tool>` with a folder name from that folder.

    uvx --from chewcw-<tool>@latest <tool> --version

Skills install `@latest` and carry no version. The tool is resolved again on every run, so the
same skill can reach a different release tomorrow. A skill that has to know which gates it ran
against prints `work-queue --version` in its report.

For a project that needs a fixed gate, pin it yourself:

    uv tool install chewcw-work-queue@0.10.0

One command, no install:

    uvx --from chewcw-work-queue@latest work-queue docs

## Verify

The gate commands live in `AGENTS.md`.
See the Before you finish section in that file for the full list.
Run those commands before you finish a change.

CI runs checks from the workflow files in `.github/workflows/`.
See that folder for the current workflow list.

## Release a version

1. Bump `__version__` in `dev-tools/<tool>/<module>/__init__.py`.
2. Move the version assertions in that tool's `tests/test.sh`.
3. Tag `<tool>-v<version>` and push the tag.

No skill changes. Skills install `@latest` and name no version, so a release never touches them.

Each tool publishes from its own workflow file in `.github/workflows/`.
See that folder for the current workflow list.
PyPI keys a trusted publisher on the workflow filename.
The release files share the `pypi` environment.
Authentication is OIDC, so no token is stored.

Rules for changing a skill live in `AGENTS.md`.
