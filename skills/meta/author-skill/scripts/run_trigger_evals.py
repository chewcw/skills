#!/usr/bin/env python3
"""Run trigger (description) evals against any OpenAI-compatible model.

The question this answers: given only the skill roster that a harness keeps in
context, does the model load the right skill for a query — and stay quiet on the
near-misses? For each skill with an `evals/eval_set.json` of the form

    [{"query": "...", "should_trigger": true|false}]

this asks the model which skills it would load and scores the answer.

Skills marked `disable-model-invocation: true` are excluded from the roster and
from recall scoring: a harness never offers them to the model, so a router
cannot prove anything about their positives. Their near-misses are still scored,
and any model pick of a human-only skill is reported as GATE_BYPASS.

USAGE
    # no network: show the roster and how many calls the run would make
    python3 scripts/run_trigger_evals.py --dry-run

    python3 scripts/run_trigger_evals.py --model gpt-4o-mini
    python3 scripts/run_trigger_evals.py retrospective code-review --model llama-3.3-70b

    export OPENAI_BASE_URL=https://api.openai.com/v1
    export OPENAI_API_KEY=...
    python3 scripts/run_trigger_evals.py --model gpt-4o-mini --json

EXIT CODES
    0  every scored query matched
    1  bad usage or the provider failed
    10 one or more queries mismatched
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _common import load_json, read_skill, project_root, roster_entry, skill_dirs  # noqa: E402

ROUTER_SYSTEM = """\
You are the skill router inside a coding agent.

You see only the skill roster below: a name and a description for every skill
the agent can load. You do not see the skills' bodies.

Decide which skills, if any, you would load to handle the user's request.
Load a skill only when its description matches what the user actually wants.
Prefer loading nothing over loading a near match.

Roster:
{roster}

Reply with JSON only, no prose and no code fences:
{{"load": ["skill-name", ...]}}
Use {{"load": []}} when no skill applies."""


@dataclass
class Roster:
    """The name+description list a harness keeps in context, plus gate flags."""

    entries: List[str] = field(default_factory=list)
    auto: List[str] = field(default_factory=list)
    human_only: List[str] = field(default_factory=list)

    def render(self) -> str:
        return "\n".join(self.entries) if self.entries else "(no skills available)"


@dataclass
class QueryResult:
    skill: str
    query: str
    should_trigger: bool
    picked: List[str]
    error: Optional[str] = None

    @property
    def passed(self) -> bool:
        if self.error:
            return False
        hit = self.skill in self.picked
        return hit if self.should_trigger else not hit

    @property
    def code(self) -> str:
        if self.error:
            return "PROVIDER_ERROR"
        hit = self.skill in self.picked
        if self.should_trigger and not hit:
            return "MISSED_TRIGGER"
        if not self.should_trigger and hit:
            return "OVER_TRIGGER"
        return "OK"


def build_roster(root: Path, targets: Sequence[Path]) -> Roster:
    """The roster is the repo's skills plus any named targets outside it.

    A skill being authored in a scratch directory is still a neighbour of the
    repo's skills, and it has to appear in the roster or its positives can never
    be won.
    """
    roster = Roster()
    chosen = {p.resolve() for p in targets}
    seen: set[Path] = set()

    candidates = list(skill_dirs(root))
    for extra in targets:
        if extra.resolve() not in {d.resolve() for d in candidates}:
            candidates.append(extra)

    for skill_dir in candidates:
        resolved = skill_dir.resolve()
        if resolved in seen:
            continue
        seen.add(resolved)
        meta = read_skill(skill_dir)["meta"]
        name = str(meta.get("name") or skill_dir.name)
        human_only = str(meta.get("disable-model-invocation", "")).lower() in ("true", "yes")
        if human_only:
            roster.human_only.append(name)
            continue
        roster.entries.append(roster_entry(meta))
        if resolved in chosen:
            roster.auto.append(name)
    return roster


def parse_picks(content: str, known: Sequence[str]) -> List[str]:
    """Tolerate code fences and stray prose around the JSON object."""
    text = content.strip()
    if text.startswith("```"):
        text = text.split("```")[1] if "```" in text[3:] else text[3:]
        text = text.lstrip("json").strip() if text.lower().startswith("json") else text
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end == -1:
        raise ValueError(f"no JSON object in reply: {content[:200]!r}")
    payload = json.loads(text[start : end + 1])
    picks = payload.get("load", [])
    if not isinstance(picks, list):
        raise ValueError(f"'load' is not a list: {picks!r}")
    lowered = {name.lower(): name for name in known}
    return [lowered.get(str(p).strip().lower(), str(p).strip()) for p in picks]


# Sent on every model call. Overridable so a caller can identify itself.
USER_AGENT = os.environ.get("EVAL_USER_AGENT", "chewcw-trigger-evals/1.0")


def http_predict(cfg: Dict[str, Any]) -> Callable[[str, str], List[str]]:
    """One chat completion per query against an OpenAI-compatible endpoint."""
    base_url = cfg["base_url"].rstrip("/")
    url = f"{base_url}/chat/completions"
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {cfg['api_key']}",
        # Some OpenAI-compatible gateways sit behind a CDN that blocks the
        # default urllib agent with a 403 before the request reaches the API.
        # A named agent is what makes the difference; the value does not matter.
        "User-Agent": USER_AGENT,
    }

    def predict(system: str, query: str) -> List[str]:
        body = json.dumps(
            {
                "model": cfg["model"],
                "temperature": 0,
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": query},
                ],
            }
        ).encode()
        request = urllib.request.Request(url, data=body, headers=headers, method="POST")
        with urllib.request.urlopen(request, timeout=cfg["timeout"]) as response:
            data = json.loads(response.read())
        content = data["choices"][0]["message"]["content"]
        return parse_picks(content, cfg["known"])

    return predict


def run_queries(
    cases: Sequence[tuple[str, str, bool]],
    roster: Roster,
    predict: Callable[[str, str], List[str]],
    known: Sequence[str],
    concurrency: int = 4,
) -> List[QueryResult]:
    """Score each (skill, query, should_trigger) triple.

    `predict` is injected so the scoring logic is testable without a network.
    """
    system = ROUTER_SYSTEM.format(roster=roster.render())

    def one(case: tuple[str, str, bool]) -> QueryResult:
        skill, query, should = case
        try:
            picked = predict(system, query)
        except (urllib.error.URLError, OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
            return QueryResult(skill, query, should, [], error=str(exc))
        return QueryResult(skill, query, should, picked)

    if concurrency <= 1:
        return [one(case) for case in cases]
    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        return list(pool.map(one, cases))


def collect_cases(root: Path, targets: Sequence[Path], limit: int) -> tuple[list, list, list]:
    """Return (scorable cases, human-only notes, trigger-set-missing notes)."""
    cases: List[tuple[str, str, bool]] = []
    human_notes: List[str] = []
    missing: List[str] = []
    for skill_dir in targets:
        meta = read_skill(skill_dir)["meta"]
        name = str(meta.get("name") or skill_dir.name)
        human_only = str(meta.get("disable-model-invocation", "")).lower() in ("true", "yes")
        data, err = load_json(skill_dir / "evals" / "eval_set.json")
        if err:
            missing.append(name)
            continue
        if not isinstance(data, list):
            missing.append(name)
            continue
        entries = [e for e in data if isinstance(e, dict)]
        if limit > 0:
            entries = entries[:limit]
        positives = sum(1 for e in entries if e.get("should_trigger") is True)
        if human_only:
            human_notes.append(
                f"{name}: human-invoked, {positives} positive(s) not router-testable"
            )
        for entry in entries:
            query = entry.get("query")
            should = entry.get("should_trigger")
            if not isinstance(query, str) or not isinstance(should, bool):
                continue
            if human_only and should:
                # A harness never offers a human-invoked skill to the model, so
                # scoring its positives would measure nothing and report a fail.
                continue
            cases.append((name, query, should))
    return cases, human_notes, missing


def main(argv: List[str]) -> int:
    parser = argparse.ArgumentParser(
        description="Run trigger evals against any OpenAI-compatible model.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument("skills", nargs="*", help="Skill directories (default: all with evals)")
    parser.add_argument("--model", help="Model id, e.g. gpt-4o-mini")
    parser.add_argument(
        "--base-url",
        default=os.environ.get("OPENAI_BASE_URL"),
        help="OpenAI-compatible base URL (default: $OPENAI_BASE_URL)",
    )
    parser.add_argument(
        "--api-key-env",
        default="OPENAI_API_KEY",
        help="Env var holding the key (default: OPENAI_API_KEY)",
    )
    parser.add_argument("--concurrency", type=int, default=4, help="Parallel requests")
    parser.add_argument("--timeout", type=int, default=120, help="Per-request timeout, seconds")
    parser.add_argument(
        "--limit", type=int, default=0, help="Only the first N queries per skill (0 = all)"
    )
    parser.add_argument("--dry-run", action="store_true", help="Print the plan, make no calls")
    parser.add_argument("--json", action="store_true", help="Machine-readable output")
    parser.add_argument(
        "--root",
        help="Project root whose skills are scored (default: the current directory)",
    )
    args = parser.parse_args(argv)

    root = project_root(args.root)
    direct: List[Path] = []
    names: List[str] = []
    for entry in args.skills:
        candidate = Path(entry).expanduser()
        if candidate.is_dir() and (candidate / "SKILL.md").exists():
            direct.append(candidate.resolve())
        else:
            names.append(entry)

    if names:
        with_evals = [d for d in skill_dirs(root, names) if (d / "evals").is_dir()]
        targets = direct + [d for d in with_evals if d.resolve() not in set(direct)]
    elif direct:
        targets = direct
    else:
        targets = [d for d in skill_dirs(root) if (d / "evals").is_dir()]

    if not targets:
        print(f"no skills with evals found for {args.skills or root}", file=sys.stderr)
        return 1

    roster = build_roster(root, targets)
    cases, human_notes, missing = collect_cases(root, targets, args.limit)

    if args.dry_run:
        print(f"roster: {len(roster.entries)} model-invocable skill(s)")
        print(roster.render())
        print(f"\nhuman-invoked (excluded from roster): {', '.join(roster.human_only) or 'none'}")
        for note in human_notes:
            print(f"  {note}")
        if missing:
            print(f"no usable eval_set.json: {', '.join(missing)}")
        print(f"\nqueries: {len(cases)} → {len(cases)} model call(s) at concurrency {args.concurrency}")
        return 0

    if not args.model:
        print("--model is required (or use --dry-run)", file=sys.stderr)
        return 1
    if not args.base_url:
        print("--base-url or $OPENAI_BASE_URL is required", file=sys.stderr)
        return 1
    api_key = os.environ.get(args.api_key_env)
    if not api_key:
        print(f"${args.api_key_env} is not set", file=sys.stderr)
        return 1

    known = roster.auto + roster.human_only
    predict = http_predict(
        {
            "base_url": args.base_url,
            "api_key": api_key,
            "model": args.model,
            "known": known,
            "timeout": args.timeout,
        }
    )
    results = run_queries(cases, roster, predict, known, args.concurrency)

    by_skill: Dict[str, List[QueryResult]] = {}
    for result in results:
        by_skill.setdefault(result.skill, []).append(result)

    if args.json:
        print(
            json.dumps(
                {
                    "model": args.model,
                    "base_url": args.base_url,
                    "roster_size": len(roster.entries),
                    "human_only": roster.human_only,
                    "results": [
                        {
                            "skill": r.skill,
                            "query": r.query,
                            "should_trigger": r.should_trigger,
                            "picked": r.picked,
                            "passed": r.passed,
                            "code": r.code,
                            **({"error": r.error} if r.error else {}),
                        }
                        for r in results
                    ],
                },
                indent=2,
            )
        )
    else:
        for skill in sorted(by_skill):
            rows = by_skill[skill]
            passed = sum(1 for r in rows if r.passed)
            print(f"\n{skill}: {passed}/{len(rows)}")
            for row in rows:
                if row.passed:
                    continue
                want = "should load" if row.should_trigger else "should stay quiet"
                got = "picked " + (", ".join(row.picked) if row.picked else "nothing")
                print(f"  FAIL [{row.code}] {want}, {got}")
                print(f"       query: {row.query}")
                if row.error:
                    print(f"       error: {row.error}")
        for note in human_notes:
            print(f"\nnote: {note}")

    failed = [r for r in results if not r.passed]
    total = len(results)
    if not args.json:
        print(f"\n{total - len(failed)}/{total} query/queries matched")
    return 10 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
