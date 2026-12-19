# skill-msg

One command that prints fixed message blocks for agent skills. Python 3, standard
library only, no third-party dependency.

## Install

From a checkout, without installing anything. Run this from `dev-tools/skill-msg`:

    bin/skill-msg --version

From PyPI:

    uv tool install chewcw-skill-msg

## Commands

    skill-msg question --id ID --title TEXT --option TEXT ... --default LETTER [--lead TEXT]
    skill-msg report --title TEXT --line TEXT ...
    skill-msg --version

`question` prints the `❓ **<id>** — <title>` heading, the lettered options with
`[default]` on the chosen option, and the reply hint. The default letter picks the
example in the reply hint. The command takes two to nine options and exactly one
default.

`report` prints `## <title>` and one bullet per `--line`, in order.

Exit codes: 0 ok, 1 refusal (empty id or title, wrong option count, unknown default
letter, no report lines), 2 missing required flag or unknown command. Every refusal
prints one `error: <reason>` line on stderr.
