---
description: Ask one Phase B slice-boundary question.
values:
  question_id:
    description: Question id
  decision_title:
    description: Short decision title
  settled_fact:
    description: Settled fact
  decision:
    description: Boundary question
  option_a_name:
    description: Option A short name
  option_a_shape:
    description: Option A slice shape
  option_a_cost:
    description: Option A cost
  option_a_slices:
    description: Slices A touches
  option_b_name:
    description: Option B short name
  option_b_shape:
    description: Option B slice shape
  option_b_cost:
    description: Option B cost
  option_b_slices:
    description: Slices B touches
  recommendation_name:
    description: Recommended short name
  reason:
    description: Recommendation reason
---

❓ **{{question_id}} — {{decision_title}}**

**What we already know**
- {{settled_fact}}

**The decision**
{{decision}}

**The options**

**A. {{option_a_name}}**
- Shape: {{option_a_shape}}
- Cost: {{option_a_cost}}
- Slices touched: {{option_a_slices}}

**B. {{option_b_name}}**
- Shape: {{option_b_shape}}
- Cost: {{option_b_cost}}
- Slices touched: {{option_b_slices}}

**➡️ A. {{recommendation_name}}**
{{reason}}
**Default:** the ➡️ option, recorded as an assumption.
