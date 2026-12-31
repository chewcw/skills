import { test } from "node:test";
import assert from "node:assert/strict";
import { buildTaskText } from "../src/task-text.mjs";

test("issue task text names skill, artefact, end state, and sentinel instruction", () => {
  const text = buildTaskText({ job: { kind: "issue", issue: 400, text: null, skill: null }, skillName: "writing-plans", endState: "agent:plan" });
  assert.match(text, /^Skill: writing-plans$/m);
  assert.match(text, /^Artefact: #400$/m);
  assert.match(text, /^Expected end state: agent:plan$/m);
  assert.match(text, /END-OF-ENVELOPE/);
});

test("free task text names the skill and the task text", () => {
  const text = buildTaskText({ job: { kind: "task", issue: null, text: "write a retro", skill: "retro" }, skillName: "retro", endState: "done" });
  assert.match(text, /^Skill: retro$/m);
  assert.match(text, /^Task: write a retro$/m);
});
