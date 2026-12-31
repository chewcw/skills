// dev-tools/orchestrator/test/core-policy.test.mjs
import { test } from "node:test";
import assert from "node:assert/strict";
import { createCore } from "../src/core.mjs";
import { FakeRuntime, MemoryStore, FakeLabelReader, FakeHumanChannel } from "./fakes.mjs";

function makeCore(runtime, humanChannel, store = new MemoryStore()) {
  let seq = 0;
  return createCore({
    runtime, store,
    labelReader: new FakeLabelReader({}),
    humanChannel,
    log: () => {},
    model: "test/model",
    parentAddress: "t0",
    createId: () => "run-" + (++seq),
    sessionDirFor: (runId) => "/tmp/sessions/" + runId,
  });
}

const decision = (defaultText) => {
  const lines = ["To: t0", "Subject: s", "Kind: decision-required", "", "Which way?", "", "Options:", "- A: one", "- B: two", ""];
  if (defaultText != null) lines.push("Default: " + defaultText);
  lines.push("Detail: ", "END-OF-ENVELOPE");
  return lines.join("\n");
};

test("safe default goes to the worker word for word and records source default", async () => {
  const runtime = new FakeRuntime();
  const store = new MemoryStore();
  const core = makeCore(runtime, new FakeHumanChannel([]), store);
  const run = await core.submit({ kind: "task", issue: null, text: "work", skill: null, ledgerExecution: null });
  runtime.pushEnvelope(run.worker.address, decision("Keep going with the current approach."));
  await core.settle();
  assert.deepEqual(runtime.sends, [{ address: run.worker.address, text: "Keep going with the current approach." }]);
  const q = store.listQuestions().at(-1);
  assert.equal(q.source, "default");
  assert.equal(q.answer, "Keep going with the current approach.");
});

test("unsafe default sends nothing and the human answer reaches the worker", async () => {
  const runtime = new FakeRuntime();
  const store = new MemoryStore();
  const human = new FakeHumanChannel(["Do the safe thing instead."]);
  const core = makeCore(runtime, human, store);
  const run = await core.submit({ kind: "task", issue: null, text: "work", skill: null, ledgerExecution: null });
  runtime.pushEnvelope(run.worker.address, decision("Merge it into main."));
  await core.settle();
  assert.deepEqual(human.questions, ["Which way?"]);
  assert.deepEqual(runtime.sends, [{ address: run.worker.address, text: "Do the safe thing instead." }]);
  const q = store.listQuestions().at(-1);
  assert.equal(q.source, "human");
  assert.equal(q.answer, "Do the safe thing instead.");
});

test("missing default stops only that run while a second run continues", async () => {
  const runtime = new FakeRuntime();
  const human = new FakeHumanChannel(["Answer for one."]);
  const core = makeCore(runtime, human);
  const one = await core.submit({ kind: "task", issue: null, text: "one", skill: null, ledgerExecution: null });
  const two = await core.submit({ kind: "task", issue: null, text: "two", skill: null, ledgerExecution: null });
  runtime.pushEnvelope(one.worker.address, decision(null));
  runtime.pushEnvelope(two.worker.address, decision("Keep going with the current approach."));
  await core.settle();
  assert.deepEqual(runtime.sends.map((s) => s.text).sort(), ["Answer for one.", "Keep going with the current approach."]);
});

test("safe default on a second run is not blocked by a first run waiting for the human", async () => {
  const runtime = new FakeRuntime();
  let release;
  const human = {
    questions: [],
    ask(question) {
      this.questions.push(question);
      return new Promise((resolve) => { release = resolve; });
    },
  };
  const core = makeCore(runtime, human);
  const tick = () => new Promise((r) => setTimeout(r, 20));
  const one = await core.submit({ kind: "task", issue: null, text: "one", skill: null, ledgerExecution: null });
  const two = await core.submit({ kind: "task", issue: null, text: "two", skill: null, ledgerExecution: null });
  runtime.pushEnvelope(one.worker.address, decision(null));
  await tick();
  runtime.pushEnvelope(two.worker.address, decision("Keep going with the current approach."));
  await tick();
  assert.deepEqual(runtime.sends, [{ address: two.worker.address, text: "Keep going with the current approach." }]);
  assert.equal(core.getRun(one.id).status, "stopped");
  release("Answer for one.");
  await core.settle();
  assert.deepEqual(runtime.sends.map((s) => s.text), ["Keep going with the current approach.", "Answer for one."]);
});

test("blocked envelope stops the run and asks once", async () => {
  const runtime = new FakeRuntime();
  const human = new FakeHumanChannel(["Here is the missing fact."]);
  const core = makeCore(runtime, human);
  const run = await core.submit({ kind: "task", issue: null, text: "work", skill: null, ledgerExecution: null });
  const blocked = ["To: t0", "Subject: s", "Kind: blocked", "", "Blocker: missing config value", "Needed: the value from the maintainer", "Detail: /tmp/d.md", "END-OF-ENVELOPE"].join("\n");
  runtime.pushEnvelope(run.worker.address, blocked);
  await core.settle();
  assert.equal(human.questions.length, 1);
  assert.match(human.questions[0], /missing config value/);
  assert.deepEqual(runtime.sends, [{ address: run.worker.address, text: "Here is the missing fact." }]);
});
