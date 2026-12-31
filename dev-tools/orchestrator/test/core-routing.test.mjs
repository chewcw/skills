import { test } from "node:test";
import assert from "node:assert/strict";
import { createCore } from "../src/core.mjs";
import { FakeRuntime, MemoryStore, FakeLabelReader, FakeHumanChannel } from "./fakes.mjs";
function makeCore(runtime, labelReader) {
  let seq = 0;
  return createCore({
    runtime, store: new MemoryStore(), labelReader,
    humanChannel: new FakeHumanChannel([]), log: () => {},
    model: "test/model", parentAddress: "t0",
    createId: () => "run-" + (++seq), sessionDirFor: (runId) => "/tmp/sessions/" + runId,
  });
}

const doneBlock = ["To: t0", "Subject: s", "Kind: done", "", "Finished.", "", "Evidence: ok", "Detail: /tmp/d.md", "END-OF-ENVELOPE"].join("\n");

test("done plus a new agent:plan label starts one fresh writing-plans worker", async () => {
  const runtime = new FakeRuntime();
  const labels = new FakeLabelReader({ 400: [{ labels: ["agent:spec"], closed: false }, { labels: ["agent:plan"], closed: false }] });
  const core = makeCore(runtime, labels);
  const run = await core.submit({ kind: "issue", issue: 400, text: null, skill: null, ledgerExecution: null });
  assert.match(runtime.starts[0].taskText, /^Skill: spec-from-issue$/m);
  runtime.pushEnvelope(run.worker.address, doneBlock);
  await core.settle();
  assert.equal(runtime.starts.length, 2);
  assert.match(runtime.starts[1].taskText, /^Skill: writing-plans$/m);
  assert.match(runtime.starts[1].taskText, /^Artefact: #400$/m);
  assert.match(runtime.starts[1].taskText, /^Expected end state: agent:plan$/m);
  assert.equal(runtime.sends.length, 0);
  const after = core.getRun(run.id);
  assert.equal(after.label, "agent:plan");
  assert.equal(after.workerHistory.length, 1);
  assert.equal(after.status, "running");
});
test("done with no label change ends awaiting-human and sends nothing", async () => {
  const runtime = new FakeRuntime();
  const labels = new FakeLabelReader({ 400: [{ labels: ["agent:spec"], closed: false }] });
  const core = makeCore(runtime, labels);
  const run = await core.submit({ kind: "issue", issue: 400, text: null, skill: null, ledgerExecution: null });
  runtime.pushEnvelope(run.worker.address, doneBlock);
  await core.settle();
  assert.equal(core.getRun(run.id).status, "awaiting-human");
  assert.equal(runtime.starts.length, 1);
  assert.equal(runtime.sends.length, 0);
});
test("done on agent:build ends terminal with no new worker", async () => {
  const runtime = new FakeRuntime();
  const labels = new FakeLabelReader({ 400: [{ labels: ["agent:build"], closed: false }] });
  const core = makeCore(runtime, labels);
  const run = await core.submit({ kind: "issue", issue: 400, text: null, skill: null, ledgerExecution: "subagent-driven-development" });
  assert.match(runtime.starts[0].taskText, /^Skill: subagent-driven-development$/m);
  runtime.pushEnvelope(run.worker.address, doneBlock);
  await core.settle();
  assert.equal(core.getRun(run.id).status, "terminal");
  assert.equal(runtime.starts.length, 1);
});
test("closed issue ends terminal on done", async () => {
  const runtime = new FakeRuntime();
  const labels = new FakeLabelReader({ 400: [{ labels: ["agent:plan"], closed: false }, { labels: ["agent:plan"], closed: true }] });
  const core = makeCore(runtime, labels);
  const run = await core.submit({ kind: "issue", issue: 400, text: null, skill: null, ledgerExecution: null });
  runtime.pushEnvelope(run.worker.address, doneBlock);
  await core.settle();
  assert.equal(core.getRun(run.id).status, "terminal");
  assert.equal(runtime.starts.length, 1);
});
