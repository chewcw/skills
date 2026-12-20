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

Exit codes: 0 ok, 1 refusal (unknown type, missing required value, unknown value
name, duplicate scalar value, empty value, malformed value, bad template), 2
missing required argument or unknown command. Every refusal prints one
`error: <reason>` line on stderr.
