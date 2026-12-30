import { test } from "node:test";
import assert from "node:assert/strict";
import { parseEnvelope, takeEnvelope } from "../src/envelope.mjs";

const decision = [
  "To: t47h", "Subject: pick the executor", "Kind: decision-required", "",
  "Which executor runs the build?", "", "Options:", "- A: inline", "- B: subagents", "",
  "Default: Use subagent-driven-development to keep reviews separate.", "Detail: ",
  "END-OF-ENVELOPE", "trailing noise",
].join("\n");

test("takeEnvelope stops at the sentinel line", () => {
  const took = takeEnvelope(decision);
  assert.equal(took.block.endsWith("Detail: "), true);
  assert.equal(took.rest, "trailing noise");
  assert.equal(takeEnvelope("no sentinel here"), null);
});

test("decision envelope parses options and default text", () => {
  const r = parseEnvelope(takeEnvelope(decision).block);
  assert.equal(r.ok, true);
  assert.equal(r.envelope.kind, "decision-required");
  assert.deepEqual(r.envelope.options, ["A: inline", "B: subagents"]);
  assert.equal(r.envelope.defaultText, "Use subagent-driven-development to keep reviews separate.");
});

test("missing default parses as null", () => {
  const block = ["To: t1", "Subject: s", "Kind: decision-required", "", "Pick one?", "", "Options:", "- A: one", "", "Detail: "].join("\n");
  assert.equal(parseEnvelope(block).envelope.defaultText, null);
});

test("unknown kind and missing kind fail", () => {
  assert.equal(parseEnvelope("To: t1\nSubject: s\nKind: mystery").ok, false);
  assert.equal(parseEnvelope("To: t1\nSubject: s").ok, false);
});

test("done and progress bodies parse", () => {
  const done = parseEnvelope(["To: t1", "Subject: s", "Kind: done", "", "Plan sealed.", "", "Evidence: SEAL ok", "Detail: /tmp/d.md"].join("\n"));
  assert.equal(done.envelope.outcome, "Plan sealed.");
  assert.equal(done.envelope.evidence, "SEAL ok");
  const prog = parseEnvelope(["To: t1", "Subject: s", "Kind: progress", "", "Halfway.", "", "Next step: keep going", "Detail: "].join("\n"));
  assert.equal(prog.envelope.progress, "Halfway.");
  assert.equal(prog.envelope.nextStep, "keep going");
});
