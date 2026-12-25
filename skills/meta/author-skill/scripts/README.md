# scripts/

Skill-eval tooling shipped inside the `author-skill` skill. Plain `python3`, no
dependencies, no network except where noted.

These exist because the eval half of Anthropic's `skill-creator` runs on
`claude -p`, and skills should be testable without it.

They are generic: the project being checked is whatever `--root` names, or found
from the **current working directory**. The search tries cwd, then `cwd/skills`,
and picks the first that holds a `SKILL.md`. A skill may sit at the root
(`triage/`) or under one or more grouping folders (`define/triage/`); both
resolve without a flag, up to three levels deep.

They do not care which repository they were authored in, and they never touch
`~/.agents/skills`.

Invoke them through the skill directory, which works from anywhere:

```bash
python3 <path-to-author-skill>/scripts/validate_evals.py ...
```

## The eval convention

| File | Shape |
|---|---|
| `evals/evals.json` | `{"skill_name", "evals": [{id, prompt, expected_output, files, expectations}]}` |
| `evals/eval_set.json` | `[{"query", "should_trigger"}]` |

Both keys are expected on each case: `expectations` is the convention's name,
`assertions` is what external runners read from the same path. Writing only one
of them means one reader grades nothing, silently.

`files` entries are documented as skill-root-relative (`evals/files/x`). Only
that skill-root-relative form is accepted. An evals-relative reference such as
`files/x` is a `FILE_PATH_BASE` error.

## `validate_evals.py`

Structural check. No model, no network. Run it before any eval run.

```bash
python3 <author-skill>/scripts/validate_evals.py                    # skills in the current project
python3 <author-skill>/scripts/validate_evals.py retrospective      # one skill by name
python3 <author-skill>/scripts/validate_evals.py /path/to/skill     # one skill by path
python3 <author-skill>/scripts/validate_evals.py --root /some/project
python3 <author-skill>/scripts/validate_evals.py --require-assertions
python3 <author-skill>/scripts/validate_evals.py --json
```

Exit `0` clean, `1` errors, `10` warnings only.

Codes worth knowing: `NO_EXPECTATIONS` (nothing to grade), `NO_ASSERTIONS_MIRROR`
(one reader would grade nothing), `MISSING_FILE`, `MISSING_TRIGGER_SET`,
`THIN_POSITIVES`/`THIN_NEGATIVES` (fewer than three per side), `FILE_PATH_BASE`.

## `run_trigger_evals.py`

The question: given only the roster a harness keeps in context, does the model
load the right skill, and stay quiet on the near-misses? That is the description
being tested, not the skill body.

```bash
python3 <author-skill>/scripts/run_trigger_evals.py --dry-run                     # no network
python3 <author-skill>/scripts/run_trigger_evals.py --model gpt-4o-mini           # all skills in the project
python3 <author-skill>/scripts/run_trigger_evals.py --model gpt-4o-mini retrospective
python3 <author-skill>/scripts/run_trigger_evals.py --model X --root /some/project
python3 <author-skill>/scripts/run_trigger_evals.py --model X --json              # artifacts
```

Needs `--base-url` or `$OPENAI_BASE_URL`, and a key in `$OPENAI_API_KEY`
(override with `--api-key-env`). Any OpenAI-compatible endpoint works.

One call per query, so `--limit N` gives a cheap first pass. Exit `10` on any
mismatch.

**Human-invoked skills** (`disable-model-invocation: true`) are left out of the
roster. A harness never offers them to the model, so their positives are
reported as not router-testable rather than scored and failed. Their near-misses
are still scored: a model that picks one has bypassed the human gate.

## `skillforge_evals.py`

Translates SkillForge-style evals into the convention above, for skills
authored with its pipeline.

```bash
python3 <author-skill>/scripts/skillforge_evals.py <skill-dir> --dry-run
python3 <author-skill>/scripts/skillforge_evals.py <skill-dir>
```

Reads SkillForge-format evals (its `scenarios/*.md` with `task`, `baseline_failure`, `assertions`, `runs`, plus its `triggers.json`). Writes `evals/evals.json` and `evals/eval_set.json`.

Three things it does that are not obvious:

- `runs: N` becomes N sibling cases. Neither schema has a repeat count.
- `baseline_failure` becomes a negated expectation. It is **not** copied into
  `expected_output`: that field describes the good outcome, and a judge reading
  bad behavior there treats it as the target.
- Source files are left in place so a re-run works.

## `test_evals_tools.py`

```bash
python3 <author-skill>/scripts/test_evals_tools.py
```

Each case builds a throwaway skill tree and asserts on exit code plus finding
codes. The scoring cases import `run_trigger_evals` and inject a fake model, so
the suite never touches the network.

## Related

- `github.com/anthropics/skills` — `skill-creator`, the original eval loop
- `github.com/tripleyak/SkillForge` — authoring pipeline with a baseline gate
  (the testing-and-evals doc in that repo is the part worth reading)
- `github.com/darkrishabh/agent-skills-eval` — a neutral runner, but it reads
  `assertions` from `evals/evals.json`
- `github.com/NVIDIA/SkillEvaluator` — static gates, security scan, and a
  `harness-check` that reports whether a harness will even load a skill
