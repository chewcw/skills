import { test } from "node:test";
import assert from "node:assert/strict";
import { createCore } from "../src/core.mjs";
import { FakeRuntime, MemoryStore, FakeLabelReader, FakeHumanChannel } from "./fakes.mjs";

const runRecord = (id, o = {}) => ({
  id, kind: "task", issue: null, text: "fix it", skill: null, label: null,
  status: "running", worker: null, workerHistory: [], createdSeq: 1,
  ledgerExecution: null, cursor: 0, lastFactAt: null, probeFact: null,
  possiblyStuck: false, ...o,
});

function makeCore(overrides = {}) {
  const logs = [];
  const runtime = new FakeRuntime();
  const store = overrides.store ?? new MemoryStore();
  const core = createCore({
    runtime, store, labelReader: new FakeLabelReader({}),
    humanChannel: new FakeHumanChannel([]), log: (line) => logs.push(line),
    model: "test/model", thinking: "high", parentAddress: "t0",
    createId: () => "new-run", sessionDirFor: (id) => "/tmp/sessions/" + id,
    ...overrides,
  });
  return { core, logs, runtime, store };
}

test("a stored running run with a live terminal reattaches and keeps its address and cursor", async () => {
  const store = new MemoryStore();
  const worker = { runId: "run-r", machine: "local", address: "t7", folder: "/repo", sessionDir: "/tmp/s", sessionId: "run-r" };
  await store.createRun(runRecord("run-r", { worker, cursor: 25 }));
  const { core, logs, runtime } = makeCore({ store });
  await core.reconcile();
  await core.settle();
  assert.equal(runtime.starts.length, 0);
  assert.equal(core.getRun("run-r").worker.address, "t7");
  assert.equal(core.getRun("run-r").cursor, 25);
  assert.equal(logs.some((line) => line.includes("reattached t7")), true);
});

test("a stored issue run with a gone terminal resumes with stored session fields and rebuilt task text", async () => {
  const store = new MemoryStore();
  const oldWorker = { runId: "run-r", machine: "local", address: "old", folder: "/stored/folder", sessionDir: "/stored/sessions", sessionId: "sess-9" };
  await store.createRun(runRecord("run-r", { kind: "issue", issue: 400, label: "agent:plan", worker: oldWorker, cursor: 30, probeFact: "old|fact|1", possiblyStuck: true }));
  const runtime = new FakeRuntime();
  runtime.setFacts("old", { live: false, state: null, turn: null });
  const { core, logs } = makeCore({ store, runtime });
  await core.reconcile();
  await core.settle();
  assert.equal(runtime.starts.length, 1);
  const spec = runtime.starts[0];
  assert.deepEqual([spec.folder, spec.sessionId, spec.sessionDir, spec.model, spec.thinking, spec.parentAddress], ["/stored/folder", "sess-9", "/stored/sessions", "test/model", "high", "t0"]);
  assert.match(spec.taskText, /^Skill: writing-plans$/m);
  assert.match(spec.taskText, /^Artefact: #400$/m);
  assert.match(spec.taskText, /^Expected end state: agent:plan$/m);
  const run = core.getRun("run-r");
  assert.deepEqual([run.worker.address, run.worker.folder, run.worker.sessionId, run.worker.sessionDir], ["t1", "/stored/folder", "sess-9", "/stored/sessions"]);
  assert.deepEqual([run.cursor, run.probeFact, run.possiblyStuck], [0, null, false]);
  assert.equal(run.workerHistory.length, 1);
  assert.equal(run.workerHistory[0].address, "old");
  assert.equal(logs.some((line) => line.includes("resumed t1")), true);
});

test("a resumed task run starts with its stored text and skill", async () => {
  const store = new MemoryStore();
  const oldWorker = { runId: "run-r", machine: "local", address: "old", folder: "/stored", sessionDir: "/tmp/s", sessionId: "sess-1" };
  await store.createRun(runRecord("run-r", { kind: "task", text: "fix the flaky test", skill: "retro", worker: oldWorker }));
  const runtime = new FakeRuntime();
  runtime.setFacts("old", { live: false, state: null, turn: null });
  const { core } = makeCore({ store, runtime });
  await core.reconcile();
  await core.settle();
  assert.equal(runtime.starts.length, 1);
  assert.match(runtime.starts[0].taskText, /^Skill: retro$/m);
  assert.match(runtime.starts[0].taskText, /^Task: fix the flaky test$/m);
  assert.match(runtime.starts[0].taskText, /^Expected end state: done$/m);
});

test("an unread reply after the stored cursor is handled on reconcile with no new output", async () => {
  const store = new MemoryStore();
  const worker = { runId: "run-r", machine: "local", address: "t2", folder: "/repo", sessionDir: "/tmp/s", sessionId: "run-r" };
  await store.createRun(runRecord("run-r", { worker, cursor: 0 }));
  const runtime = new FakeRuntime();
  runtime.pushEnvelope("t2", ["To: t0", "Subject: s", "Kind: progress", "", "Halfway.", "", "Next step: continue", "Detail: ", "END-OF-ENVELOPE"].join("\n"));
  const { core, logs } = makeCore({ store, runtime });
  await core.reconcile();
  await core.settle();
  assert.equal(core.getRun("run-r").cursor > 0, true);
  assert.equal(runtime.log.filter((entry) => entry === "unreadEnvelope:t2").length, 1);
  assert.equal(logs.some((line) => line.includes("progress: Halfway.")), true);
  assert.equal(runtime.sends.length, 0);
});

test("a gone stopped run with a pending question resumes and reprints that question", async () => {
  const store = new MemoryStore();
  const oldWorker = { runId: "run-r", machine: "local", address: "old", folder: "/stored", sessionDir: "/tmp/s", sessionId: "sess-1" };
  await store.createRun(runRecord("run-r", { kind: "task", status: "stopped", worker: oldWorker }));
  await store.appendQuestion({ id: "run-r-q1", runId: "run-r", kind: "decision-required", question: "Which way?", defaultText: null, source: null, answer: null, sent: false });
  const runtime = new FakeRuntime();
  runtime.setFacts("old", { live: false, state: null, turn: null });
  const human = new FakeHumanChannel(["This way."]);
  const { core } = makeCore({ store, runtime, humanChannel: human });
  await core.reconcile();
  await core.settle();
  assert.equal(runtime.starts.length, 1);
  assert.deepEqual(human.questions, ["Which way?"]);
  assert.deepEqual(runtime.sends, [{ address: "t1", text: "This way." }]);
  assert.equal(core.getRun("run-r").status, "running");
});

test("an unread done task envelope does not start an envelope loop", async () => {
  const store = new MemoryStore();
  const worker = { runId: "run-r", machine: "local", address: "t2", folder: "/repo", sessionDir: "/tmp/s", sessionId: "run-r" };
  await store.createRun(runRecord("run-r", { worker, cursor: 0 }));
  const runtime = new FakeRuntime();
  runtime.pushEnvelope("t2", ["To: t0", "Subject: s", "Kind: done", "", "All done.", "", "Detail: ", "END-OF-ENVELOPE"].join("\n"));
  const { core } = makeCore({ store, runtime });
  await core.reconcile();
  await core.settle();
  assert.equal(core.getRun("run-r").status, "terminal");
  assert.equal(runtime.log.filter((entry) => entry === "waitForEnvelope:t2").length, 0);
});

test("an unread done issue envelope starts one fresh worker loop and not a duplicate", async () => {
  const store = new MemoryStore();
  const worker = { runId: "run-r", machine: "local", address: "t2", folder: "/repo", sessionDir: "/tmp/s", sessionId: "run-r" };
  await store.createRun(runRecord("run-r", { kind: "issue", issue: 400, label: "agent:plan", worker, cursor: 0 }));
  const runtime = new FakeRuntime();
  runtime.pushEnvelope("t2", ["To: t0", "Subject: s", "Kind: done", "", "Next rung.", "", "Detail: ", "END-OF-ENVELOPE"].join("\n"));
  const { core } = makeCore({ store, runtime, labelReader: new FakeLabelReader({ 400: [{ labels: ["agent:build"], closed: false }] }) });
  await core.reconcile();
  await core.settle();
  assert.equal(runtime.starts.length, 1);
  assert.equal(core.getRun("run-r").label, "agent:build");
  assert.equal(runtime.log.filter((entry) => entry.startsWith("waitForEnvelope:")).length, 1);
});
