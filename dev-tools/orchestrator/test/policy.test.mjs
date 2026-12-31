// dev-tools/orchestrator/test/policy.test.mjs
import { test } from "node:test";
import assert from "node:assert/strict";
import { classifyDefault } from "../src/policy.mjs";

test("safe default sends word for word", () => {
  const text = "Use subagent-driven-development to keep reviews separate.";
  assert.deepEqual(classifyDefault(text), { action: "send", text });
});

test("unsafe words stop with unsafe-default", () => {
  for (const text of ["Merge it into main.", "Merging it into main.", "Force push the branch.", "Forcing the push.", "Removing the file.", "Publish the release.", "Discard the work."]) {
    assert.equal(classifyDefault(text).action, "stop", text);
    assert.equal(classifyDefault(text).reason, "unsafe-default", text);
  }
});

test("bare letter and bare number stop with bare-option", () => {
  assert.equal(classifyDefault("B").reason, "bare-option");
  assert.equal(classifyDefault("2").reason, "bare-option");
});

test("missing default stops with no-default", () => {
  assert.equal(classifyDefault(null).reason, "no-default");
  assert.equal(classifyDefault(undefined).reason, "no-default");
  assert.equal(classifyDefault("").reason, "no-default");
});
