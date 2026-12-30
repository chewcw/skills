import { spawn } from "node:child_process";
import { appendFileSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const spikeDir = dirname(fileURLToPath(import.meta.url));
const logPath = join(spikeDir, "run.log");
const args = process.argv.slice(2);
const flow = args[0];
const flagValue = (name) => { const i = args.indexOf(name); return i >= 0 ? args[i + 1] : undefined; };
const corruptWorker = flagValue("--corrupt-expect");

function logLine(line) { appendFileSync(logPath, `${line}\n`); console.log(line); }
function checkEq(worker, field, expected, actual) {
  if (String(expected) !== String(actual)) throw new Error(`MISMATCH worker=${worker} field=${field} expected=${expected} actual=${actual}`);
  logLine(`CHECK worker=${worker} field=${field} ok`);
}
function startChild(childArgs) {
  const child = spawn(process.execPath, [join(spikeDir, "worker.mjs"), ...childArgs], { cwd: spikeDir, stdio: ["ignore", "pipe", "pipe"] });
  const events = [];
  let buffer = "";
  child.stdout.on("data", (chunk) => {
    buffer += chunk;
    const lines = buffer.split("\n");
    buffer = lines.pop();
    for (const line of lines) {
      if (!line.trim()) continue;
      logLine(line);
      try { events.push(JSON.parse(line)); } catch { events.push({ ev: "RAW", line }); }
    }
  });
  child.stderr.on("data", (chunk) => { for (const line of String(chunk).split("\n")) if (line.trim()) logLine(`STDERR ${line}`); });
  const exited = new Promise((resolve) => child.on("exit", (code, signal) => resolve({ code, signal })));
  return { child, events, exited };
}
async function waitForEvents(handle, ev, count) {
  const start = Date.now();
  while (Date.now() - start < 30000) {
    const found = handle.events.filter((event) => event.ev === ev);
    if (found.length >= count) return found;
    await new Promise((resolve) => setTimeout(resolve, 25));
  }
  throw new Error(`TIMEOUT waiting for ${count} ${ev} events`);
}
async function basicFlow(storage) {
  const handle = startChild([storage, "basic"]);
  const done = await handle.exited;
  if (done.code !== 0) throw new Error(`MISMATCH field=childExit expected=0 actual=${done.code}`);
  const settled = Object.fromEntries(handle.events.filter((e) => e.ev === "SETTLED").map((e) => [e.worker, e]));
  checkEq("w1", "wake", "signal", settled.w1.wake);
  checkEq("w1", "answer", "Answer for w1", settled.w1.answer);
  checkEq("w2", "wake", "expired", settled.w2.wake);
  checkEq("w2", "answer", "null", settled.w2.answer);
}
async function killFlow(storage, specs) {
  const handle = startChild([storage, "sleep", JSON.stringify({ workers: specs })]);
  const stored = await waitForEvents(handle, "STORED", specs.length);
  logLine(`KILLPOINT after STORED workers=${specs.map((s) => s.worker).join(",")}`);
  handle.child.kill("SIGKILL");
  const killed = await handle.exited;
  if (killed.signal !== "SIGKILL") throw new Error(`MISMATCH field=killSignal expected=SIGKILL actual=${killed.signal}`);
  const storedBy = Object.fromEntries(stored.map((e) => [e.worker, e]));
  const resumeWorkers = specs.map((s) => ({ worker: s.worker, taskId: storedBy[s.worker].taskId, conversationId: storedBy[s.worker].conversationId, key: storedBy[s.worker].key, signal: s.signal === true }));
  const resumedHandle = startChild([storage, "resume", JSON.stringify({ workers: resumeWorkers })]);
  const resumedDone = await resumedHandle.exited;
  if (resumedDone.code !== 0) throw new Error(`MISMATCH field=resumeExit expected=0 actual=${resumedDone.code}`);
  const resumedBy = Object.fromEntries(resumedHandle.events.filter((e) => e.ev === "RESUMED").map((e) => [e.worker, e]));
  const settledBy = Object.fromEntries(resumedHandle.events.filter((e) => e.ev === "SETTLED").map((e) => [e.worker, e]));
  for (const spec of specs) {
    const expectedTaskId = corruptWorker === spec.worker ? Number(storedBy[spec.worker].taskId) + 999999 : storedBy[spec.worker].taskId;
    checkEq(spec.worker, "taskId", expectedTaskId, resumedBy[spec.worker].taskId);
    checkEq(spec.worker, "conversationId", storedBy[spec.worker].conversationId, resumedBy[spec.worker].conversationId);
    checkEq(spec.worker, "question", storedBy[spec.worker].question, resumedBy[spec.worker].question);
    if (spec.signal) {
      checkEq(spec.worker, "wake", "signal", settledBy[spec.worker].wake);
      checkEq(spec.worker, "answer", `Answer for ${spec.worker}`, settledBy[spec.worker].answer);
    } else {
      checkEq(spec.worker, "wake", "expired", settledBy[spec.worker].wake);
      checkEq(spec.worker, "answer", "null", settledBy[spec.worker].answer);
    }
  }
  return { stored, settledBy };
}
const stage2Specs = [
  { worker: "w1", deadlineMs: 60000, signal: true },
  { worker: "w2", deadlineMs: 8000, signal: false },
  { worker: "w3", deadlineMs: 60000, signal: true },
  { worker: "w4", deadlineMs: 9000, signal: false },
];
function installedVersion(pkg) {
  return JSON.parse(readFileSync(join(spikeDir, "node_modules", pkg, "package.json"), "utf8")).version;
}
function writeVerdict(results) {
  const lines = [
    "# Pi Durable spike verdict",
    "",
    "Backend: Node SQLite file storage (openNodeSqliteStorage)",
    `Pi Durable version: ${installedVersion("@earendil-works/pi-durable")}`,
    `Pi AI version: ${installedVersion("@earendil-works/pi-ai")}`,
    `Chord version: ${installedVersion("@earendil-works/chord")}`,
    `Pi Schema version: ${installedVersion("@earendil-works/pi-schema")}`,
    `Node version: ${process.version}`,
    `Stage 1 basic: ${results.basic}`,
    `Stage 1 kill and resume: ${results.kill1}`,
    `Stage 2 four workers: ${results.stage2}`,
    `Kill point: ${results.killPoint1}; stage 2 kill point: ${results.killPoint2}`,
    `Verdict: ${results.verdict}`,
    "",
    "Tested limits:",
    "- The Pi Durable API is experimental. A version change voids this verdict until a rerun passes.",
    "- SQLite storage uses WAL mode with synchronous NORMAL. The newest commit can be lost on a power or host failure.",
    "- One process writes a storage at a time. This spike uses one writer child at a time and kills it before the next child opens the file.",
    "- One wait per signal key. Each worker in this spike uses its own key.",
    "- Node engine for the pinned packages is >=22.19.0.",
    "- No model calls ran in this spike. No provider key was present or required.",
  ];
  writeFileSync(join(spikeDir, "verdict.md"), `${lines.join("\n")}\n`);
}
try {
  if (flow === "basic") {
    await basicFlow(flagValue("--storage") ?? "stage1-basic.sqlite");
    logLine("PASS stage1-basic");
  } else if (flow === "kill1") {
    await killFlow(flagValue("--storage") ?? "stage1-kill.sqlite", [{ worker: "w1", deadlineMs: 60000, signal: true }]);
    logLine("PASS stage1-kill-resume");
  } else if (flow === "stage2") {
    await killFlow(flagValue("--storage") ?? "stage2.sqlite", stage2Specs);
    logLine("PASS stage2-four-workers");
  } else if (flow === "all") {
    const results = {
      basic: "pass", kill1: "not run", stage2: "not run", verdict: "",
      killPoint1: "SIGKILL after STORED worker=w1",
      killPoint2: "SIGKILL after STORED workers=w1,w2,w3,w4",
    };
    try { await basicFlow("stage1-basic.sqlite"); logLine("PASS stage1-basic"); }
    catch (error) { results.basic = `fail (${error.message})`; }
    if (results.basic === "pass") {
      try { await killFlow("stage1-kill.sqlite", [{ worker: "w1", deadlineMs: 60000, signal: true }]); results.kill1 = "pass"; logLine("PASS stage1-kill-resume"); }
      catch (error) { results.kill1 = `fail (${error.message})`; }
    }
    if (results.basic === "pass" && results.kill1 === "pass") {
      try { await killFlow("stage2.sqlite", stage2Specs); results.stage2 = "pass"; logLine("PASS stage2-four-workers"); }
      catch (error) { results.stage2 = `fail at worker count 4 (${error.message})`; }
    }
    results.verdict = results.stage2 === "pass"
      ? "fits the Runtime and Store ports at the tested limits"
      : results.basic === "pass" && results.kill1 === "pass"
        ? "does not fit yet for the parallel core. The stage 2 line names the worker count and the limit."
        : "does not fit yet for the single-worker core. The stage 1 line names the limit.";
    writeVerdict(results);
    logLine(`VERDICT ${results.verdict}`);
    if (results.verdict.startsWith("does not")) process.exit(1);
  } else {
    throw new Error(`unknown flow ${flow}`);
  }
} catch (error) {
  logLine(error.message);
  process.exit(1);
}
