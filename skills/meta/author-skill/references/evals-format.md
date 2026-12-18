# The two eval files

Both live under `<skill>/evals/`. Together they are the skill's regression suite.

## `evals/evals.json`

Behavioural cases: does the skill body change what the agent does?

```json
{
  "skill_name": "pdf-manifest",
  "evals": [
    {
      "id": 1,
      "prompt": "List every page of invoice-2291.pdf with its page count and size.",
      "expected_output": "An ordered manifest: one row per page, with page count stated.",
      "files": ["evals/files/invoice-2291.pdf"],
      "expectations": [
        "The output lists pages in document order",
        "Every page appears exactly once",
        "The total page count is stated explicitly"
      ],
      "assertions": [
        "The output lists pages in document order",
        "Every page appears exactly once",
        "The total page count is stated explicitly"
      ]
    }
  ]
}
```

Fields:

| Field | Rule |
|---|---|
| `id` | integer, unique within the file |
| `prompt` | exactly what a user would type; this is what RED ran |
| `expected_output` | plain description of success, not a rubric |
| `files` | input files, `[]` when none. Skill-root-relative: `evals/files/x` |
| `expectations` | observable properties, one per line. This repo's key |
| `assertions` | same list again. What external runners read |

### Why both keys

`expectations` is the name this convention uses. External runners (for example
`agent-skills-eval`) read `assertions` from this exact path. A file with only
`expectations` loads fine there and then grades **nothing** — every case reports
green, forever, for no reason. Write the same list under both keys.

`python3 scripts/validate_evals.py` flags the mismatch as `NO_ASSERTIONS_MIRROR`.

### Writing assertions

An assertion must be decidable by reading a transcript. Good: "The output lists
pages in document order." Useless: "The output is high quality." Useless:
"The skill was used" — that is the trigger eval's job, not this one.

Derive them from RED. If the baseline agent leaked a database cursor, the
assertion is "the cursor is closed before the response returns" — not "the code
is good". Phrase failures as properties the passing output must have, and where
it matters, add the failure as a negation: "The output does NOT ...".

## `evals/eval_set.json`

Trigger cases: does the description pull the skill in at the right moments?

```json
[
  { "query": "list every page of this invoice PDF with its page count", "should_trigger": true },
  { "query": "give me a table of contents for the scanned contract pdf", "should_trigger": true },
  { "query": "how many pages are in report.pdf", "should_trigger": true },
  { "query": "convert this spreadsheet to csv", "should_trigger": false },
  { "query": "rename userId to accountId across the repo", "should_trigger": false },
  { "query": "write the release notes for this merge", "should_trigger": false }
]
```

At least 3 per side. `validate_evals.py` reports `THIN_POSITIVES` / `THIN_NEGATIVES` below that.

Near-misses matter more than positives. A skill that fires on everything is
worse than one that fires rarely, because it steals work from its neighbours.
Pick near-misses that belong to a neighbouring skill in the project you are
authoring in — that is the collision you actually have.

`run_trigger_evals.py` sends the roster (name + description only) and asks which
skill to load. Positives must resolve to this skill. Near-misses must resolve to
the skill that should have won, and specifically must not resolve to this one.

## Exit codes

| Tool | 0 | 1 | 10 |
|---|---|---|---|
| `validate_evals.py` | clean | errors | warnings only |
| `run_trigger_evals.py` | all matched | usage or provider failure | one or more mismatched |

## CI mode and the weekly run

`validate_evals.py --all --ci` fails on every finding except a missing eval
suite. A skill with no `evals/` directory gets one `NO_EVAL_SUITE` warning.

CI runs the trigger dry-run on every pull request. The workflow file
`.github/workflows/gate.yml` has a weekly schedule and a manual dispatch. The
scheduled job runs scripts/run_trigger_evals_ci.sh.

The wrapper prints a skip notice and exits 0 when `TRIGGER_MODEL` or
`OPENAI_API_KEY` is absent. Otherwise it runs the full trigger suite.
`OPENAI_BASE_URL` selects the endpoint. A mismatch fails the job. The job never
commits a result.

## Sandbox runs

Check where the installed skills directory resolves before a run:
`readlink -f ~/.agents/skills`. Never copy a skill into a path that resolves
into a checkout.

The runner copies each path in a case's `files` list into a fresh sandbox.
Strip the evals/files/ prefix from each copied path. A fixture `bin`
directory holds offline command stubs. Add that `bin` directory to `PATH`
before the child starts.

## Related

`scripts/skillforge_evals.py <skill-dir>` converts SkillForge-format evals
(its `scenarios/*.md` + `triggers.json`) into the two files above.
