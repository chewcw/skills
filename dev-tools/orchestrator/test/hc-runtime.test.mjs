import { test } from "node:test";
import assert from "node:assert/strict";
import { mkdtempSync, readFileSync, writeFileSync, chmodSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, dirname } from "node:path";
import { fileURLToPath } from "node:url";
import { createHcRuntime } from "../src/adapters/hc-runtime.mjs";
import { parseEnvelope, takeEnvelope } from "../src/envelope.mjs";

const binDir = join(dirname(fileURLToPath(import.meta.url)), "fixtures", "bin");

function setup() {
  const dir = mkdtempSync(join(tmpdir(), "hc-fake-"));
  const logPath = join(dir, "argv.log");
  const readPath = join(dir, "read.txt");
  writeFileSync(readPath, "");
  chmodSync(join(binDir, "hc"), 0o755);
  process.env.PATH = binDir + ":" + process.env.PATH;
  process.env.HC_FAKE_LOG = logPath;
  process.env.HC_FAKE_READ = readPath;
  delete process.env.HC_FAKE_GET_JSON;
  delete process.env.HC_FAKE_GET_FAIL;
  const calls = () => readFileSync(logPath, "utf8").trim().split("\n").filter(Boolean).map((l) => JSON.parse(l).argv);
  return { dir, readPath, calls };
}

test("startWorker passes model, thinking, session, parent, and run label to hc run", async () => {
  const { calls } = setup();
  const runtime = createHcRuntime({ parentAddress: "t0", cwd: "/repo" });
  const started = await runtime.startWorker({
    taskText: "do the work", model: "prov/model-x", thinking: "high",
    sessionId: "run-1", sessionDir: "/tmp/sessions/run-1", parentAddress: "", runLabel: "run-1",
  });
  assert.deepEqual(started, { machine: "local", address: "t9", folder: "/repo" });
  const argv = calls().find((a) => a[0] === "run");
  assert.equal(argv.includes("--bg"), true);
  assert.equal(argv[argv.indexOf("--parent") + 1], "t0");
  assert.equal(argv[argv.indexOf("--label") + 1], "run=run-1");
  assert.equal(argv[argv.indexOf("--model") + 1], "prov/model-x");
  assert.equal(argv[argv.indexOf("--thinking") + 1], "high");
  assert.equal(argv[argv.indexOf("--session-id") + 1], "run-1");
  assert.equal(argv[argv.indexOf("--session-dir") + 1], "/tmp/sessions/run-1");
  assert.equal(argv.at(-1), "do the work");
});

test("send passes the address and the exact text", async () => {
  const { calls } = setup();
  const runtime = createHcRuntime({ parentAddress: "t0", cwd: "/repo" });
  await runtime.send("t9", "Keep going word for word.");
  assert.deepEqual(calls().at(-1), ["send", "t9", "Keep going word for word."]);
});

const block = "Kind: progress\nnoise\nEND-OF-ENVELOPE\n";

test("waitForEnvelope returns the first unseen sentinel block and next cursor", async () => {
  const { readPath } = setup();
  const runtime = createHcRuntime({ parentAddress: "t0", cwd: "/repo" });
  writeFileSync(readPath, "preamble\n" + block + "after\n");
  const first = await runtime.waitForEnvelope("t9", 0);
  assert.match(first.raw, /END-OF-ENVELOPE/);
  assert.equal(first.cursor, 9 + block.length);
  writeFileSync(readPath, "preamble\n" + block + "after\nKind: done\nEND-OF-ENVELOPE\n");
  const second = await runtime.waitForEnvelope("t9", first.cursor);
  assert.match(second.raw, /Kind: done/);
  assert.doesNotMatch(second.raw, /Kind: progress/);
});

test("a resumed worker start uses the stored folder instead of loop cwd", async () => {
  const { calls } = setup();
  const runtime = createHcRuntime({ parentAddress: "t0", cwd: "/repo" });
  const started = await runtime.startWorker({
    taskText: "resume", model: "prov/model-x", thinking: "high",
    sessionId: "run-1", sessionDir: "/tmp/sessions/run-1", parentAddress: "t0", runLabel: "run-1", folder: "/stored/folder",
  });
  assert.equal(started.folder, "/stored/folder");
  const argv = calls().find((a) => a[0] === "run");
  assert.equal(argv[argv.indexOf("--cwd") + 1], "/stored/folder");
});

test("workerFacts maps finished_ms null to live and a failed get to gone", async () => {
  setup();
  const runtime = createHcRuntime({ parentAddress: "t0", cwd: "/repo" });
  assert.deepEqual(await runtime.workerFacts("t9"), { live: true, state: "running", turn: 2 });
  process.env.HC_FAKE_GET_JSON = JSON.stringify({ address: "t9", state: "done", turn: 9, finished_ms: 123 });
  assert.deepEqual(await runtime.workerFacts("t9"), { live: false, state: "done", turn: 9 });
  process.env.HC_FAKE_GET_FAIL = "1";
  assert.deepEqual(await runtime.workerFacts("t9"), { live: false, state: null, turn: null });
});

test("unreadEnvelope reads once at the stored cursor", async () => {
  const { readPath, calls } = setup();
  const runtime = createHcRuntime({ parentAddress: "t0", cwd: "/repo" });
  writeFileSync(readPath, "preamble\n" + block);
  assert.equal(await runtime.unreadEnvelope("t9", 9 + block.length), null);
  const found = await runtime.unreadEnvelope("t9", 9);
  assert.match(found.raw, /Kind: progress/);
  assert.equal(found.cursor, 9 + block.length);
  assert.equal(calls().filter((a) => a[0] === "wait").length, 0);
});

test("captured pi TUI read text through the runtime parses as done", async () => {
  const { readPath } = setup();
  const fixture = readFileSync(join(binDir, "..", "pi-tui-done-read.txt"), "utf8");
  writeFileSync(readPath, fixture);
  const runtime = createHcRuntime({ parentAddress: "t0", cwd: "/repo" });
  const first = await runtime.waitForEnvelope("t9", 0);
  const took = takeEnvelope(first.raw);
  assert.equal(took !== null, true);
  const parsed = parseEnvelope(took.block);
  assert.equal(parsed.ok, true);
  assert.equal(parsed.envelope.kind, "done");
  assert.equal(parsed.envelope.subject, "Captured done");
  assert.equal(parsed.envelope.outcome, "Capture complete.");
});
