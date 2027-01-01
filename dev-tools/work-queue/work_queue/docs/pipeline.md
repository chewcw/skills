# The pipeline

The only place the label vocabulary is described. A skill prints this with `work-queue docs`
instead of restating it: duplicated label rules are how the old drift started.

## The chain

```
intent  →  scope  →  spec  →  approve  →  plan  →  build
```

Five artefacts, each in a file:

| Rung | Artefact | Path |
|---|---|---|
| intent | product intent, one copy | `.ai/intent/<slug>.md` |
| scope | a slice, on the issue | issue body: `## Outcome`, `## Boundary`, plus linked `blocked_by` edges |
| spec | the change, in full | `.ai/specs/YYYY-MM-DD-HHMMSS-<topic>-design.md` |
| approve | the recorded human yes | the approval marker comment on the issue |
| plan | the run, split into tasks | `.ai/plans/YYYY-MM-DD-HHMMSS-<name>/00-index.md` + `SEAL.sha256` |
| build | code and a PR | the repository |

Other artefacts live outside the queue and never move a label:

| Artefact | Path | Owner |
|---|---|---|
| retro lesson | `.ai/retros/YYYY-MM-DD-HHMMSS-<slug>.md` | `retrospective` writes, `intent-to-scopes` Phase D reads |
| un-tracked capture, waiting for a tracker | `.ai/inbox/YYYY-MM-DD-HHMMSS-<slug>.md` | `capture` writes, `work-queue promote` drains |
| rejected idea, one file per concept | `.ai/out-of-scope/<concept>.md` | `work-queue close --reason wontfix` and `work-queue record-out-of-scope` write |
| shaped idea, no commitment | `.ai/ideas/<name>.md` | `idea-refine` |
| handoff pack for another team | `docs/plan/YYYY-MM-DD-HHMMSS-<initiative>/` + `pack.json` + `SEAL.sha256` | `master-plan`, sealed and read-only. Derived tickets from a sealed pack enter the queue through `pack-to-issues`. |
| inline spec-and-plan, no tracker | `.ai/inline/YYYY-MM-DD-HHMMSS-<slug>.md` | the entry gate in `test-driven-development` writes it; a later filed spec may absorb it |
| ADR or decision note | `docs/decisions/` or project ADR folder | `documentation-and-adrs` |

This file owns the rules. Entry routing lives in each skill description plus Route Instead blocks.

## Labels

| Label | Meaning | Who acts next |
|---|---|---|
| `agent:spec` | Scope settled; write the spec | agent |
| `human:approve` | Ready spec published; a human approves it | human |
| `agent:plan` | Spec passed the readiness gate; write the plan | agent |
| `agent:build` | Plan exists and is sealed; implement it | agent |
| `human:triage` | A human decides where this enters | human |
| `human:info` | Waiting on the reporter to answer | human |
| `human:question` | An open question; no answer yet, nothing to build | human |
| `kind:epic` | Epic; a container that indexes its scopes | — (type axis) |
| `kind:intent` | The old container kind; open parents are retagged to `kind:epic` | — (type axis) |
| `kind:bug` | A defect: something is wrong | — (type axis) |
| `kind:feature` | A wanted change: new behaviour or capability | — (type axis) |
| `kind:task` | A chore: upkeep with no new behaviour | — (type axis) |
| `priority:urgent` | Everything else stops; the next claim is this | — (urgency axis) |
| `priority:high` | The next thing after any in-flight urgent item | — (urgency axis) |
| `priority:normal` | Scheduled work chosen by an explicit value; the CLI never fills a priority | — (urgency axis) |
| `priority:low` | Worth doing, pleasantly never | — (urgency axis) |

Rules:

- **Exactly one queue label** on every open work item.
- **The epic is exempt.** An issue carrying `kind:epic` is a container, not a queue item: it has no queue label, and it never appears in `list --stage`. An intent-sourced epic keeps one frozen comment per revision in its thread.
- **`kind:intent` is the old container kind.** It grants no exemption. `verify` reports an open parent still carrying it as V18. A human retags that parent with `work-queue kind --issue N --to kind:epic`. No agent hand-labels it.
- **At most one `kind:` label**, independent of the queue axis.
- **At most one `priority:` label**, independent of both other axes. `priority` removes the
  previous value before adding the new one, so changing the answer is one command.
- **A missing priority stops an agent landing.** `create`, `move`, and
  `publish-spec --new` refuse an `agent:` landing with no priority. `publish-spec --new requires --kind and --priority`. `publish-spec --issue` reads the labels and accepts flags only for missing labels. Every missing or conflicting value stops before a write. The refusal names the
  fix. `verify` still reports it as V14 for any open issue carrying an `agent:` label
  (legacy or hand-labelled drift).
- **The tool never fills one in.** An absent priority stays absent until a skill or a human
  writes it. A default applied in code would make a chosen value indistinguishable from an
  unchosen one.
- **`list` orders the frontier by priority**, urgent first, then by issue number so two items
  of equal priority have a stable order. It orders what is already unblocked and never
  promotes an issue with an open linked blocker.
- **A blocked issue cannot enter the spec or plan rung.** The gate refuses an open-blocker
  issue on `move` to `agent:spec` or `agent:plan`. It also refuses on `publish-spec --issue`,
  on `revise-spec`, on `approve-spec`, and on `claim` with a named issue at either rung. A blocker is
  an open linked `blocked_by` dependency. Linked edges are the only dependency source.
  The refusal exits 1 and names each open blocker and the fix: wait, or close
  the blocker. A failed blocker read exits 2 and writes nothing.
- **No `reconcile` repair.** Setting a priority is a scheduling judgement, which `reconcile`
  cannot make. It leaves the finding standing, as it does for a missing kind.
- **Exactly one kind on queued work.** An issue carrying an `agent:` label carries one of
  `kind:bug`, `kind:feature`, `kind:task`. A `human:triage`, `human:info` or `human:question`
  issue may carry none until a human decides what the work is.
- **The kind is set once, by `work-queue kind`.** It is not a scratch note: `move` refuses a
  rung without one, so a missing kind stops the item instead of travelling with it.
- **A missing kind is drift.** `verify` reports it as V12 for any open issue carrying an
  `agent:` label. `reconcile` leaves it alone: deciding what the work is needs a human, and
  a guessed kind is worse than a reported gap.
- **The inbox keeps the kind.** A capture written with no tracker reachable records `kind:`
  in its frontmatter. `work-queue promote` applies it at creation, so the answer survives the
  wait. A capture without the key still promotes, untyped, at `human:triage`.
- **No queue label on a closed issue.**
- **One edit per swap.** Queue moves, kind changes, priority changes, and deferred closes add and remove labels in one `gh issue edit` call. No observer sees two values on one axis.
- **Ensure creates absent labels only.** A move lists the repo labels once and creates the missing ones. `init` recreates the whole vocabulary.
- **A move prints phase timings.** `WORK_QUEUE_MOVE_BUDGET_SECONDS` defaults to 120 seconds. A move over budget stops before the next phase and exits 3.
- `deferred` is not a queue label. It marks a closed issue as "later" rather than
  "never", because GitHub records both as `not planned`. `work-queue icebox` lists them.
  Reaching it never requires `init`, because the close path creates the label on first
  use.
- **The approval rule.** `publish-spec` lands at `human:approve`. Only `approve-spec` records the human yes. An edited spec invalidates the old approval.
- No `spec` label: reaching `human:approve` already proves a spec exists. Reaching `agent:plan` proves its approval too.
- **Extra labels are metadata.** A repo commits `.work-queue/labels.txt` with one extra label per line. Blank lines and `#` comment lines are ignored. When that file exists, it replaces `QUEUE_EXTRA_LABELS`. `verify` accepts labels on the effective list. It still reports labels outside the list. `QUEUE_LABELS_FILE` overrides the file path.
- **Extra labels on create.** `create --label` accepts extra labels only from the effective list. An epic takes none. An issue parked at `human:question` or `human:info` takes none. Built-in `--label` values keep their current jobs. `publish-spec --label` accepts extra labels only from the effective list. A refusal there changes no issue. `init` names each configured label that GitHub lacks. It creates no project label.

## Edges

| From | To | Owner | The gate |
|---|---|---|---|
| ticket | `agent:spec` | `intent-to-scopes`, triage router | body has `## Outcome` + `## Boundary`, or a triage marker; one `kind:` label; no **ready** spec file names the issue yet (a draft may return here) |
| `agent:spec` | `human:approve` | `spec-from-issue` (AFK), or `spec-to-issue` after `grill-to-spec` (human-started) | spec file exists, has `## Problem Statement` + `## Success Criteria`, frontmatter `topic` + `status: ready`, `gate:` is not `failed`, and a `<!-- spec: … -->` marker comment is on the issue |
| `human:approve` | `agent:plan` | a human, through `approve-spec` | sync-clean; the newest approval marker matches topic, revision and hash; the login is not a bot; and no open blocker |
| `agent:plan` | `agent:build` | `writing-plans` | `--plan` is `<dir>/00-index.md`, the file exists, `SEAL.sha256` verifies, its `issue:` matches, and a `<!-- spec: … -->` marker is on the issue |
| `agent:build` | closed | `executing-plans` | `close --reason done` with `--pr` or `--branch` evidence |
| `agent:plan` | `agent:spec` | `reconcile` | the recovered file is a draft |
| `agent:build` | `agent:plan` | `reconcile`, or `executing-plans` and `subagent-driven-development` | the plan directory is gone, or `SEAL.sha256` does not verify |
| `agent:plan` | `human:approve` | `reconcile` | the newest approval marker is missing, stale, or from a bot login |
| any | `human:triage` | any | a non-empty `--reason` |
| any | `human:question` | any | a non-empty `--reason`; reached through `park` or `create --park` |
| `human:question` | `agent:spec`, `agent:plan` | triage router | the body holds `## Outcome` + `## Boundary`, written from the answer, plus one `kind:` label; the label alone is not an answer |
| `human:triage` | `agent:spec`, `human:approve`, `agent:plan` | triage router | a `<!-- triage: … -->` marker comment on the issue; a move to `agent:plan` also needs a valid approval marker |

Every edge into `agent:spec`, `human:approve`, or `agent:plan` also refuses an issue with an open blocker.

A `done` close on an item with a plan is gated. The caller names the landing proof: `--pr <n>` for a merged pull request, or `--branch <name> [--base <name>]` for a branch provably on the base (merged, rebased, or squashed with an exact patch match). Without proof the close exits 1 and changes nothing on the tracker. Closes with reason `wontfix`, `dup`, or `deferred` are not gated.

The landing gate runs before that proof matters. `finish-branch` runs the drift check before a merge or a PR hand-off, and `ship` runs it at PR creation. The check compares the spec base and touches against the landing target ref. A non-zero result blocks the landing. This gate adds no refusal to the close above.

The `close` command applies two containment rules. A close is refused with exit 1
while any linked child is still open. The refusal names the open child numbers
and changes nothing. After a close, each open parent whose children are all closed
closes in the same run with reason `done`. The parent comment adds one line that
all child issues are closed. A cascade close writes no out-of-scope file and adds
no `deferred` label. The walk stops at no parent, an already closed parent, a
parent with another open child, or a parent with a plan. A planned parent stays
open and the run names it. All reads happen before the first write, so a failed
read exits 2 and writes nothing. A dry run applies both rules, prints the same
close lines, and writes nothing.

`agent:build` needs a sealed plan, a published spec marker and a valid approval marker. That is the requirement "an implementation plan must exist for each spec", expressed as a check rather than a promise.

## Tracker writes

Every tracker write goes through this command. A skill never runs `gh` to create an issue,
comment on one, or rewrite a body: it calls `create`, `comment`, `edit-body`, `sync-spec`,
`publish-spec`, `recover-spec`, `chronicle` or `release`.
An edge between two issues goes through it as well:
`work-queue link --issue N --blocked-by M` records order.
`work-queue link --issue N --parent M` records containment.
`work-queue link --issue N (--blocked-by M | --parent M)` names both edge forms.

- **No blank content.** Every verb that takes a body refuses a missing, empty or
  whitespace-only file, and refuses a body with no heading.
- **No duplicate open title.** `create` refuses a title that an open issue already
  carries. It ignores letter case and repeated whitespace, and names the lowest
  matching issue with its URL. `--allow-duplicate` skips only the title comparison. A failed
  open-issue read exits 2 and creates nothing.
- **`url --issue N` prints the canonical issue URL.** It resolves the issue through the
  tracker and prints one `https://github.com/<owner>/<name>/issues/<N>` line. It writes nothing.
- **Every write is read back.** A label, a comment or a body that did not land exits 3.
- **A marker is never alone.** A comment whose only content is a marker renders as a blank
  bubble, so `comment --marker` refuses it.
- **One route, many revisions.** An issue carries at most one `<!-- triage: -->` marker. A
  spec may be revised, so a newer `<!-- spec: -->` replaces the effective spec and
  `recover-spec` prints the newest one. An identical repeat is not posted twice.
  `recover-spec --issue N --write` writes the newest spec back into the specs directory. It
  refuses when that issue already has a spec file, so one issue keeps one recovered file.
- **Where the spec lives.** `publish-spec` posts or places the marked spec and completes the route in the same command. `--new` puts the spec in the issue body and `--issue` posts it as a comment. `move --to agent:plan` accepts either form.
- publish-spec publishes a ready spec, records issue: and spec_in:, posts the triage marker, moves to human:approve, and appends the close-out line.
- approve-spec records the approval marker on the issue and moves it to agent:plan. `move` and `claim` at `agent:plan` refuse without a valid approval marker. The visible approval text is one line naming the approver. A successful approve also writes `approved: <login>` into the spec frontmatter. `approval-hash` prints the hash `approve-spec` will place in the marker and writes nothing.
- sync-spec rewrites the issue body from a body-published spec file. For a comment-published spec it posts one new marked comment when the newest marked comment differs. It changes no label or rung. A matching shape is a no-op success.
- verify-spec-sync --spec F [--outside-reason TEXT] hashes the local spec against the published text. It prints both SHA-256 hashes and exits 0 only when they match. It exits 1 on drift, on an unpublished spec, and on a missing marker. It writes nothing. A drift refusal names sync-spec as the fix.
- verify-slice --issue N --spec F --plan <dir>/00-index.md --branch B [--base REF] [--outside-reason TEXT] aggregates slice acceptance. It runs marker, seal, bump, sync-clean, and slice-commits predicates. It prints one pass or fail line per predicate and exits 0 only when all five pass. It writes nothing. An unreadable tracker read exits 2.
- chronicle posts one `<!-- chronology: step=<step> issue=<n> -->` entry for a must-post step inside a claim. Steps are `revalidate` and `plan-sealed`. A held claim is required from the caller. The entry copies attribution from the claim comment. A matching entry is a no-op success. Entries append only and change no label or rung.
- `revise-spec` records a human rejection of a ready spec. It sets `status: draft` and `gate: failed — rejected by human: <reason>`, posts one `<!-- spec-reject: topic=<topic> rev=<revision> -->` comment with the reason and the note that the previous plan no longer applies, moves the issue to `agent:spec`, and clears the assignee on that move. A retry posts no duplicate comment and leaves a new assignee in place.
- **A retry adopts its open issue.** `publish-spec --new` reads the open issues before it creates one. An open issue whose body equals the marked spec text is adopted when it is the only match, and two or more matches exit 1. The issue number is recorded in the spec file before labels attach, and a label failure exits 3 naming the retry command. A closed issue with the same body does not block a new one.
- `record-out-of-scope --spec F` appends every `never:` bullet from a spec Out of Scope section to its out-of-scope concept file, one file per concept. It writes no tracker state. A repeat run writes no duplicate.
- **An edge is written and read back.** `link` resolves the other issue's id on the
  tracker, posts the edge, and reads the edge back. With `--parent`, the id is the
  child's, the post lands on the parent, and the read-back lists its children.
  A write that did not land exits 3.
  The frontier does not move: `list` still hides an issue with an open linked blocker,
  and `link` writes no body line. Containment and order stay separate.
- **The spec lives in one directory.** `publish-spec` and `move --spec` refuse a file outside
  the directory `ai-path` owns. They also accept the main checkout's copy when a worktree
  resolves to it. `--outside-reason TEXT` accepts a file where it is and prints the reason.

## Frontmatter contract

The label is a cache of the artefacts. `verify` reads these fields, so both skills that write them must keep them:

| File | Fields |
|---|---|
| `.ai/specs/*.md` | `topic`, `status: ready`, `gate: passed`, `issue: <n>`, `intent: <slug>@<rev>` when an intent file exists, `approved: <login>` when the tracker approval marker is valid |
| `.ai/plans/*/00-index.md` | `issue: <n>`, `spec: <topic>` and `intent: <slug>@<rev>` when the upstream artefacts exist |

Missing or wrong frontmatter is not a style issue: `verify` reports V3/V4 and `reconcile` demotes the issue to `human:triage`, naming what it could not find.

One pair is drift on its own: `status: ready` under `gate: failed`. A spec file exists there, so the label cache agrees with an artefact, and the artefact says the run was refused. `verify` reports it as V11, `move --to agent:plan` refuses it, and `reconcile` will not promote it. That is the state a failed draft reaches when someone flips the status to get past a gate; the fix is to answer the recorded `gate:` line, not to edit the field.

A spec that is not `ready` is a draft wherever it sits. `agent:spec` is the rung that finishes it: `gate_scope` lets the issue back there when the spec naming it is not ready, and refuses only when it is.

The other side of the same coin: a spec that is `ready` and names no issue. Nothing in the label cache can see it, because there is no issue to look at, so `verify` reads the file and reports it as V13. `reconcile` prints the same line and applies no label, because publishing needs a `kind:` and a kind is a judgement about what the work is. `issue: none` records a design that was never meant to have a ticket: V13 skips it. `publish-spec` writes the number it used into `issue:` and `spec_in:` itself, so the file cannot come out of a publish still saying `issue: 0`.

## A revert

A revert is a report. A human decided the landed change was not up to par.

The landing claim is false, so the queue is wrong first. Reopen the item before any other move:

```bash
work-queue reopen --issue N --reason "reverted by <sha>"
```

`reopen` returns the item to `human:triage`. A revert commit names a PR title, not an issue
number. So the `--reason` text is the only link between the revert and the issue. Write the
sha in that line and nothing else.

Then route the cause:

| Cause | Spec | Route |
|---|---|---|
| the plan or the build was weak | unchanged, same `revision` | `agent:plan` |
| the design did not hold | `status: superseded`, or a revision bump | `agent:spec` |
| the need is gone | `status: superseded` | `close --reason wontfix` |
| not known yet | untouched | `human:triage` |

Rules:

- **Do not remove the spec file. Mark it.** A plan names its spec as `spec: <topic>@<rev>`.
  `verify` compares the two numbers. The file is also the record of why the change was tried.
- **A reverted spec is not `ready`.** A ready spec is plannable. A superseded or revised spec
  is not, so the item returns to `agent:spec`. That rung is where a spec gets edited.
- **A weak build is not a design change.** Do not bump `revision` for a bad build. Bump it
  only when a decision changes. The old plan then shows up as stale, which is the intended signal.

## One page

| Entry | Who acts | The move |
|---|---|---|
| Inbound issue you did not create | human | fail-closed Action → `human:triage`; `/skill:triage` → `move --to agent:spec` or `agent:plan` |
| Inbound issue routed to a rung | human | `triage` sets the priority in the same brief that carries the category, then `move` |
| Slices cut from an intent | agent | `intent-to-scopes` writes each slice's priority on the `create` call that writes its kind |
| Inbound request too big for one spec | human | stays `human:triage`, `route=intent`; runs `/skill:intent-to-scopes` |
| Inbound report too thin to verify | human | `park --to human:info --reason …`; reporter replies → `move --to human:triage` |
| A question with no answer yet ("is X feasible?") | human | `park --to human:question --reason …`, no kind and no spec. Answer arrives → write `## Outcome` + `## Boundary` into the body, `kind --issue N --to kind:feature`, then `move --to agent:spec`; answered "no" → `close --reason wontfix` |
| An idea you had | human | `/skill:intent-to-scopes` → epic `kind:epic` + tickets `agent:spec` |
| A finding outside the current task | agent | `/skill:capture` → issue parked at `human:triage`, nothing is decided. Without that skill: `gh issue create`, then `kind --issue N --to kind:bug`, then `park --to human:triage`, same shape |
| Spec rung | agent, or human + agent | `/skill:spec-from-issue` (AFK), or `/skill:grill-to-spec` then `/skill:spec-to-issue` (human-started), then `approve-spec --issue N --spec F` by a human |
| A finished spec with no issue | agent | `/skill:spec-to-issue` publishes it with work-queue publish-spec. The command records issue: and spec_in:, posts the triage marker, moves to human:approve, and appends the close-out line |
| A human rejects a ready spec | human | `revise-spec --issue N --spec PATH --reason TEXT` sets the draft and rejection gate line, posts the reason, and moves to `agent:spec` |
| Plan rung | agent | `/skill:writing-plans` → `move --to agent:build --plan F` |
| Build rung | agent | `/skill:executing-plans` → `close --reason done` with `--pr` or `--branch` evidence |
| A landed change was reverted | human | `reopen --reason "reverted by <sha>"`, then triage routes the cause: `agent:spec` to revise, `agent:plan` to rebuild, `close --reason wontfix` to drop it |
| Later, or reconsidered | human | `close --reason deferred` → `icebox` lists it → `reopen --reason …` brings it back to `human:triage` |
| Any drift | anyone | `verify`, then `reconcile` |

## Which skills start themselves

A skill is `disable-model-invocation: true` when a **human decision** starts it. It stays model-invocable when it is a step inside a flow another skill already began.

| Disabled (human types the command) | Invocable (an agent may reach for it) |
|---|---|
| `intent-to-scopes`, `grill-to-spec`, `triage`, `commit`, `finish-branch`, `dual-blind-review`, `master-plan` | `work-queue`, `capture`, `spec-from-issue`, `writing-plans`, `executing-plans`, `systematic-debugging`, `subagent-driven-development`, `test-driven-development`, `verify-completion`, `code-review`, `ship`, `retrospective`, `idea-refine`, `documentation-and-adrs` |

The back-half skills (`test-driven-development`, `verify-completion`, `code-review`) are steps
inside build flows: `executing-plans` and `subagent-driven-development` exit through
verification and review. `capture` is model-invocable because it makes no decision. It
files the finding and parks it at `human:triage`, where a human still has to route it. `ship` writes PR text and changelog only. It never runs tag, publish, or deploy without an explicit human request in the session. `retrospective` runs once after a merge or after a hard bug fix, called from `executing-plans`, `subagent-driven-development`, or `finish-branch`. `master-plan` is a side exit: it takes a requirement and returns a sealed pack in `docs/plan/`. It never writes to `.ai/plans` and never moves a queue label.

Side exits that never touch the queue: `master-plan` handoff, `idea-refine` shaping, `documentation-and-adrs` notes. The entry gate in `test-driven-development` is not a side exit: its file branch routes through the queue, and its inline branch writes `.ai/inline/` and stays in the author session. A receiver publishes derived tickets from a sealed pack through `pack-to-issues`.

Finding the tool: the queue is the command `work-queue`, resolved from `PATH`. Install it once
(`uv tool install`, `pipx install`, or a symlink to `bin/work-queue` from a checkout), then call it
by name. It acts on the repo your working directory belongs to, or set `GH_REPO=owner/name`.

Do not hardcode a path to the tool in a skill, and do not vendor a copy: a path breaks when skills
are copied or the tool moves, and a copy drifts from the single place that writes labels.

```bash
work-queue claim --stage agent:build --issue <n>
work-queue docs          # the labels, the rules, the gates
```

If the command is missing, stop and say how to install it. Do not fall back to `gh issue edit`: a
label applied by hand is the drift this tool exists to prevent.

Consequence: **a disabled skill cannot be called by another skill.** A handoff to one says "ask the human to run `/skill:X`", never "invoke X".

## Claiming

`claim` assigns the issue, posts a comment whose first line is `claim: <login>` and whose list is
`work`, `artefact`, `harness`, `session`, `started`, `host`, then re-reads. It parses only the first
line. If a newer foreign claim appeared, it releases the assignee and exits 1. There is no atomic
compare-and-set in the GitHub API, so the window is real but tiny, and the loser backs off before
touching any code. A repeat claim by the same login at the same rung posts no second comment.
It exits 0 and prints the same lines as the first claim.

### Harness markers

`claim` names the coding tool from the first matching environment marker in this table.
A non-empty marker holds at least one character.
An exact marker equals one named value.

| Order | Harness | Marker | Session variable |
|---|---|---|---|
| 1 | `pi-roam` | `PI_ROAM` non-empty | `PI_ROAM_SESSION_ID` |
| 2 | `kilo-code` | `KILO_PID` non-empty | none |
| 3 | `pi` | `PI_CODING_AGENT` non-empty, or `AI_AGENT` exact `pi` | `PI_SESSION_ID` |
| 4 | `claude-code` | `CLAUDECODE` non-empty | `CLAUDE_CODE_SESSION_ID` |
| 5 | `codex` | `CODEX_SESSION_ID` non-empty, or `CODEX_VERSION` non-empty | `CODEX_SESSION_ID` |
| 6 | `opencode` | `OPENCODE` non-empty | `OPENCODE_SESSION_ID` |
| 7 | `copilot-cli` | `COPILOT_CLI` non-empty | `COPILOT_AGENT_SESSION_ID` |
| 8 | `qwen-code` | `QWEN_CODE_CLI` non-empty | `QWEN_CODE_SESSION_ID` |
| 9 | `goose` | `AGENT` exact `goose`, or `GOOSE_TERMINAL` non-empty | `AGENT_SESSION_ID` |
| 10 | `unknown` | no row matched | none |

`pi-roam` comes before `pi`, because a Pi Roam worker inherits Pi markers and `PI_SESSION_ID`.
`kilo-code` comes before `opencode`, because Kilo Code sets `OPENCODE` beside `KILO_PID`.
`--harness` beats this table when the caller passes it.
Tools with no row in this table read as `unknown`.
Zed terminals and Cursor read as `unknown` unless the caller passes `--harness`.

The session line takes the first non-empty source in this order:

1. The `--session` flag.
2. The session variable of the resolved harness.
3. `PI_SESSION_ID`.
4. `OPENCODE_SESSION_ID`.

When no source yields a value, the claim omits the session line.

The `- artefact:` bullet names the file a reader should open, and `claim` writes it when the file
already exists: the plan index at `agent:build`, the spec at every other rung. When the rung's file
does not exist yet, because the claim is about to write it, `claim` leaves the bullet out and the
caller fills it in after the write:

    work-queue record --issue N --artefact PATH

`record` finds the newest claim comment by the same login and replaces the one `artefact` line, or
inserts it under `work`, then reads the comment back. It refuses when the file does not name the
issue, when the claim was made at another rung, or when no claim comment exists. The label and the
file frontmatter stay the machine contract; the comment is the human record.

`list` hides any issue with an open linked blocker. That is the frontier, not a suggestion.

A claim has a time to live, `WORK_QUEUE_CLAIM_TTL_HOURS`, default 24. `verify` reports a claim
past it as V17. `reconcile` leaves that finding alone, because two runners on one issue is
worse than a stuck item.

`release --issue N --reason TEXT` clears the assignee and keeps the rung. `release --stale`
does that for every claim past the time to live. A released claim keeps its comment, so the
next claimant reads why the item came free.

## When an artefact is lost

The label is a cache of the artefacts. A file can go missing while the label stays. The item
then returns to the rung that rebuilds the file, and no human reads a report about a missing
file.

| State | Repair | Lands at |
|---|---|---|
| no spec file at `agent:plan` | `recover-spec --issue N --write` | `agent:plan` when the file comes back ready, else `agent:spec` |
| nothing on the issue to recover | a human decides | `human:triage` |
| no plan dir, or a failed seal, at `agent:build` | `move --to agent:plan --reason "plan lost"` | `agent:plan` |
| a claim whose session died | `release --issue N --reason TEXT` | the rung it holds |

- **A recovered spec states what the label proves.** An issue at `agent:plan` or `agent:build`
  passed the gate. So the file says `status: ready` and `gate: passed — recovered <date> from
  tracker`. Any other rung gets `status: draft` and `gate: needs-recovery`.
- **The revision comes from the plan index.** A plan records `spec: <path>@<rev>`, and a
  recovered file keeps that number. With no plan, the file says `revision: 1` and marks itself.
- **The base is the recovery commit.** That is not the commit the gate passed at, so
  `spec-revalidate` runs before the item is planned again.
- **A plan is rebuilt, not restored.** It never leaves the repository, so there is nothing to
  recover. A fresh plan is worth more than a stale one.
- **`reconcile` makes every repair above.** It applies a rung only when the issue carries a
  kind and a priority. Otherwise a human decides, because a guessed kind is worse than a gap.

## No tracker

Exit 2 from `work-queue` means there is no tracker: `gh` is missing, not authenticated, the repo is not on GitHub, or the token cannot write. It is one outcome, not four, and every skill handles it the same way.

1. **Write the artefact file.** Set `status: local-only` in its frontmatter.
2. **Make no tracker write.** No `gh issue create`, no `gh issue edit`, no `work-queue` command, no label by hand.
3. **Say it in one line and stop.** The rung stays where it is; the file is the whole record.

There is no file-based queue, and none should be built. `list`, `claim`, `move`, `verify`, `reconcile`, and `triage` all read or write the tracker, so none of them can stand in. The read-back after every label write is the reason this queue exists, and a file has no read-back.

Because the rung cannot move, the next skill never starts: nothing claims the item, so nothing picks it up. A `local-only` spec is not `status: ready`, and `move --to agent:plan` refuses it. That is the design, not a bug to route around.
