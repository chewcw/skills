import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { parseEnvelope, takeEnvelope } from "../src/envelope.mjs";

const fixtureDir = join(dirname(fileURLToPath(import.meta.url)), "fixtures");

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

test("captured pi TUI read text parses as a done envelope", () => {
  const raw = readFileSync(join(fixtureDir, "pi-tui-done-read.txt"), "utf8");
  const took = takeEnvelope(raw);
  assert.equal(took !== null, true);
  const r = parseEnvelope(took.block);
  assert.equal(r.ok, true);
  assert.equal(r.envelope.kind, "done");
  assert.equal(r.envelope.recipient, "orchestrator");
  assert.equal(r.envelope.subject, "Captured done");
  assert.equal(r.envelope.outcome, "Capture complete.");
  assert.equal(r.envelope.evidence, "exit 0");
  assert.equal(r.envelope.detail, "/tmp/orch-test/capture.md");
});

test("all envelope kinds parse with TUI two-space padding", () => {
  const pad = (lines) => lines.map((l) => "  " + l).join("\n");
  const done = parseEnvelope(pad(["To: t1", "Subject: s", "Kind: done", "", "Finished.", "", "Evidence: ok", "Detail: /tmp/d.md"]));
  assert.equal(done.ok, true);
  assert.equal(done.envelope.outcome, "Finished.");
  assert.equal(done.envelope.evidence, "ok");
  const progress = parseEnvelope(pad(["To: t1", "Subject: s", "Kind: progress", "", "Halfway.", "", "Next step: keep going", "Detail: /tmp/p.md"]));
  assert.equal(progress.ok, true);
  assert.equal(progress.envelope.progress, "Halfway.");
  assert.equal(progress.envelope.nextStep, "keep going");
  const decision = parseEnvelope(pad(["To: t1", "Subject: s", "Kind: decision-required", "", "Pick one?", "", "Options:", "- A: one", "- B: two", "", "Default: A: one", "Detail: /tmp/q.md"]));
  assert.equal(decision.ok, true);
  assert.deepEqual(decision.envelope.options, ["A: one", "B: two"]);
  assert.equal(decision.envelope.defaultText, "A: one");
  const blocked = parseEnvelope(pad(["To: t1", "Subject: s", "Kind: blocked", "", "Blocker: needs key.", "Needed: supply key.", "Detail: /tmp/b.md"]));
  assert.equal(blocked.ok, true);
  assert.equal(blocked.envelope.blocker, "needs key.");
  assert.equal(blocked.envelope.needed, "supply key.");
});
