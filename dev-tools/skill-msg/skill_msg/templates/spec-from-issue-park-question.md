---
description: Ask one parked gate question.
values:
  question_id:
    description: Question id
  gate_line:
    description: Failed gate line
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
  output_a:
    description: Output shown for A
  output_b:
    description: Output shown for B
  recommendation:
    description: Recommended answer in words
  reason:
    description: Recommendation reason
  destination:
    description: Where the answer is recorded
---

## {{question_id}}: {{decision}}

**Gate line**
{{gate_line}}

**What happens today**
{{today_steps}}

{{meaning_today}}

**Where it breaks**
{{break_failure}}

**The options**
- **A:** {{option_a}}. Cost: {{option_a_cost}}.
- **B:** {{option_b}}. Cost: {{option_b_cost}}.

**Why now**
{{why_now}}

**What each answer looks like**
```
A: {{output_a}}
B: {{output_b}}
```

**Recommendation**
- {{recommendation}} [default]. Reason: {{reason}}.

**Destination**
{{destination}}

Reply by ID, such as `{{question_id}} A`. A bare ID takes the [default] recommendation. Silence keeps the park.
