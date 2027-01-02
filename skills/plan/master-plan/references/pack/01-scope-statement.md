# 01-scope-statement.md


```markdown
# Scope statement

## Problem
<One paragraph. Who is affected, what they do today, what it costs them. No solution words.>

## Outcome
<What is true after delivery that is not true now. Measurable where possible, and a measurable
outcome names how the number is read after delivery: the measure, who reads it, and when. A
number nobody reads is a wish with a digit in it.>

## Current state

<What is true today, before the change. Three bullets, and no more: this is not a history of the
problem, it is the baseline the builder would otherwise have to reconstruct. A builder replacing
a flow needs to know which current behaviours must survive, or the builder rebuilds the wrong half.>

- **Who uses it now.** <the people, and how many of them there are>
- **What exists now.** <the systems and the manual steps that make the outcome work today>
- **What must keep working.** <the behaviour a builder may not break, even where it is unloved>

## In scope
- <Deliverable noun phrase. One per line.>

## Out of scope
<Must contain at least one line. An empty list reads as "everything is possible".>

| Not doing | Reason |
|---|---|
| <thing> | <why: cost, phase 2, not needed for the outcome, decided against on <date>> |

## Deferred
| Deferred | Revisit when |
|---|---|
| <thing> | <the trigger, not a date> |

## Constraints

<Limits on the solution, not on the project: a platform, a standard, a signed contract, a data-residency rule. A delivery date, a budget, or a headcount is not a constraint — do not record one.>

| Kind | Value | Hard or soft |
|---|---|---|
| Compliance | <standard, or none> | hard |
| Platform | <existing system or data model that stays> | hard |
| Vendor / licence | <named contract or dependency> | hard |
| Data residency | <where the data may live> | hard |

## Assumptions

| ID | Assumption | If wrong | Lands in | Status | Superseded by | Reopened by |
|---|---|---|---|---|---|---|
| A1 | <statement> | <what breaks: scope, contract, design, a phase> | WP-2.1, §Constraints | active | - | - |

## Authority

| Role | Person | Power |
|---|---|---|
| Accepts delivery | <name> | signs off phases |
| Approves scope change | <name> | sole authority after seal |
```

