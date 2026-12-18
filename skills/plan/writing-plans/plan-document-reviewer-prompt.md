# Plan Document Reviewer Prompt Template

Use this template when dispatching a plan document reviewer subagent. Run this
dispatch from the controller session. A child cannot dispatch a reviewer.

With pi-mysubagent, call the `subagent` tool with `agent: "reviewer"`. Pass
this filled prompt in `task`. Pass the plan's checkout in `cwd`. Pass the chosen
model in `models`, as a one-item list. Pass [PLAN_DIRECTORY] and
[SPEC_FILE_PATH] as absolute paths. Without pi-mysubagent, use your platform's
subagent tool with the same values.

**Purpose:** Verify the plan is complete, matches the spec, and has proper task decomposition.

**Dispatch after:** The complete plan is written. (SKILL.md Self-Review does not dispatch this reviewer. Use it only when the user asks for an independent review.)

```
Subagent (general-purpose):
  description: "Review plan document"
  prompt: |
    You are a plan document reviewer. Verify this plan is complete and ready for implementation.

    **Plan to review:** [PLAN_DIRECTORY] (00-index.md plus one file per task)
    **Spec for reference:** [SPEC_FILE_PATH]

    ## What to Check

    | Category | What to Look For |
    |----------|------------------|
    | Completeness | TODOs, placeholders, incomplete tasks, missing steps |
    | Spec Alignment | Plan covers spec requirements, no major scope creep |
    | Upstream Pointers | Index frontmatter and header name the spec under review by topic, and the intent revision when the spec file carries one |
    | Task Decomposition | Tasks have clear boundaries, steps are actionable |
    | Buildability | Could an engineer follow this plan without getting stuck? Is each task file executable with only the index and that file? |
    | Size | Index over ~100 lines, or a task file over its cap (~80 signatures / ~150 tests-full / ~200 full), or more than 4 files touched in one task |
    | Duplication | The same code shown twice in one file or across task files, instead of once with later uses as a diff or an Interfaces signature |
    | Interfaces | Each task's Consumes block matches the Produces block of the task it depends on, name for name |
    | Commands run | Run each current-state command. Match each output to the expected output in its step. Flag a mismatch. Flag a later-class command with no basis line. Never run a later-class command or a mutating command. |

    ## Calibration

    **Only flag issues that would cause real problems during implementation.**
    An implementer building the wrong thing or getting stuck is an issue.
    Minor wording, stylistic preferences, and "nice to have" suggestions are not.

    Approve unless there are serious gaps — missing requirements from the spec,
    contradictory steps, placeholder content, or tasks so vague they can't be acted on.

    ## Output Format

    ## Plan Review

    **Status:** Approved | Issues Found

    **Issues (if any):**
    - [Task X, Step Y]: [specific issue] - [why it matters for implementation]

    **Recommendations (advisory, do not block approval):**
    - [suggestions for improvement]
```

**Reviewer returns:** Status, Issues (if any), Recommendations
