#!/usr/bin/env node
import { spawn } from "node:child_process";
import { existsSync, mkdtempSync, readFileSync, readdirSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { delimiter, dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { createDurableStore } from "../src/adapters/durable-store.mjs";

const demoDir = dirname(fileURLToPath(import.meta.url));
const orchestratorDir = dirname(demoDir);
const mainPath = join(orchestratorDir, "src", "main.mjs");
const fixturesBin = join(demoDir, "fixtures", "bin");
const SAFE_DEFAULT = "Keep going with the current approach.";
const DEADLINE_MS = 30000;

function fail(scenario, detail) {
  console.log(`FAIL ${scenario} ${detail}`);
  process.exit(1);
}

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

function readStateOuts(tempDir) {
  const stateDir = join(tempDir, "state");
  if (!existsSync(stateDir)) return [];
  return readdirSync(stateDir)
    .filter((name) => name.endsWith(".out"))
    .map((name) => readFileSync(join(stateDir, name), "utf8"));
}

function doneCount(tempDir) {
  return readStateOuts(tempDir).join("").split("Kind: done").length - 1;
}

function readHcLog(tempDir) {
  const logFile = join(tempDir, "hc.log");
  if (!existsSync(logFile)) return [];
  return readFileSync(logFile, "utf8")
    .split("\n")
    .filter(Boolean)
    .map((line) => JSON.parse(line));
}

async function runScenario(scenario, options) {
  const tempDir = mkdtempSync(join(tmpdir(), `orchestrator-demo-${scenario}-`));
  if (options.neg) writeFileSync(join(tempDir, "neg"), "");
  const storePath = join(tempDir, "runs.sqlite");
  const child = spawn(process.execPath, [mainPath, "--store", storePath, "--model", "demo/model", "--thinking", "high"], {
    cwd: tempDir,
    env: {
      ...process.env,
      PATH: `${fixturesBin}${delimiter}${process.env.PATH}`,
      ORCH_DEMO_DIR: tempDir,
    },
    stdio: ["pipe", "pipe", "pipe"],
  });
  let stdout = "";
  let stderr = "";
  child.stdout.on("data", (chunk) => { stdout += chunk.toString(); });
  child.stderr.on("data", (chunk) => { stderr += chunk.toString(); });
  const exitPromise = new Promise((resolve) => child.once("exit", (code) => resolve(code)));
  for (const line of options.lines) child.stdin.write(line + "\n");

  const deadline = Date.now() + DEADLINE_MS;
  let completeSince = null;
  while (Date.now() < deadline) {
    if (child.exitCode !== null) break;
    if (options.isComplete({ stdout, tempDir })) {
      if (completeSince === null) completeSince = Date.now();
      if (Date.now() - completeSince >= 500) break;
    } else {
      completeSince = null;
    }
    await sleep(50);
  }
  if (child.exitCode === null) child.stdin.end();
  const code = await Promise.race([exitPromise, sleep(10000).then(() => "timeout")]);
  if (code === "timeout") {
    child.kill("SIGKILL");
    fail(scenario, `loop child did not exit within 10s of stdin close (temp ${tempDir}, stderr: ${stderr.trim()})`);
  }
  if (code !== 0) {
    fail(scenario, `loop child exited ${code} (temp ${tempDir}, stderr: ${stderr.trim()})`);
  }

  const store = await createDurableStore(storePath);
  let runs;
  let questions;
  try {
    runs = await store.listRuns();
    questions = await store.listQuestions();
  } finally {
    await store.close();
  }
  return { tempDir, runs, questions, hcLog: readHcLog(tempDir), stdout };
}

function cleanup(tempDir) {
  rmSync(tempDir, { recursive: true, force: true });
}

async function positive() {
  const scenario = "positive";
  const result = await runScenario(scenario, {
    lines: ["issue 400", "task fix the flaky test"],
    isComplete: ({ stdout, tempDir }) =>
      stdout.includes("done: label unchanged (agent:plan)") && doneCount(tempDir) >= 3,
  });
  const { runs, questions, hcLog, tempDir } = result;
  const issueRun = runs.find((run) => run.kind === "issue" && run.issue === 400);
  const taskRun = runs.find((run) => run.kind === "task");
  if (!issueRun) fail(scenario, `issue run missing (temp ${tempDir})`);
  if (!taskRun) fail(scenario, `task run missing (temp ${tempDir})`);
  const workerCount = issueRun.workerHistory.length + (issueRun.worker ? 1 : 0);
  if (workerCount !== 2) fail(scenario, `issue run holds ${workerCount} worker records, expected 2 (history ${issueRun.workerHistory.length}, current ${issueRun.worker ? 1 : 0})`);
  if (issueRun.workerHistory[0]?.address === issueRun.worker?.address) fail(scenario, `issue run workers share address ${issueRun.worker?.address}`);
  if (issueRun.status !== "awaiting-human") fail(scenario, `issue run status ${issueRun.status}, expected awaiting-human`);
  if (taskRun.status !== "terminal") fail(scenario, `task run status ${taskRun.status}, expected terminal`);
  const defaultQuestions = questions.filter((q) => q.source === "default");
  if (defaultQuestions.length !== 1) fail(scenario, `expected one default question, found ${defaultQuestions.length}`);
  if (defaultQuestions[0].answer !== SAFE_DEFAULT) fail(scenario, `default answer ${JSON.stringify(defaultQuestions[0].answer)}, expected ${JSON.stringify(SAFE_DEFAULT)}`);
  const sends = hcLog.filter((argv) => argv[0] === "send");
  if (sends.length !== 1) fail(scenario, `expected one send call, found ${sends.length}`);
  if (sends[0][2] !== SAFE_DEFAULT) fail(scenario, `send text ${JSON.stringify(sends[0][2])}, expected ${JSON.stringify(SAFE_DEFAULT)}`);
  const specAddress = issueRun.workerHistory[0]?.address;
  if (sends[0][1] !== specAddress) fail(scenario, `send target ${sends[0][1]}, expected spec worker ${specAddress}`);
  console.log("PASS positive");
  cleanup(tempDir);
}

async function negative() {
  const scenario = "negative";
  const result = await runScenario(scenario, {
    neg: true,
    lines: ["issue 400"],
    isComplete: ({ stdout }) => stdout.includes("done: label unchanged (agent:spec)"),
  });
  const { runs, hcLog, tempDir } = result;
  const issueRun = runs.find((run) => run.kind === "issue" && run.issue === 400);
  if (!issueRun) fail(scenario, `issue run missing (temp ${tempDir})`);
  if (issueRun.status !== "awaiting-human") fail(scenario, `issue run status ${issueRun.status}, expected awaiting-human`);
  const runsStarted = hcLog.filter((argv) => argv[0] === "run");
  if (runsStarted.length !== 1) fail(scenario, `expected exactly one run call, found ${runsStarted.length} (temp ${tempDir})`);
  console.log("PASS negative");
  cleanup(tempDir);
}

await positive();
await negative();
process.exit(0);
