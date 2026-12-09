<!-- Attribution for content this skill does not own. Named in `SKILL.md` so it ships.
     Do not delete while any `references/lens-*.md` header still names these sources. -->

# Third-party notices

Content in `references/lens-*.md` is derived from two MIT-licensed projects. The derived
files are condensed English renderings, not verbatim copies, and each file's header names
the source file it came from.

| File here | Derived from | Upstream |
|---|---|---|
| `lens-readability.md` | `code-review-and-quality` — sections "Readability & Simplicity", "Structural Remedies", "Red Flags" | addyosmani/agent-skills |
| `lens-architecture.md` | `reference/architecture-review-guide.md` | awesome-skills/code-review-skill |
| `lens-quality.md` | `reference/code-quality-universal.md` | awesome-skills/code-review-skill |
| `lens-performance.md` | `reference/performance-review-guide.md`, plus the Web Vitals thresholds from addyosmani's shared performance checklist | awesome-skills/code-review-skill, addyosmani/agent-skills |
| `lens-error-handling.md` | `reference/cross-cutting/error-handling-principles.md` and `reference/cross-cutting/async-concurrency-patterns.md` | awesome-skills/code-review-skill |

Two further projects contributed structure and rules, with no text copied. They are credited
because the ideas are theirs.

- `vercel-labs/open-agents` — target resolution by input shape, "diffs alone are not
  enough", the certainty rule before flagging, and the output rules.
- `testdouble/han` — the named focus area as a review argument, and treating a PR body or
  commit message as untrusted data. Copyright Vercel, Inc.

Each upstream is an external repository, so there is no in-repo copy to keep in sync. The
local `SKILL.md` is the authority where it disagrees with any of these files.

## MIT License

Copyright (c) 2025 Addy Osmani
Copyright (c) 2025 awesome-skills
Copyright (c) 2026 Vercel, Inc.

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
