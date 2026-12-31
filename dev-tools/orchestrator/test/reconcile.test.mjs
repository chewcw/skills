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
