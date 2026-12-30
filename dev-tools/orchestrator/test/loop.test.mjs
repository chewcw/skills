import { test } from "node:test";
import assert from "node:assert/strict";
import { createCore } from "../src/core.mjs";
import { createLoop, StdinHumanChannel } from "../src/loop.mjs";
import { FakeRuntime, MemoryStore, FakeLabelReader, FakeHumanChannel } from "./fakes.mjs";

async function* linesOf(items) { for (const item of items) yield item; }

function makeCore(runtime, humanChannel) {
  let seq = 0;
  return createCore({
    runtime, store: new MemoryStore(),
    labelReader: new FakeLabelReader({ 400: [{ labels: ["agent:spec"], closed: false }] }),
    humanChannel, log: () => {},
    model: "test/model", thinking: "high", parentAddress: "t0",
    createId: () => "run-" + (++seq),
    sessionDirFor: (runId) => "/tmp/sessions/" + runId,
  });
}

test("issue and task lines create runs through the line loop", async () => {
  const runtime = new FakeRuntime();
  const core = makeCore(runtime, new FakeHumanChannel([]));
  const loop = createLoop({ core, humanChannel: new FakeHumanChannel([]), readLine: linesOf(["issue 400", "task fix the flaky test skill retro", "bogus line", ""]), writeLine: () => {}, plansDir: "/nonexistent/plans", sddDir: "/nonexistent/sdd" });
  await loop.start();
  await core.settle();
  assert.equal(runtime.starts.length, 2);
  assert.match(runtime.starts[1].taskText, /^Skill: retro$/m);
  assert.equal(core.listRuns().length, 2);
});

test("the next line after a stopped question is the human answer", async () => {
  const runtime = new FakeRuntime();
  const printed = [];
  const channel = new StdinHumanChannel((line) => printed.push(line));
  const core = makeCore(runtime, channel);
  const queue = ["task work"];
  let waiter = null;
  let ended = false;
  const readLine = {
    [Symbol.asyncIterator]() {
      return {
        next() {
          if (queue.length) return Promise.resolve({ value: queue.shift(), done: false });
          if (ended) return Promise.resolve({ done: true });
          return new Promise((resolve) => { waiter = resolve; });
        },
      };
    },
  };
  const loop = createLoop({ core, humanChannel: channel, readLine, writeLine: (l) => printed.push(l), plansDir: "/nonexistent/plans", sddDir: "/nonexistent/sdd" });
  const runPromise = loop.start();
  await new Promise((r) => setTimeout(r, 20));
  const run = core.listRuns()[0];
  runtime.pushEnvelope(run.worker.address, ["To: t0", "Subject: s", "Kind: blocked", "", "Blocker: stuck here", "Needed: a fact", "Detail: ", "END-OF-ENVELOPE"].join("\n"));
  await new Promise((r) => setTimeout(r, 20));
  assert.equal(printed.some((l) => l.includes("stuck here")), true);
  queue.push("Here is the fact.");
  if (waiter) { const resolve = waiter; waiter = null; resolve({ value: queue.shift(), done: false }); }
  await new Promise((r) => setTimeout(r, 20));
  ended = true;
  if (waiter) { const resolve = waiter; waiter = null; resolve({ done: true }); }
  await runPromise;
  await core.settle();
  assert.deepEqual(runtime.sends, [{ address: run.worker.address, text: "Here is the fact." }]);
});
