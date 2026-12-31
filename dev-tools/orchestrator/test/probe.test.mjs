import { test } from "node:test";
import assert from "node:assert/strict";
import { createCore } from "../src/core.mjs";
import { FakeRuntime, MemoryStore, FakeLabelReader, FakeHumanChannel } from "./fakes.mjs";

function makeClock() {
  let nowMs = 0;
  let nextId = 1;
  const timers = new Map();
  return {
    now: () => nowMs,
    setTimer: (fn, ms) => { const id = nextId++; timers.set(id, { fn, at: nowMs + ms }); return id; },
    clearTimer: (id) => { timers.delete(id); },
    advance: (ms) => {
      nowMs += ms;
      for (const [id, t] of [...timers]) if (t.at <= nowMs) { timers.delete(id); t.fn(); }
    },
    pending: () => timers.size,
  };
}

function makeCore(clock, overrides = {}) {
  const runtime = overrides.runtime ?? new FakeRuntime();
  const store = overrides.store ?? new MemoryStore();
  const logs = [];
  let seq = 0;
  const core = createCore({
    runtime, store, labelReader: new FakeLabelReader({}),
    humanChannel: new FakeHumanChannel([]), log: (l) => logs.push(l),
    model: "test/model", thinking: "high", parentAddress: "t0",
    createId: () => "run-" + (++seq), sessionDirFor: (id) => "/tmp/sessions/" + id,
    probeIntervalMs: 1000, now: clock.now, setTimer: clock.setTimer, clearTimer: clock.clearTimer,
    ...overrides,
  });
  return { core, runtime, store, logs };
}

const factA = { live: true, state: "running", turn: 1 };
const factB = { live: true, state: "running", turn: 2 };

test("advancing past the interval probes one running worker through workerFacts only", async () => {
  const clock = makeClock();
  const { core, runtime, store } = makeCore(clock);
  const run = await core.submit({ kind: "task", issue: null, text: "work", skill: null, ledgerExecution: null });
  await core.settle();
  runtime.setFacts(run.worker.address, factA);
  clock.advance(1000);
  await core.settle();
  assert.equal(runtime.log.filter((e) => e.startsWith("workerFacts:")).length, 1);
  assert.equal(runtime.sends.length, 0);
  assert.equal(runtime.starts.length, 1);
  const probes = store.listProbes();
  assert.deepEqual([probes.length, probes[0].id, probes[0].workerAddress, probes[0].fact, probes[0].changed, probes[0].possiblyStuck, probes[0].at], [1, "run-1-p1", run.worker.address, "live|running|1", true, false, 1000]);
  const after = core.getRun(run.id);
  assert.deepEqual([after.lastFactAt, after.possiblyStuck], [1000, false]);
  assert.equal(clock.pending(), 1);
});

test("an unchanged probe sets possibly stuck and a changed fact clears it", async () => {
  const clock = makeClock();
  const { core, runtime, store, logs } = makeCore(clock);
  const run = await core.submit({ kind: "task", issue: null, text: "work", skill: null, ledgerExecution: null });
  await core.settle();
  runtime.setFacts(run.worker.address, factA);
  runtime.setFacts(run.worker.address, factA);
  runtime.setFacts(run.worker.address, factB);
  clock.advance(1000);
  await core.settle();
  clock.advance(1000);
  await core.settle();
  assert.equal(core.getRun(run.id).possiblyStuck, true);
  assert.equal(logs.filter((l) => l.includes("possibly stuck")).length, 1);
  clock.advance(1000);
  await core.settle();
  const after = core.getRun(run.id);
  assert.deepEqual([after.possiblyStuck, after.probeFact, after.lastFactAt], [false, "live|running|2", 3000]);
  assert.deepEqual(store.listProbes().map((p) => [p.id, p.changed, p.possiblyStuck]), [
    ["run-1-p1", true, false], ["run-1-p2", false, true], ["run-1-p3", true, false],
  ]);
});

const progressBlock = ["To: t0", "Subject: s", "Kind: progress", "", "Halfway.", "", "Next step: continue", "Detail: ", "END-OF-ENVELOPE"].join("\n");

test("a fresh progress envelope clears possibly stuck and resets the probe interval", async () => {
  const clock = makeClock();
  const { core, runtime, store } = makeCore(clock);
  const run = await core.submit({ kind: "task", issue: null, text: "work", skill: null, ledgerExecution: null });
  await core.settle();
  runtime.setFacts(run.worker.address, factA);
  runtime.setFacts(run.worker.address, factA);
  clock.advance(1000);
  await core.settle();
  clock.advance(1000);
  await core.settle();
  assert.equal(core.getRun(run.id).possiblyStuck, true);
  clock.advance(500);
  runtime.pushEnvelope(run.worker.address, progressBlock);
  await core.settle();
  const fresh = core.getRun(run.id);
  assert.deepEqual([fresh.possiblyStuck, fresh.probeFact, fresh.lastFactAt], [false, null, 2500]);
  clock.advance(500);
  await core.settle();
  assert.equal(store.listProbes().length, 2);
  clock.advance(500);
  await core.settle();
  assert.equal(store.listProbes().length, 3);
});

test("probe ids continue from stored probes after reconcile", async () => {
  const clock = makeClock();
  const store = new MemoryStore();
  const worker = { runId: "run-r", machine: "local", address: "t1", folder: "/repo", sessionDir: "/tmp/s", sessionId: "run-r" };
  await store.createRun({ id: "run-r", kind: "task", issue: null, text: "work", skill: null, label: null, status: "running", worker, workerHistory: [], createdSeq: 1, ledgerExecution: null, cursor: 0, lastFactAt: 0, probeFact: null, possiblyStuck: false });
  await store.appendProbe({ id: "run-r-p4", runId: "run-r", workerAddress: "t1", fact: "gone||", changed: true, possiblyStuck: false, at: 0 });
  const runtime = new FakeRuntime();
  const { core } = makeCore(clock, { store, runtime });
  await core.reconcile();
  await core.settle();
  runtime.setFacts("t1", factA);
  clock.advance(1000);
  await core.settle();
  assert.equal(store.listProbes().at(-1).id, "run-r-p5");
});

test("a failed probe store write logs and keeps the probe timer running", async () => {
  const clock = makeClock();
  const store = new MemoryStore();
  const append = store.appendProbe.bind(store);
  let fail = true;
  store.appendProbe = async (probe) => {
    if (fail) { fail = false; throw new Error("disk full"); }
    await append(probe);
  };
  const { core, runtime, logs } = makeCore(clock, { store });
  const run = await core.submit({ kind: "task", issue: null, text: "work", skill: null, ledgerExecution: null });
  await core.settle();
  runtime.setFacts(run.worker.address, factA);
  clock.advance(1000);
  await core.settle();
  assert.equal(logs.some((line) => line.includes("probe failed: disk full")), true);
  assert.equal(clock.pending() > 0, true);
  clock.advance(1000);
  await core.settle();
  const probes = store.listProbes();
  assert.equal(probes.length, 1);
  assert.equal(probes[0].id, "run-1-p1");
});

test("a fresh envelope during a probe write is not overwritten by stale probe state", async () => {
  const clock = makeClock();
  const store = new MemoryStore();
  const append = store.appendProbe.bind(store);
  let release = null;
  let hold = false;
  let enteredResolve = null;
  let entered = Promise.resolve();
  store.appendProbe = async (probe) => {
    if (hold) {
      hold = false;
      enteredResolve();
      await new Promise((resolve) => { release = resolve; });
    }
    await append(probe);
  };
  const { core, runtime, logs } = makeCore(clock, { store });
  const run = await core.submit({ kind: "task", issue: null, text: "work", skill: null, ledgerExecution: null });
  await core.settle();
  runtime.setFacts(run.worker.address, factA);
  runtime.setFacts(run.worker.address, factA);
  clock.advance(1000);
  await core.settle();
  hold = true;
  entered = new Promise((resolve) => { enteredResolve = resolve; });
  clock.advance(1000);
  await entered;
  runtime.pushEnvelope(run.worker.address, progressBlock);
  for (let i = 0; i < 20 && !logs.some((line) => line.includes("progress: Halfway.")); i++) await Promise.resolve();
  release();
  await core.settle();
  const after = core.getRun(run.id);
  assert.deepEqual([after.possiblyStuck, after.probeFact, after.lastFactAt], [false, null, 2000]);
});
