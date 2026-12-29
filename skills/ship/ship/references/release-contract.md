# Release contract
A project may supply a release contract to `ship`.
The contract holds three fields.
| Field | Required | Meaning |
|------|----------|---------|
| `tag_prefix` | Yes for a known answer | The release tag prefix. The version follows the prefix. |
| `version_file_pattern` | No | A repo-relative glob for the file that carries the version. |
| `release_command` | No | How the project cuts a release. The checker prints it. The checker never runs it. |
## Command
Run the checker from the skill scripts dir.
    python3 scripts/verify_release.py --repo . --commit <commit> --tag-prefix <prefix>
Add `--version-file-pattern <glob>` to cross-check the version file.
Add `--release-command <command>` to record the release command.
Add `--policy <file>` to read the fields from a JSON policy file.
Command-line fields override policy fields.
## Answers
The first line carries the answer.
- `DEDICATED <tag> <version>` means one work commit sits in the release range.
- `BUNDLED <tag> <version>` means two or more work commits sit in the range.
- `UNKNOWN no-project-policy` means no tag prefix was supplied.
- `UNKNOWN no-origin` means the origin remote cannot be read.
- `UNKNOWN no-matching-origin-tag` means no origin tag with the prefix contains the commit.
- `UNKNOWN version-file-mismatch` means the version file disagrees with the tag.
- `UNKNOWN no-work-commits-in-release` means the range holds no work commit.
Exit 0 means an answer printed.
Exit 2 means the checker could not run.
## Rules
Tags come from `origin` only. A local-only tag never counts as a release or a collision.
The checker reads tags and ancestry only. It reads no registry. It runs no release command.
