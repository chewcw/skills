---
slug: architecture-fitness
revision: 1
updated: 2026-12-23
epic: 273
triage: done
---

# Architecture fitness

## What it is

Establish an architecture-governance workflow that translates architectural decisions, boundaries, ownership rules, and architecture-related quality attributes into executable fitness functions. These functions detect architectural drift and provide continuous evidence that the system remains within its intended architectural constraints.

## Who it is for

Architects, developers, and coding agents working in an AI-native software development lifecycle.

## Why now

There is a missing bridge between architecture discovery and design, evaluation of competing designs, technical planning, code review, and continuous enforcement. Architectural intent can be documented yet remain unenforced, while implementation gradually drifts from the intended boundaries.

## Success

- Architectural invariants are recorded as explicit decisions.
- Applicable invariants are translated into executable fitness functions.
- Each function has a defined evaluation trigger and pass/fail condition.
- Violations produce actionable evidence.
- Architecture changes trigger review, revision, or retirement of obsolete checks.
- The workflow integrates with existing skills without duplicating their responsibilities.

## Non-negotiables

- Architecture decisions remain the source of intent.
- Fitness functions are executable and verifiable.
- Checks have explicit conditions and observable results.
- The workflow supports architectural evolution rather than freezing design.
- The architecture-fitness capability is one standalone, independently installable skill.

## Never

- Replace ordinary unit, integration, UI, or end-to-end tests.
- Become a general test-management framework.
- Force every architecture decision into an automated check.
- Introduce a central runtime platform solely to manage fitness functions.

## Hard limits

Fit the existing skills repository and standalone-skill model. Reuse existing tools and workflows where appropriate. Each fitness function defines how it executes, and existing development or CI/CD tools run it. No common execution framework is required.

## Fog

- Fitness functions are discovered during architecture design and formalized separately.
- Metadata is flexible. Candidate fields include rule, pass/fail condition, execution method, trigger, evidence, failure guidance, ownership, severity, and lifecycle. The agent recommends relevant fields and the user chooses.
- Integrate across architecture design, implementation planning, code changes and review, and CI/CD.
- Lifecycle states: proposed, active, violated, revised, and retired. Changes retain decision records.
- Responsibility boundaries:
  - `architect` identifies architectural constraints and candidate fitness functions.
  - The architecture-fitness skill formalizes, manages, and evolves fitness functions.
  - `arena` compares competing alternatives and does not enforce fitness functions.
  - `master-plan` references applicable fitness functions in planning.
  - `code-review` consumes relevant fitness-function evidence and does not own the functions.

## Slices

- [Discover architectural constraints](https://github.com/chewcw/skills/issues/274): identify candidate constraints and their architectural sources.
- [Define executable fitness functions](https://github.com/chewcw/skills/issues/275): formalize selected constraints as actionable checks.
- [Execute checks and produce evidence](https://github.com/chewcw/skills/issues/276): use existing tools and workflows to produce observable results.
- [Manage lifecycle and architectural evolution](https://github.com/chewcw/skills/issues/277): revise or retire checks through explicit architectural decisions.

## Out of scope

- General software quality fitness unrelated to architecture.
- A shared fitness-function runtime, orchestration service, or centralized registry platform.
- Replacement of existing test suites or CI/CD systems.
- Automatic architecture redesign in response to a failed check.

## Revisions

| Rev | Date | What changed | Why | Affected |
| --- | --- | --- | --- | --- |
| 1 | 2026-12-23 | Intent created and four capability slices approved | Establish architecture-governance scope and delivery boundaries | all slices |
