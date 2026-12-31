import { test } from "node:test";
import assert from "node:assert/strict";
import { mkdtempSync, readFileSync, writeFileSync, chmodSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, dirname } from "node:path";
import { fileURLToPath } from "node:url";
import { createHcRuntime } from "../src/adapters/hc-runtime.mjs";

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

test("waitForEnvelope returns the first unseen sentinel block", async () => {
  const { readPath } = setup();
  const runtime = createHcRuntime({ parentAddress: "t0", cwd: "/repo" });
  const block = "Kind: progress\nnoise\nEND-OF-ENVELOPE\n";
  writeFileSync(readPath, "preamble\n" + block + "after\n");
  const first = await runtime.waitForEnvelope("t9");
  assert.match(first, /END-OF-ENVELOPE/);
  writeFileSync(readPath, "preamble\n" + block + "after\nKind: done\nEND-OF-ENVELOPE\n");
  const second = await runtime.waitForEnvelope("t9");
  assert.match(second, /Kind: done/);
  assert.doesNotMatch(second, /Kind: progress/);
});
