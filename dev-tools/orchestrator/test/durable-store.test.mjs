// dev-tools/orchestrator/test/durable-store.test.mjs
import { test } from "node:test";
import assert from "node:assert/strict";
import { mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { createDurableStore } from "../src/adapters/durable-store.mjs";

const runRecord = {
  id: "run-1", kind: "issue", issue: 400, text: null, skill: null,
  label: "agent:spec", status: "running",
  worker: { runId: "run-1", machine: "local", address: "t9", folder: "/repo", sessionDir: "/tmp/sessions/run-1", sessionId: "run-1" },
  workerHistory: [], createdSeq: 1,
};

test("store round trip reads one run and one human answer after reopen", async () => {
  const dir = mkdtempSync(join(tmpdir(), "orch-store-"));
  const path = join(dir, "runs.sqlite");
  const first = await createDurableStore(path);
  await first.createRun(runRecord);
  await first.appendQuestion({ id: "run-1-q1", runId: "run-1", kind: "decision-required", question: "Which way?", defaultText: null, source: "human", answer: "This way." });
  await first.close();

  const second = await createDurableStore(path);
  const read = await second.getRun("run-1");
  assert.deepEqual(read.worker, runRecord.worker);
  assert.equal(read.label, "agent:spec");
  assert.equal((await second.listRuns()).length, 1);
  const questions = await second.listQuestions();
  assert.equal(questions.length, 1);
  assert.equal(questions[0].source, "human");
  assert.equal(questions[0].answer, "This way.");
  await second.close();
});

test("latest snapshot wins for a repeated question id", async () => {
  const dir = mkdtempSync(join(tmpdir(), "orch-store-"));
  const store = await createDurableStore(join(dir, "runs.sqlite"));
  await store.createRun(runRecord);
  await store.appendQuestion({ id: "run-1-q1", runId: "run-1", kind: "blocked", question: "Blocked?", defaultText: null, source: null, answer: null });
  await store.appendQuestion({ id: "run-1-q1", runId: "run-1", kind: "blocked", question: "Blocked?", defaultText: null, source: "human", answer: "Unblocked." });
  const questions = await store.listQuestions();
  assert.equal(questions.length, 1);
  assert.equal(questions[0].answer, "Unblocked.");
  await store.close();
});
