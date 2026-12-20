---
description: Ask one Phase B design question.
values:
  question_id:
    description: Question id
  decision:
    description: The decision, as a question
  today_steps:
    description: Numbered steps, one per line
  meaning_today:
    description: What the flow means today
  break_failure:
    description: The concrete failure
  option_a:
    description: Option A change
  option_a_cost:
    description: Option A cost
  option_b:
    description: Option B change
  option_b_cost:
    description: Option B cost
  why_now:
    description: What waits if this delays
  output_b:
    description: Output shown for B
  output_a:
    description: Output shown for A
  reason:
    description: Recommendation reason
---

❓ **{{question_id}}** — **{{decision}}**

**What happens today**
{{today_steps}}

{{meaning_today}}

**Where it breaks**
{{break_failure}}

**The options**
- **A.** {{option_a}}. Cost: {{option_a_cost}}.
- **B.** {{option_b}}. Cost: {{option_b_cost}}.

**Why now**
{{why_now}}

**What each answer looks like**
```
B: {{output_b}}
A: {{output_a}}
```

**➡️ B** — {{reason}}
**Default:** the ➡️ option, recorded in the spec as an assumption.
