# skill-msg

One command that prints fixed message blocks from template files. Python 3,
standard library only, no third-party dependency.

## Install

From a checkout, without installing anything. Run this from `dev-tools/skill-msg`:

    bin/skill-msg --version

From PyPI:

    uv tool install chewcw-skill-msg

## Commands

    skill-msg render <type> --value <name>=<value> [--value <name>=<value> ...]
    skill-msg render --help
    skill-msg render <type> --help
    skill-msg --version

`render` reads `skill_msg/templates/<type>.md` and prints the template body with
each `{{name}}` replaced once by a supplied value. Values may span lines and may
contain braces. A missing optional scalar renders `(empty)`. A list placeholder
repeats its whole template line for each value. An optional list with no values
renders `(empty)` in place of the line content. Output ends with one newline.

## Template files

Each file starts with frontmatter, then a blank line, then the body:

    ---
    description: One line shown by render --help
    values:
      title:
        description: Short title shown in help and errors
      items:
        description: One bullet per value
        optional: true
        list: true
    ---

`optional: true` and `list: true` are optional. The file name without `.md` is
the type name. Adding a file exposes the type and its help with no Python change.

## Orchestration envelopes

Four render types print plain addressed text for agent-to-agent reports.
The tool prints the text and sends nothing.
It invokes no messenger.
Send the printed text through whatever channel the caller uses.

    skill-msg render orchestration-progress --value recipient=<name> --value subject=<text> --value progress=<text> --value next_step=<text>
    skill-msg render orchestration-decision-required --value recipient=<name> --value subject=<text> --value decision=<text> --value options=<text> --value default=<text>
    skill-msg render orchestration-blocked --value recipient=<name> --value subject=<text> --value blocker=<text> --value needed=<text> --value detail=<path>
    skill-msg render orchestration-done --value recipient=<name> --value subject=<text> --value outcome=<text> --value evidence=<text> --value detail=<path>

`progress` also accepts an optional `detail` value.
`decision-required` also accepts an optional `detail` value.
A missing or blank required value exits 1 and names the field.
`render <type> --help` lists the fields for one kind.

## Chain commands

    skill-msg chain start --map PATH --state PATH [--value NAME=VALUE ...]
    skill-msg chain answer --state PATH --id ID --letter LETTER
    skill-msg chain next --state PATH

`chain` walks a shipped JSON map over a caller-owned state file.
The caller chooses the state path. A skill keeps it in a scratch area for the run.
The map path is stored in state as passed to `start`.
Later commands read the map from that path.

Map schema:

    {
      "id": "finish-branch-q4",
      "start": "q1",
      "links": {
        "q1": {
          "kind": "question",
          "template": "finish-branch-q4",
          "default": "A",
          "next": {"A": "decision", "B": "decision", "C": null}
        },
        "decision": {
          "kind": "decision",
          "text": "merge_strategy: {{merge_strategy}}"
        }
      }
    }

`id` names the map. `start` names the first link.
A question link names a template in `skill_msg/templates/`.
It names a `default` letter. The default must be a key in `next`.
Each `next` value is `null` to end the chain or the id of another link.
A decision link holds `text`. Placeholders in `text` come from start values.

State schema:

    {
      "map": "<path passed to start>",
      "pending": "q1",
      "shown": ["q1"],
      "answers": {"q1": "A"},
      "assumed": [],
      "values": {"merge_strategy": ["squash"]}
    }

`pending` is the current link id, or `null` when no link waits.
`shown` lists question links already printed.
`answers` maps a link id to the recorded letter.
`assumed` lists links that took their map default with no recorded answer.
`values` holds the start `--value` pairs. Each name maps to a list of values.

`start` renders the first link and writes state before printing a question.
`answer` checks that the id is pending and shown. It checks the letter against `next`.
A bad letter exits 1 and leaves state unchanged.
`next` prints the next unshown question. It marks that link shown and saves state.
A shown link with no answer takes its default. The default is recorded and listed in `assumed`.
A decision link prints its text with values substituted. It then removes the state file.
A `null` pending link also removes the state file and prints nothing.
A finished chain removes its state file.
A failed command leaves the state file in place for the stop report.

Exit codes: 0 ok, 1 refusal (unknown type, missing required value, unknown value
name, duplicate scalar value, empty value, malformed value, bad template,
bad chain map, missing state file, bad chain letter), 2
missing required argument or unknown command. Every refusal prints one
`error: <reason>` line on stderr.
