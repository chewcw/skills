---
name: publish-ticket
description: Publish a raw human report as a ticket and stop. Use only when a human invokes /skill:publish-ticket with a report to file now. Search open issues first, show the title and body sketch, and wait for a plain yes. Create the ticket with no kind and no priority, then park it at human:triage. Make no route decision. Not for a route decision, which goes to triage. Not for an agent finding, which goes to capture.
disable-model-invocation: true
compatibility: Requires work-queue and ai-path and skill-msg via uvx. Run with uvx --from chewcw-work-queue@latest work-queue && uvx --from chewcw-ai-path@latest ai-path && uvx --from chewcw-skill-msg@latest skill-msg
---

# Publish Ticket

I'm using the publish-ticket skill to file this raw report as a ticket.

Message blocks use `skill-msg render <type>` (`render <type> --help` gives values). Run it with `uvx --from chewcw-skill-msg@latest skill-msg render <type>`. If that run fails, stop and report.

File the report now. Decide nothing. Triage picks the route tomorrow.

## Defaults

The publish question defaults to no.
Silence stops the run and publishes nothing.
Say the default taken and why in one line.
A default never publishes a ticket.

No tracker defaults to a local inbox file.
Report that path with `local-only` in one line.

## When to use

- A human invokes `/skill:publish-ticket` with a report to file now.
- A report arrives in chat with no ticket and no time for triage.

## When not to use

- **A route is the ask.** `triage` routes the report when it is installed. When it is not, stop and say a route needs a person.
- **The finding is yours.** Mid-task agent findings go to `capture` when it is installed. When it is not, say so and stop.
- **An issue already exists.** Name the number and stop. Edit nothing.
- **The ask is a spec or a plan.** This skill files tickets only.

## Rules

1. **Human-started only.** A human invokes this skill by name. No phrase here selects it on its own.
2. **Search before create.** A matching open issue stops the run. Name its number.
3. **Show first, then wait.** Show the title and the body sketch. Publish only on a plain yes.
4. **Reporter words only.** The body carries `## What` and `## Source`. It carries no decision heading.
5. **Nothing large inline.** Huge logs go as links or attachments under `## Source`.
6. **No kind and no priority.** Triage decides both. Create sets neither.
7. **Park through the queue tool.** Never write a label by hand.

## Steps

### 1. Take the report

Use the report the human handed over. Change no words in it.
A run with no report text stops here. Ask for the report in one line.

### 2. Search open issues

```bash
uvx --from chewcw-work-queue@latest work-queue search --query "<two or three concepts>"
```

A hit means create nothing. Say `already filed as #N` and stop.

Exit 2 here means no tracker. Note it and continue to Step 3. The yes in Step 3 still gates the inbox write in Step 5b.

### 3. Render the body and show the sketch

Write the report verbatim to a scratch file first.
Paste only the reporter words between the heredoc markers.

```bash
cat > /tmp/publish-ticket-<slug>-report.md <<'EOF'
<the reporter's own words>
EOF
cat > /tmp/publish-ticket-<slug>-source.md <<'EOF'
<where it came from, or a link to a large attachment>
EOF
```

The quoted heredoc and the file read keep the reporter words literal.
Then render the body to a scratch file:

```bash
uvx --from chewcw-skill-msg@latest skill-msg render publish-ticket-issue-body --value report="$(cat /tmp/publish-ticket-<slug>-report.md)" --value source="$(cat /tmp/publish-ticket-<slug>-source.md)" > /tmp/publish-ticket-<slug>.md
```

Show the ticket title and the rendered body. Then ask one question. Publish this ticket now?
Wait for a plain yes. Silence, a maybe, or a redirect stops the run.

### 4. Check the body file

```bash
test -s /tmp/publish-ticket-<slug>.md || { echo "body file is empty, stop"; exit 1; }
grep -q '^## What' /tmp/publish-ticket-<slug>.md || { echo "no ## What, stop"; exit 1; }
grep -q '^## Source' /tmp/publish-ticket-<slug>.md || { echo "no ## Source, stop"; exit 1; }
if grep -qiE '^#+ *(Outcome|Boundary|Question)' /tmp/publish-ticket-<slug>.md; then echo "decision heading in body, stop"; exit 1; fi
```

A decision heading means stop. Create nothing and change no words. Say which heading failed.

### 5a. Tracker present

Create the ticket with no kind, no priority, and no park flag:

```bash
uvx --from chewcw-work-queue@latest work-queue create --title "<name>" --body-file /tmp/publish-ticket-<slug>.md
uvx --from chewcw-work-queue@latest work-queue park --issue <N> --to human:triage --reason "published raw, untriaged"
uvx --from chewcw-work-queue@latest work-queue url --issue <N>
```

Say one line: `filed #N <url> at human:triage`.
Next skill: `triage`, Entry B, on the parked ticket.

### 5b. No tracker

Exit 2 from `create` or `park` means no tracker. Write the inbox file instead:

```bash
uvx --from chewcw-ai-path@latest ai-path ai-write inbox --name YYYY-MM-DD-HHMMSS-<slug>.md --field title="<name>" --field kind= < /tmp/publish-ticket-<slug>.md
```

Pass an explicit empty kind field.
The empty kind keeps the record kind-free until triage decides.
Say one line: `wrote <the path it printed> (local-only)`.
Make no tracker write.

## Failure cases

- **Exit 2 from `create` or `park`.** No tracker. Use Step 5b.
- **Exit 3 from `park`.** The label did not land. Say so and stop. Do not retry blind.
- **Exit 1 from `create`.** The gate refused. Say what is missing. Never apply the label by hand.
- **Exit 1 from `ai-write`.** Read the refusal. Fix the flag once, or stop and report the flag.

## Red flags

- Publishing on silence or on a maybe.
- A body with `## Outcome`, `## Boundary`, or `## Question` in it.
- A kind or a priority set at create.
- A route named anywhere in the report line.
- A pasted log inlined instead of linked.
- Filing before searching open issues.
- Editing the reporter words to pass the grep gate.
