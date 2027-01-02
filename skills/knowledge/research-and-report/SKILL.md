---
name: research-and-report
description: Research a topic and write a short evidence-backed report. Use when the user says research, deep research, survey, compare options, market scan, literature review, due diligence, or write a report with sources. Does outline first, then deep search, then report with confidence levels. Proceeds as written at ordinary scope. Asks only when scope or cost is plainly large.
compatibility: Requires ai-path via uvx. Run with uvx --from chewcw-ai-path@latest ai-path
---

# Research and report

## Defaults

Every question here names one default, marked `[default]` on one option.
Silence takes it. So does a run with no human present.
Say which default you took, and why, in one line.
A gate that decides whether work proceeds defaults to no.
A default never publishes, deletes, tags, merges, or rewrites shared history.

Research a topic in two passes and write a report people can audit. First pass defines scope. Second pass gathers evidence. Last step turns evidence into a report with sources and open gaps.

**Where the research directory comes from.** Run `uvx --from chewcw-ai-path@latest ai-path research`.

## When to use

Use this skill when:

- User asks to research, survey, compare, or review a topic
- User needs market, tech, academic, or competitor context for a choice
- User wants a report with sources, not just a summary

Do not use when:

- User asks for one quick fact or one quick lookup, just answer directly
- User asks about code in this repo, use study-codebase instead
- User asks for a polished shareable doc from existing text, use markdown-report-reader instead

## Inputs

Proceed on the defaults below at ordinary scope and cost. Ask only when the scope or cost is plainly large. Usually you can infer the rest.
State: `Took <pick> because <reason>. Reply <other option> to change it.` With no human, put that line in the report.

- Topic: what to research, in one line
- Time range: last 6 months, since 2024, or no limit, default is no limit
- Depth: light skim, standard, or deep, default is standard
- Output dir: default is `<research-dir>/{topic-slug}/`

If topic is vague, ask one scoping question with your best guess attached, then proceed. Do not stall.
A vague topic takes one guess-attached question and then proceeds.
Do not stall for a second scoping round.

## Workflow

### Phase 0: frame the question

Write down in 4 lines before any search:

- Question: what choice or query this research serves
- Scope: what is in, what is out
- Sources that count: docs, papers, code, news, forums
- Freshness: how recent sources must be

Proceed with the frame as written at ordinary scope and cost. Ask only when the scope or cost is plainly large. Report the bounds and any changes in the final report.

Default: proceed with the frame as written.

### Phase 1: outline

Build two files in the output dir (`<research-dir>/{topic-slug}/`):

`outline.yaml`:

```yaml
topic: Short topic name
items:
  - name: Thing to research
    kind: product, paper, company, approach
    why: One line on why it belongs
execution:
  batch_size: 3
  output_dir: <research-dir>/{topic-slug}/results
```

`fields.yaml`: field groups and what to collect per item. Keep it small. Example groups are basic info, technical detail, evidence, limits.

```yaml
basic_info:
  - name
  - release_date
  - source_url
evidence:
  - key_claim
  - supporting_source
  - confidence
```

Show both files to the user. Proceed with the scope and outline as written at ordinary scope and cost. Ask only when the scope or cost is plainly large. Report the bounds and any changes in the final report.

### Phase 2: deep research

For each item in `outline.yaml`:

1. Run 2 to 4 varied searches with `web_search`. Vary the angle. Prefer one query for docs, one for discussion, one for recent news.
2. Open top hits with `fetch_content`. Read enough to support or reject each claim.
3. Save one JSON per item in `<research-dir>/{topic-slug}/results/{item-slug}.json`. Include all fields from `fields.yaml`.
4. Mark weak facts. If a value is unsure, add `[uncertain]` to the value and list the field in an `uncertain` array at the end of the JSON.

Skip items already done if you rerun. Report count done, count failed, and count uncertain at the end.

Search rules:

- Get current date first for time checks.
- Read past the first results. Useful detail is often lower down.
- Note dates, versions, and context for each fact.
- Keep links for every key claim.

### Phase 3: report

Write `<research-dir>/{topic-slug}/report.md`. Structure:

- Title and date
- Summary: 3 to 6 sentences, what was asked, what was found, what to do next
- Table of contents with links to each item
- Findings per item, grouped by field category from `fields.yaml`
- Comparison table when items compete
- Gaps and limits: what was not verified, where sources disagree
- Sources: full link list

Rules for the report:

- Cover every item and every field. Skip values marked `[uncertain]` in the body, list them under gaps.
- Put extra fields found during research under Other info.
- Keep table cells short. Move long detail to prose.
- State the report date and source cutoff.
- Name the scope bounds and any changes in the report summary.

## Source tiers and confidence

Rank each source:

- Tier 1: primary. Official docs, specs, source code, raw data, peer reviewed paper.
- Tier 2: trusted secondary. Reputable press, analyst report with method, maintainer post.
- Tier 3: community. Blogs, forums, Stack Overflow, Reddit, social posts.
- Tier 4: unverified. Single claim with no source, AI summary, stale copy.

Claim rules:

- Key claims need 2 independent sources.
- Tier 1 beats Tier 2 beats Tier 3 beats Tier 4 when sources disagree.
- Prefer newer source for fast moving topics. Prefer primary source for facts.
- If conflict cannot be resolved, show both and mark as unresolved.

Confidence per claim:

- High: 2 or more Tier 1 or Tier 2 sources agree, fresh, direct evidence.
- Medium: one strong source, or two weaker sources agree.
- Low: single weak source, old source, indirect evidence, or conflict.

Label confidence next to key claims. Do not hide it.

## Quality check

Before you deliver, check:

- [ ] Phase 0 question and scope are written down
- [ ] Outline and fields proceeded as written, unless plainly large
- [ ] Every item has a JSON file with all fields or a stated reason
- [ ] Uncertain values carry `[uncertain]` and appear in the `uncertain` array
- [ ] Key claims have 2 sources or are marked low confidence
- [ ] Report covers all items, skips uncertain values in the body, lists gaps
- [ ] Sources section links every key claim
- [ ] No invented cites, dates, numbers, or quotes

If a check fails, fix it or name it as a gap in the report. Do not guess.

## Output

Default layout:

```
<research-dir>/{topic-slug}/
  outline.yaml
  fields.yaml
  results/
    {item-one}.json
    {item-two}.json
  report.md
```

Report what was made, key findings in 5 lines or less, and known gaps. Offer next steps: add items, go deeper on one item, or hand the Markdown to markdown-report-reader for a styled HTML reader.

## Next skill

- If the research settles scope or order for a whole system: `project-roadmap` - pass the report. It owns the definition, requirements, and release order.
- If the `project-roadmap` skill is not installed, stop. Hand the report to the human.
