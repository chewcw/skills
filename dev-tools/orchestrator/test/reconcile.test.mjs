import { test } from "node:test";
import assert from "node:assert/strict";
import { createCore } from "../src/core.mjs";
import { FakeRuntime, MemoryStore, FakeLabelReader, FakeHumanChannel } from "./fakes.mjs";

const runRecord = (id, o = {}) => ({
  id, kind: "task", issue: null, text: "work", skill: null, label: null,
  status: "waiting", worker: null, workerHistory: [], createdSeq: 1,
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

test("reconcile restores every stored run, counts, and logs one line per run", async () => {
  const store = new MemoryStore();
  const worker = { runId: "run-r", machine: "local", address: "t1", folder: "/repo", sessionDir: "/tmp/s", sessionId: "run-r" };
  await store.createRun(runRecord("run-w", { createdSeq: 1 }));
  await store.createRun(runRecord("run-r", { createdSeq: 2, status: "running", worker, ledgerExecution: "executing-plans", cursor: 5, lastFactAt: 100, probeFact: "live|running|1", possiblyStuck: true, workerHistory: [{ ...worker, address: "t0" }] }));
  await store.createRun(runRecord("run-s", { createdSeq: 3, status: "stopped", worker: { ...worker, runId: "run-s", address: "t2", sessionId: "run-s" }, cursor: 7 }));
  await store.createRun(runRecord("run-a", { createdSeq: 4, status: "awaiting-human" }));
  await store.createRun(runRecord("run-t", { createdSeq: 5, status: "terminal" }));
  const { core, logs, runtime } = makeCore({ store });
  await core.reconcile();
  await core.settle();
  assert.equal(runtime.starts.length, 1);
  assert.deepEqual(core.listRuns().map((r) => [r.id, r.status, r.createdSeq]), [
    ["run-w", "running", 1], ["run-r", "running", 2], ["run-s", "stopped", 3], ["run-a", "awaiting-human", 4], ["run-t", "terminal", 5],
  ]);
  const restored = core.getRun("run-r");
  assert.equal(restored.ledgerExecution, "executing-plans");
  assert.deepEqual([restored.cursor, restored.lastFactAt, restored.probeFact, restored.possiblyStuck], [5, 100, "live|running|1", true]);
  assert.equal(logs.filter((l) => l.includes(" recovered: ")).length, 5);
  assert.equal(logs.some((l) => l.includes("run-r") && l.includes("reattached t1")), true);
});

test("six waiting runs with cap four start four workers and leave two waiting", async () => {
  const store = new MemoryStore();
  for (let n = 1; n <= 6; n++) await store.createRun(runRecord("run-" + n, { createdSeq: n }));
  const { core, runtime } = makeCore({ store, cap: 4 });
  await core.reconcile();
  await core.settle();
  assert.equal(runtime.starts.length, 4);
  assert.equal(core.listRuns().filter((r) => r.status === "waiting").length, 2);
});

test("a stopped run prints its pending question once and stores the answer as sent", async () => {
  const store = new MemoryStore();
  const worker = { runId: "run-r", machine: "local", address: "t1", folder: "/repo", sessionDir: "/tmp/s", sessionId: "run-r" };
  await store.createRun(runRecord("run-r", { status: "stopped", worker, cursor: 10 }));
  await store.appendQuestion({ id: "run-r-q1", runId: "run-r", kind: "decision-required", question: "Which way?", defaultText: null, source: null, answer: null, sent: false });
  const history = [];
  const append = store.appendQuestion.bind(store);
  store.appendQuestion = async (question) => {
    history.push(structuredClone(question));
    await append(question);
  };
  const human = new FakeHumanChannel(["This way."]);
  const { core, runtime } = makeCore({ store, humanChannel: human });
  await core.reconcile();
  await core.settle();
  assert.deepEqual(human.questions, ["Which way?"]);
  assert.deepEqual(runtime.sends, [{ address: "t1", text: "This way." }]);
  assert.equal(history.length, 2);
  assert.equal(history[0].id, "run-r-q1");
  assert.equal(history[0].sent, false);
  assert.equal(history[1].sent, true);
  assert.equal(core.getRun("run-r").status, "running");
});

test("stored unsent human and default answers are each sent once and marked sent", async () => {
  const store = new MemoryStore();
  const worker = (id, address) => ({ runId: id, machine: "local", address, folder: "/repo", sessionDir: "/tmp/s", sessionId: id });
  await store.createRun(runRecord("run-h", { createdSeq: 1, status: "stopped", worker: worker("run-h", "t1") }));
  await store.createRun(runRecord("run-d", { createdSeq: 2, status: "stopped", worker: worker("run-d", "t2") }));
  await store.appendQuestion({ id: "run-h-q1", runId: "run-h", kind: "blocked", question: "Blocked?", defaultText: null, source: "human", answer: "Here is the fact.", sent: false });
  await store.appendQuestion({ id: "run-d-q1", runId: "run-d", kind: "decision-required", question: "Which?", defaultText: "Keep going with the current approach.", source: "default", answer: "Keep going with the current approach.", sent: false });
  const { core, runtime } = makeCore({ store });
  await core.reconcile();
  await core.settle();
  assert.deepEqual(runtime.sends, [
    { address: "t1", text: "Here is the fact." },
    { address: "t2", text: "Keep going with the current approach." },
  ]);
  const stored = new Map(store.listQuestions().map((q) => [q.id, q]));
  assert.equal(stored.get("run-h-q1").sent, true);
  assert.equal(stored.get("run-d-q1").sent, true);
});

test("terminal and awaiting-human runs start no worker and ask no question", async () => {
  const store = new MemoryStore();
  await store.createRun(runRecord("run-t", { createdSeq: 1, status: "terminal" }));
  await store.createRun(runRecord("run-a", { createdSeq: 2, status: "awaiting-human" }));
  const { core, runtime, logs } = makeCore({ store });
  await core.reconcile();
  await core.settle();
  assert.equal(runtime.starts.length, 0);
  assert.equal(core.getRun("run-t").status, "terminal");
  assert.equal(logs.filter((l) => l.includes(" recovered: ")).length, 2);
});

test("stored unsent answers on awaiting-human and terminal runs are sent on reconcile", async () => {
  const store = new MemoryStore();
  const worker = (id, address) => ({ runId: id, machine: "local", address, folder: "/repo", sessionDir: "/tmp/s", sessionId: id });
  await store.createRun(runRecord("run-a", { createdSeq: 1, status: "awaiting-human", worker: worker("run-a", "t1") }));
  await store.createRun(runRecord("run-t", { createdSeq: 2, status: "terminal", worker: worker("run-t", "t2") }));
  await store.appendQuestion({ id: "run-a-q1", runId: "run-a", kind: "decision-required", question: "Which?", defaultText: null, source: "human", answer: "This way.", sent: false });
  await store.appendQuestion({ id: "run-t-q1", runId: "run-t", kind: "blocked", question: "Blocked?", defaultText: null, source: "default", answer: "Default.", sent: false });
  const human = new FakeHumanChannel([]);
  const { core, runtime } = makeCore({ store, humanChannel: human });
  await core.reconcile();
  await core.settle();
  assert.deepEqual(runtime.sends, [{ address: "t1", text: "This way." }, { address: "t2", text: "Default." }]);
  const stored = new Map(store.listQuestions().map((q) => [q.id, q]));
  assert.equal(stored.get("run-a-q1").sent, true);
  assert.equal(stored.get("run-t-q1").sent, true);
  assert.equal(human.questions.length, 0);
});

test("a running run with a stored unanswered question reprints it after a crash before the status save", async () => {
  const store = new MemoryStore();
  const worker = { runId: "run-r", machine: "local", address: "t1", folder: "/repo", sessionDir: "/tmp/s", sessionId: "run-r" };
  await store.createRun(runRecord("run-r", { status: "running", worker, cursor: 10 }));
  await store.appendQuestion({ id: "run-r-q1", runId: "run-r", kind: "decision-required", question: "Which way?", defaultText: null, source: null, answer: null, sent: false });
  const human = new FakeHumanChannel(["This way."]);
  const { core, runtime } = makeCore({ store, humanChannel: human });
  await core.reconcile();
  await core.settle();
  assert.deepEqual(human.questions, ["Which way?"]);
  assert.deepEqual(runtime.sends, [{ address: "t1", text: "This way." }]);
});

test("a failed save of a stopped question still leaves the pending question stored", async () => {
  const store = new MemoryStore();
  let failed = false;
  const saveRun = store.saveRun.bind(store);
  store.saveRun = async (record) => {
    if (!failed && record.status === "stopped") {
      failed = true;
      throw new Error("disk full");
    }
    await saveRun(record);
  };
  const runtime = new FakeRuntime();
  const core = createCore({
    runtime, store, labelReader: new FakeLabelReader({}),
    humanChannel: new FakeHumanChannel([]), log: () => {},
    model: "test/model", thinking: "high", parentAddress: "t0",
    createId: () => "new-run", sessionDirFor: (id) => "/tmp/sessions/" + id,
  });
  const run = await core.submit({ kind: "task", issue: null, text: "work", skill: null, ledgerExecution: null });
  await core.settle();
  runtime.pushEnvelope(run.worker.address, ["To: t0", "Subject: s", "Kind: decision-required", "", "Which way?", "", "Detail: ", "END-OF-ENVELOPE"].join("\n"));
  await core.settle();
  const pending = store.listQuestions().filter((q) => q.source == null);
  assert.equal(pending.length, 1);
  assert.equal(pending[0].answer, null);
});

test("a failed resend on an awaiting-human run does not abort reconcile of other runs", async () => {
  const store = new MemoryStore();
  const worker = (id, address) => ({ runId: id, machine: "local", address, folder: "/repo", sessionDir: "/tmp/s", sessionId: id });
  await store.createRun(runRecord("run-a", { createdSeq: 1, status: "awaiting-human", worker: worker("run-a", "t1") }));
  await store.createRun(runRecord("run-t", { createdSeq: 2, status: "terminal", worker: worker("run-t", "t2") }));
  await store.appendQuestion({ id: "run-a-q1", runId: "run-a", kind: "decision-required", question: "Which?", defaultText: null, source: "human", answer: "This way.", sent: false });
  await store.appendQuestion({ id: "run-t-q1", runId: "run-t", kind: "blocked", question: "Blocked?", defaultText: null, source: "default", answer: "Default.", sent: false });
  const runtime = new FakeRuntime();
  runtime.send = async (address, text) => {
    if (address === "t1") throw new Error("worker gone");
    runtime.sends.push({ address, text });
  };
  const { core, logs } = makeCore({ store, runtime });
  await core.reconcile();
  await core.settle();
  assert.deepEqual(runtime.sends, [{ address: "t2", text: "Default." }]);
  assert.equal(logs.some((line) => line.includes("run-a send failed: worker gone")), true);
  const stored = new Map(store.listQuestions().map((q) => [q.id, q]));
  assert.equal(stored.get("run-a-q1").sent, false);
  assert.equal(stored.get("run-t-q1").sent, true);
});

test("a failed resend on a stopped run does not pump waiting runs mid-reconcile", async () => {
  const store = new MemoryStore();
  const worker = { runId: "run-a", machine: "local", address: "old", folder: "/repo", sessionDir: "/tmp/s", sessionId: "run-a" };
  await store.createRun(runRecord("run-a", { createdSeq: 1, status: "stopped", worker }));
  await store.createRun(runRecord("run-b", { createdSeq: 2, status: "waiting" }));
  await store.appendQuestion({ id: "run-a-q1", runId: "run-a", kind: "decision-required", question: "Which?", defaultText: null, source: "human", answer: "This way.", sent: false });
  const runtime = new FakeRuntime();
  runtime.setFacts("old", { live: true, state: "running", turn: 0 });
  runtime.send = async () => { throw new Error("worker gone"); };
  const { core, logs } = makeCore({ store, runtime });
  await core.reconcile();
  await core.settle();
  assert.equal(logs.some((line) => line.includes("run-b recovered: waiting")), true);
  assert.equal(logs.some((line) => line.includes("run-b recovered: running reattached")), false);
  assert.equal(runtime.log.filter((entry) => entry.startsWith("waitForEnvelope:")).length, 1);
  assert.equal(core.getRun("run-a").status, "awaiting-human");
  assert.equal(core.getRun("run-b").status, "running");
});
