---
name: wizard
description: Generate an interactive bash wizard that walks a human through steps only they can perform. Use when provisioning infrastructure, setting up credentials or CI secrets, walking an unfamiliar third-party dashboard, or running a one-off migration or cutover. Don't invoke this for steps the agent can perform itself.
compatibility: Generated wizard needs bash. GitHub secret stages need the gh CLI.
---

# Wizard

## Defaults

Every question here names one default, marked `[default]` on one option.
Silence takes it. So does a run with no human present.
Say which default you took, and why, in one line.
A gate that decides whether work proceeds defaults to no.
A default never publishes, deletes, tags, merges, or rewrites shared history.

A wizard is a bash script.
It walks a human through one manual procedure, step by step.
Use a wizard for setup work that a human must do by hand.
Examples are third party dashboards, API keys, and CI secrets.
The script opens each URL in the human browser.
It says what to click and what to copy.
It captures each value the human pastes back.
It writes each value where the procedure needs it.
Destinations are `.env` files and GitHub secrets.
The script confirms at each stage.
It shows how many stages remain.
A wizard can also run a one-off migration.
It can move a project from one state to a new state.

The file at `assets/template.sh` already solves the script experience.
It gives stage progress on screen.
It gives confirmation gates before each stage.
It opens URLs on each platform, WSL included.
It reads secret values with hidden entry.
It writes `.env` values with an idempotent upsert.
It writes GitHub secrets and variables through `gh`.
It prints a closing summary at the end.
Copy the template for each new wizard.
Change only the stages section of the copy.
Never edit the library above the STAGES marker.
Your job is to scope the procedure.
Your job is to author each stage.

A wizard is ephemeral by default.
Build it for one run.
Save it to a scratch path in the repo.
Delete it when the job ends.
Commit it only for a repeatable setup path.
Commit only when the user wants that path in the repo.

## Process

### 1. Scope the procedure

Work out each manual step the human must take.
Work out each value the wizard captures.
Read the repo before you ask the user anything.
For setup work, read these files:

- `.env`, `.env.example`, and each `.env.*` file
- `README`
- each `docker-compose*` file
- the framework config files
- each file under `.github/workflows/`

Each `secrets.*` reference in CI names a required value.
Each `vars.*` reference in CI names a required value.
For a migration, name the current state first.
Name the target state next.
Name each irreversible action between the two states.
Show the user the ordered stage list.
Show the value each stage produces.
Ask the user to confirm the list.
The user may add, drop, or reorder stages.

**Done when:** the list names each stage in order.
For each captured value, you know three things.
You know where the human gets the value.
You know where the wizard writes the value.
You know if the value is secret or public.

### 2. Map each stage journey

For each stage, write the exact path the human follows.
Name the URL to open.
Say what to do at that URL.
Say where the human sees the value.
Name the variable the value fills.
One example path is Dashboard, Developers, API keys, Reveal test key, copy.
Where you do not know the current page, say so.
Ask the user or read the docs in that case.
Never invent a click path that may not exist.

**Done when:** a stranger can follow each stage from your text alone.

### 3. Author the wizard

Copy `assets/template.sh` to the target path.
Replace the example stage in the copy.
Write one `stage` call per manual step.
Order the stages by dependency.
Use these helpers from the template:
`stage`, `say`, `step`, `open_url`, `ask`, `ask_secret`, `write_env`, `set_secret`, `set_var`, `pause`, `confirm`.
Set `TOTAL_STAGES` to your stage count.
Open the URL before you ask for its value.
Use `ask_secret` for each secret value.
Use `ask` only for public values.
Call `write_env` for each value that must persist.
Call `set_secret` only for values CI needs.
Call `set_var` only for public values CI needs.
Call `confirm` before each irreversible action.
Each `stage` call clears the screen.
Only the current stage stays visible after a clear.
Keep each stage to one focused task.
A stage that overflows the screen loses the part that scrolled away.
Do not touch the library code above the marker.

### 4. Confirm the script and hand off

- Run `bash -n` on the script path.
- Run `shellcheck` on the script when shellcheck exists on the machine.
- Run `chmod +x` on the script path.
- Do not run the wizard end to end yourself.
- The wizard opens browsers and waits for human input.
- Trace the script by reading it instead.
- Confirm that each value from step 1 gets captured.
- Confirm that each value lands at its step 1 destination.
- Confirm that each `set_secret` name matches a CI `secrets.*` reference exactly.
- Tell the user how to run the script.
- For a repeatable setup path, commit the script.
- Link the script from `README` in that case.
- The next person runs the script instead of asking an agent.
