# skills

Agent Skills, and the CLIs they call.

`skills/` holds the skills, `dev-tools/` the published tools, `scripts/` the repository checks and repo-local helpers.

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
| `ship/` | commit, merge, cleanup, release, retro |
| `knowledge/` | documentation, study, research |
| `writing/` | prose quality |
| `output/` | prototypes, mockups, readers |

## Skills

<!-- skill-catalog:start -->
| Skill | Stage | Job |
| --- | --- | --- |
| `executing-plans` | build | Use this skill to run a written implementation plan in this session. |
| `git-worktrees` | build | Use this skill to isolate feature work from the current workspace. |
| `minimal-implementation` | build | Forces the laziest solution that actually works, simplest, shortest, most minimal. |
| `subagent-driven-development` | build | Use this skill to run a sealed implementation plan in this session. |
| `test-driven-development` | build | Write the failing test before the code it demands. |
| `test-plan` | build | Decide what to test and at which level before code exists. |
| `wizard` | build | Generate an interactive bash wizard that walks a human through steps only they can perform. |
| `grill-to-spec` | define | Interview the user, then write a spec. |
| `idea-refine` | define | Refines raw ideas into sharp, actionable concepts through structured divergent and convergent thinking. |
| `intent-to-scopes` | define | Take any input shape — an epic, an idea, an intent, a requirement, a feature, a doc, a plan, or a casual ask. |
| `project-roadmap` | define | Turn a system concept into a project definition, a requirements registry, and a multi-release roadmap before any implementation planning. |
| `spec-from-issue` | define | Write a spec from what the issue already carries, with no interview. |
| `spec-revalidate` | define | Check whether a spec still describes the code before a plan is written or a sealed plan is claimed. |
| `spec-to-issue` | define | Turn a spec into a GitHub issue and move it to human:approve. |
| `capture` | intake | File a finding you are not going to fix now. |
| `publish-ticket` | intake | Publish a raw human report as a ticket and stop. |
| `triage` | intake | Triage inbound work you did not create. |
| `documentation-and-adrs` | knowledge | Records decisions and documentation. |
| `glossary` | knowledge | Reads and maintains the project glossary as one file of project terms, definitions and avoided synonyms. |
| `research-and-report` | knowledge | Research a topic and write a short evidence-backed report. |
| `study-codebase` | knowledge | Produces personal study knowledge docs for any existing codebase. |
| `author-skill` | meta | Create a new agent skill with its evals, from an observed failure rather than from imagination. |
| `design-mockups` | output | Produce UI design mockup options as self-contained HTML prototypes, show them in the user's browser on a review page, and run an approve/comment loop before implementation. |
| `markdown-report-reader` | output | Create or update a shareable report as an authoritative Markdown file and a generated offline HTML reader with sidebar contents, embedded diagrams, light/dark themes, image zoom, print layout, text highlights and portable review notes. |
| `prototype` | output | Build or adjust a clickable HTML prototype of a UI screen or flow. |
| `architect` | plan | architect this. |
| `architecture-fitness` | plan | Formalize selected architectural constraints into executable fitness definitions, run stored definitions for evidence, and manage their lifecycle. |
| `arena` | plan | Arena this: run the same task several ways and graft the best parts. |
| `master-plan` | plan | Turn one requirement into a sealed handoff pack a builder can spec, plan, and build from without the earlier conversation. |
| `pack-to-issues` | plan | Turn one sealed master plan pack into tracked queue work. |
| `writing-plans` | plan | Use when you have a spec or requirements for a multi-step task, before touching code. |
| `code-review` | review | Everyday code review loop. |
| `dual-blind-review` | review | Blind dual adversarial review of one target: a diff, a PR, a feature, a file, an architecture change, or a config change. |
| `no-comments` | review | Delete code comments by default. |
| `security-review` | review | Review a diff, feature, or design for security defects before merge. |
| `systematic-debugging` | review | Use when encountering any bug, test failure, or unexpected behavior, before proposing fixes. |
| `verify-completion` | review | Prove the work is done before claiming it is done. |
| `branch-cleanup` | ship | Reclaim a finished worktree and delete a merged branch after the work lands. |
| `commit` | ship | Write a commit message for staged git changes and create the commit. |
| `demo-evidence` | ship | Capture what a change looks like when it runs, on whichever surface it lives. |
| `finish-branch` | ship | Use this skill when a feature branch holds finished work and you must decide what happens to it next. |
| `release` | ship | Take verified work the last mile. |
| `retrospective` | ship | Extract lessons after work closes and write them where the pipeline reads them. |
| `ship` | ship | Produce the shipping artifacts for finished work. |
| `stacked-prs` | ship | Use this skill when a finished branch will open one large PR that is too big to review. |
| `asd-ste100` | writing | Use when English text must be parsed without a human to resolve ambiguity — tool descriptions, error messages, inter-agent instructions, system prompts, status reports — and misreading has a real cost, or when text reads as dense, hedged, or easy to misparse. |
| `clear-writing` | writing | Write and edit human-facing text with clear, natural language and a structure suited to the content. |
| `unslop` | writing | Cut AI tells from any writing. |
<!-- skill-catalog:end -->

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

Run `python3 scripts/release_tool.py <tool> --bump patch` for a dry run.
It runs the tag checker preflight first. It prints the next number from origin tags only and changes nothing.
Add `--preflight` to run only that checker preflight.
Add `--execute` to update `__version__`, run the tool tests, commit, push the branch, then tag and push the tag. The tests read the version from `__init__.py`, so no test edit is needed.
Each workflow runs the checker `check-tag` mode on the pushed tag before build.
The checker is `skills/ship/release/scripts/check_release_tag.py`. Each tool binds it with its `<tool>-v` prefix and its exact `__version__` file path from the tool table in `scripts/release_tool.py`.
Use `python3 scripts/release_tool.py --status` for every tool status.
Use `python3 scripts/release_tool.py --for-issue <N>` for a per-issue release verdict.

No skill changes. Skills install `@latest` and name no version, so a release never touches them.

Each tool publishes from its own workflow file in `.github/workflows/`.
See that folder for the current workflow list.
PyPI keys a trusted publisher on the workflow filename.
The release files share the `pypi` environment.
Authentication is OIDC, so no token is stored.

Rules for changing a skill live in `AGENTS.md`.
