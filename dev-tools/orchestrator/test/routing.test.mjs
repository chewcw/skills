import { test } from "node:test";
import assert from "node:assert/strict";
import { skillForLabel } from "../src/routing.mjs";
test("rung labels map to their skills", () => {
  assert.equal(skillForLabel("agent:spec", null), "spec-from-issue");
  assert.equal(skillForLabel("agent:plan", null), "writing-plans");
  assert.equal(skillForLabel("agent:triage", null), null);
  assert.equal(skillForLabel(null, null), null);
});
test("build label uses the ledger value or falls back to executing-plans", () => {
  assert.equal(skillForLabel("agent:build", "subagent-driven-development"), "subagent-driven-development");
  assert.equal(skillForLabel("agent:build", "executing-plans"), "executing-plans");
  assert.equal(skillForLabel("agent:build", null), "executing-plans");
  assert.equal(skillForLabel("agent:build", "none"), "executing-plans");
});
