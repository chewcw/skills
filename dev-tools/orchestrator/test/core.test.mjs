import { test } from "node:test";
import assert from "node:assert/strict";
import { createCore } from "../src/core.mjs";
import { FakeRuntime, MemoryStore, FakeLabelReader, FakeHumanChannel } from "./fakes.mjs";

function makeCore(overrides = {}) {
  const logs = [];
  let seq = 0;
  const core = createCore({
    runtime: new FakeRuntime(),
    store: new MemoryStore(),
    labelReader: new FakeLabelReader({ 400: [{ labels: ["agent:spec"], closed: false }] }),
    humanChannel: new FakeHumanChannel([]),
    log: (line) => logs.push(line),
    model: "test/model",
    parentAddress: "t0",
    createId: () => "run-" + (++seq),
    sessionDirFor: (runId) => "/tmp/sessions/" + runId,
    ...overrides,
  });
  return { core, logs };
}

const doneBlock = (subject) => ["To: t0", "Subject: " + subject, "Kind: done", "", "Finished.", "", "Evidence: ok", "Detail: /tmp/d.md", "END-OF-ENVELOPE"].join("\n");

test("issue job records the current label and the worker fields", async () => {
  const { core } = makeCore();
  const run = await core.submit({ kind: "issue", issue: 400, text: null, skill: null, ledgerExecution: null });
  await core.settle();
  assert.equal(run.label, "agent:spec");
  assert.equal(run.status, "running");
  assert.deepEqual(
    [run.worker.machine, run.worker.address, run.worker.folder, run.worker.sessionDir, run.worker.sessionId],
    ["local", "t1", "/repo", "/tmp/sessions/run-1", "run-1"],
  );
});
test("six jobs start four workers and hold two waiting", async () => {
  const labels = {};
  for (let n = 401; n <= 406; n++) labels[n] = [{ labels: ["agent:spec"], closed: false }];
  const runtime = new FakeRuntime();
  const { core } = makeCore({ runtime, labelReader: new FakeLabelReader(labels) });
  for (let n = 401; n <= 406; n++) await core.submit({ kind: "issue", issue: n, text: null, skill: null, ledgerExecution: null });
  await core.settle();
  assert.equal(runtime.starts.length, 4);
  assert.equal(core.listRuns().filter((r) => r.status === "waiting").length, 2);
});
test("progress logs one line and sends nothing", async () => {
  const runtime = new FakeRuntime();
  const { core, logs } = makeCore({ runtime });
  const run = await core.submit({ kind: "task", issue: null, text: "fix it", skill: null, ledgerExecution: null });
  runtime.pushEnvelope(run.worker.address, ["To: t0", "Subject: s", "Kind: progress", "", "Halfway.", "", "Next step: continue", "Detail: ", "END-OF-ENVELOPE"].join("\n"));
  await core.settle();
  assert.equal(runtime.sends.length, 0);
  assert.equal(logs.filter((l) => l.includes("progress:")).length, 1);
  assert.equal(core.getRun(run.id).status, "running");
});
test("free task done ends the run, sends nothing, and frees the slot", async () => {
  const runtime = new FakeRuntime();
  const { core } = makeCore({ runtime, cap: 1 });
  const first = await core.submit({ kind: "task", issue: null, text: "one", skill: null, ledgerExecution: null });
  const second = await core.submit({ kind: "task", issue: null, text: "two", skill: null, ledgerExecution: null });
  assert.equal(core.getRun(second.id).status, "waiting");
  runtime.pushEnvelope(first.worker.address, doneBlock("one"));
  await core.settle();
  assert.equal(core.getRun(first.id).status, "terminal");
  assert.equal(runtime.sends.length, 0);
  assert.equal(runtime.starts.length, 2);
});
test("issue job with zero or two agent labels is refused with no run", async () => {
  const { core, logs } = makeCore({ labelReader: new FakeLabelReader({ 400: [{ labels: [], closed: false }], 401: [{ labels: ["agent:spec", "agent:plan"], closed: false }] }) });
  assert.equal(await core.submit({ kind: "issue", issue: 400, text: null, skill: null, ledgerExecution: null }), null);
  assert.equal(await core.submit({ kind: "issue", issue: 401, text: null, skill: null, ledgerExecution: null }), null);
  assert.equal(core.listRuns().length, 0);
  assert.equal(logs.filter((l) => l.includes("refused")).length, 2);
});
test("a new run stores recovery fields and an answered default is stored unsent then sent", async () => {
  const runtime = new FakeRuntime();
  const store = new MemoryStore();
  const history = [];
  const append = store.appendQuestion.bind(store);
  store.appendQuestion = async (question) => {
    history.push(structuredClone(question));
    await append(question);
  };
  let seq = 0;
  const core = createCore({
    runtime, store,
    labelReader: new FakeLabelReader({ 400: [{ labels: ["agent:spec"], closed: false }] }),
    humanChannel: new FakeHumanChannel([]),
    log: () => {}, model: "test/model", parentAddress: "t0",
    createId: () => "run-" + (++seq),
    sessionDirFor: (runId) => "/tmp/sessions/" + runId,
  });
  const run = await core.submit({ kind: "task", issue: null, text: "work", skill: null, ledgerExecution: null });
  await core.settle();
  assert.equal(run.ledgerExecution, null);
  assert.equal(run.cursor, 0);
  assert.equal(Object.hasOwn(run, "lastFactAt"), true);
  assert.equal(run.probeFact, null);
  assert.equal(run.possiblyStuck, false);
  runtime.pushEnvelope(run.worker.address, ["To: t0", "Subject: s", "Kind: decision-required", "", "Which way?", "", "Default: Keep going with the current approach.", "Detail: ", "END-OF-ENVELOPE"].join("\n"));
  await core.settle();
  assert.equal(history.length, 2);
  assert.equal(history[0].sent, false);
  assert.equal(history[1].sent, true);
});
test("pending human question is stored unanswered before the answer is delivered", async () => {
  const runtime = new FakeRuntime();
  const store = new MemoryStore();
  const history = [];
  const append = store.appendQuestion.bind(store);
  store.appendQuestion = async (question) => {
    history.push(structuredClone(question));
    await append(question);
  };
  let release;
  let pendingSnapshot = null;
  const humanChannel = {
    questions: [],
    ask(question) {
      this.questions.push(question);
      pendingSnapshot = store.listQuestions();
      return new Promise((resolve) => { release = resolve; });
    },
  };
  let seq = 0;
  const core = createCore({
    runtime, store,
    labelReader: new FakeLabelReader({}),
    humanChannel,
    log: () => {}, model: "test/model", parentAddress: "t0",
    createId: () => "run-" + (++seq),
    sessionDirFor: (runId) => "/tmp/sessions/" + runId,
  });
  const run = await core.submit({ kind: "task", issue: null, text: "work", skill: null, ledgerExecution: null });
  await core.settle();
  runtime.pushEnvelope(run.worker.address, ["To: t0", "Subject: s", "Kind: decision-required", "", "Which way?", "", "Options:", "- A: one", "- B: two", "", "Detail: ", "END-OF-ENVELOPE"].join("\n"));
  await new Promise((resolve) => setTimeout(resolve, 20));
  assert.deepEqual(humanChannel.questions, ["Which way?"]);
  assert.equal(pendingSnapshot.length, 1);
  assert.equal(pendingSnapshot[0].source, null);
  assert.equal(pendingSnapshot[0].answer, null);
  assert.equal(pendingSnapshot[0].sent, false);
  assert.equal(history.length, 1);
  assert.equal(history[0].source, null);
  assert.equal(history[0].answer, null);
  assert.equal(history[0].sent, false);
  release("This way.");
  await core.settle();
  assert.equal(history.length, 3);
  assert.equal(history[1].source, "human");
  assert.equal(history[1].answer, "This way.");
  assert.equal(history[1].sent, false);
  assert.equal(history[2].source, "human");
  assert.equal(history[2].answer, "This way.");
  assert.equal(history[2].sent, true);
  const stored = store.listQuestions();
  assert.equal(stored.length, 1);
  assert.equal(stored[0].source, "human");
  assert.equal(stored[0].sent, true);
});
test("a progress envelope advances the stored cursor", async () => {
  const runtime = new FakeRuntime();
  const store = new MemoryStore();
  const { core } = makeCore({ runtime, store });
  const run = await core.submit({ kind: "task", issue: null, text: "work", skill: null, ledgerExecution: null });
  await core.settle();
  runtime.pushEnvelope(run.worker.address, ["To: t0", "Subject: s", "Kind: progress", "", "Halfway.", "", "Next step: continue", "Detail: ", "END-OF-ENVELOPE"].join("\n"));
  await core.settle();
  assert.equal(core.getRun(run.id).cursor > 0, true);
  assert.equal((await store.getRun(run.id)).cursor, core.getRun(run.id).cursor);
});
