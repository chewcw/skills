import { test } from "node:test";
import assert from "node:assert/strict";
import { parseJobLine } from "../src/work-source.mjs";
import { PORT_NAMES } from "../src/ports.mjs";

test("port names stay fixed and pure", () => {
  assert.deepEqual(PORT_NAMES, ["Runtime", "Store", "LabelReader", "WorkSource", "HumanChannel"]);
});

test("issue line creates an issue job", () => {
  assert.deepEqual(parseJobLine("issue 400").job, { kind: "issue", issue: 400, text: null, skill: null, ledgerExecution: null });
});

test("task line creates a free task job", () => {
  const r = parseJobLine("task fix the flaky test");
  assert.equal(r.ok, true);
  assert.equal(r.job.kind, "task");
  assert.equal(r.job.issue, null);
  assert.equal(r.job.text, "fix the flaky test");
  assert.equal(r.job.skill, null);
});

test("task line with a trailing skill suffix names the skill", () => {
  const r = parseJobLine("task write a retro skill retro");
  assert.equal(r.job.text, "write a retro");
  assert.equal(r.job.skill, "retro");
});

test("bad lines create no job", () => {
  for (const line of ["", "issue", "issue abc", "issue 400 now", "task", "task skill retro", "hello there"]) {
    assert.equal(parseJobLine(line).ok, false, line);
  }
});
