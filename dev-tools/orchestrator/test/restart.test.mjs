import { test } from "node:test";
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { chmodSync, mkdirSync, mkdtempSync, readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { delimiter, dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { createDurableStore } from "../src/adapters/durable-store.mjs";

const mainPath = join(dirname(fileURLToPath(import.meta.url)), "..", "src", "main.mjs");
const fakeHc = `#!/usr/bin/env node
import { appendFileSync, existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { spawn } from "node:child_process";
import { join } from "node:path";
const dir = process.env.ORCH_RESTART_DIR;
const stateDir = join(dir, "state");
mkdirSync(stateDir, { recursive: true });
const argv = process.argv.slice(2);
const command = argv[0];
if (command === "--delayed-done") {
  const outFile = argv[1];
  setTimeout(() => appendFileSync(outFile, "To: orchestrator\\nSubject: Done\\nKind: done\\n\\nFinished.\\n\\nEvidence: ok\\nDetail: fake\\nEND-OF-ENVELOPE\\n"), 1500);
} else if (command === "run") {
  let n = 1;
  try { n = Number(readFileSync(join(stateDir, "count.txt"), "utf8")) + 1; } catch {}
  writeFileSync(join(stateDir, "count.txt"), String(n));
  const address = "w" + n;
  writeFileSync(join(stateDir, address + ".out"), "To: orchestrator\\nSubject: Question\\nKind: decision-required\\n\\nWhich way?\\n\\nOptions:\\n- Left\\n- Right\\n\\nDetail: fake\\nEND-OF-ENVELOPE\\n");
  process.stdout.write(JSON.stringify({ address, cwd: process.cwd(), state: "running" }) + "\\n");
} else if (command === "get") {
  const address = argv[1];
  const turnFile = join(stateDir, address + ".turn");
  let turn = 0;
  try { turn = Number(readFileSync(turnFile, "utf8")); } catch {}
  writeFileSync(turnFile, String(turn + 1));
  process.stdout.write(JSON.stringify({ address, cwd: "/repo", state: "running", finished_ms: null, turn }) + "\\n");
} else if (command === "read") {
  const address = argv[1];
  let text = "";
  try { text = readFileSync(join(stateDir, address + ".out"), "utf8"); } catch {}
  process.stdout.write(JSON.stringify({ text }) + "\\n");
} else if (command === "wait") {
  const address = argv[1];
  const wanted = argv[argv.indexOf("--output") + 1];
  const outFile = join(stateDir, address + ".out");
  const initialLength = existsSync(outFile) ? readFileSync(outFile, "utf8").length : 0;
  const deadline = Date.now() + 3000;
  const timer = setInterval(() => {
    const text = existsSync(outFile) ? readFileSync(outFile, "utf8") : "";
    if ((text.length > initialLength && text.includes(wanted)) || Date.now() >= deadline) {
      clearInterval(timer);
      process.stdout.write(JSON.stringify({ state: "running" }) + "\\n");
    }
  }, 25);
} else if (command === "send") {
  const address = argv[1];
  const outFile = join(stateDir, address + ".out");
  appendFileSync(outFile, "To: orchestrator\\nSubject: Progress\\nKind: progress\\n\\nResumed work.\\n\\nNext step: finish\\nDetail: fake\\nEND-OF-ENVELOPE\\n");
  const child = spawn(process.execPath, [process.argv[1], "--delayed-done", outFile], { detached: true, stdio: "ignore" });
  child.unref();
}
`;

function waitFor(predicate, timeoutMs, label) {
  const deadline = Date.now() + timeoutMs;
  return new Promise((resolve, reject) => {
    const timer = setInterval(() => {
      if (predicate()) { clearInterval(timer); resolve(); }
      else if (Date.now() > deadline) { clearInterval(timer); reject(new Error("timeout waiting for " + label)); }
    }, 50);
  });
}

test("killing the loop mid-run and restarting it on the same store recovers the question and probes", async () => {
  const dir = mkdtempSync(join(tmpdir(), "orch-restart-"));
  const binDir = join(dir, "bin");
  mkdirSync(binDir);
  const hcPath = join(binDir, "hc");
  writeFileSync(hcPath, fakeHc);
  chmodSync(hcPath, 0o755);
  const storePath = join(dir, "runs.sqlite");
  const env = { ...process.env, PATH: binDir + delimiter + process.env.PATH, ORCH_RESTART_DIR: dir };
  const args = [mainPath, "--store", storePath, "--model", "test/model", "--parent", "t0", "--probe-interval", "1"];
  const first = spawn(process.execPath, args, { cwd: dir, env, stdio: ["pipe", "pipe", "pipe"] });
  let firstOut = "";
  first.stdout.on("data", (chunk) => { firstOut += chunk.toString(); });
  first.stdin.write("task work\n");
  await waitFor(() => firstOut.includes("Which way?"), 5000, "first question");
  first.kill("SIGKILL");
  await new Promise((resolve) => first.once("exit", resolve));
  const second = spawn(process.execPath, args, { cwd: dir, env, stdio: ["pipe", "pipe", "pipe"] });
  const secondExit = new Promise((resolve) => second.once("exit", resolve));
  let secondOut = "";
  let secondErr = "";
  second.stdout.on("data", (chunk) => { secondOut += chunk.toString(); });
  second.stderr.on("data", (chunk) => { secondErr += chunk.toString(); });
  let code;
  try {
    await waitFor(() => secondOut.includes("Which way?"), 5000, "reprinted question");
    second.stdin.write("Go left.\n");
    await waitFor(() => secondOut.includes("progress: Resumed work."), 10000, "progress envelope");
    await new Promise((resolve) => setTimeout(resolve, 1900));
    second.stdin.end();
    code = await secondExit;
  } finally {
    if (second.exitCode === null) {
      second.kill("SIGKILL");
      await secondExit;
    }
  }
  assert.equal(code, 0, secondErr);
  const store = await createDurableStore(storePath);
  let runs;
  let questions;
  let probes;
  try {
    runs = await store.listRuns();
    questions = await store.listQuestions();
    probes = await store.listProbes();
  } finally {
    await store.close();
  }
  assert.equal(runs.length, 1);
  assert.equal(runs[0].status, "terminal");
  assert.equal(runs[0].cursor > 0, true);
  assert.equal(questions.some((q) => q.answer === "Go left." && q.sent === true), true);
  assert.equal(probes.length >= 1, true);
  assert.equal(probes[0].runId, runs[0].id);
});
