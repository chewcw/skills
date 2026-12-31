import { execFile } from "node:child_process";
import { randomUUID } from "node:crypto";
import { dirname, join, resolve } from "node:path";
import { createInterface } from "node:readline";
import { promisify } from "node:util";
import { pathToFileURL } from "node:url";
import { createCore } from "./core.mjs";
import { createLoop, StdinHumanChannel } from "./loop.mjs";
import { createDurableStore } from "./adapters/durable-store.mjs";
import { createHcRuntime } from "./adapters/hc-runtime.mjs";
import { createGhLabelReader } from "./adapters/gh-labels.mjs";

const execFileAsync = promisify(execFile);
const KNOWN_FLAGS = new Set(["--store", "--model", "--thinking", "--cap", "--parent", "--probe-interval"]);

function oneLine(message) {
  return String(message).split("\n")[0].trim();
}

function fail(message, code) {
  console.error(`error: ${oneLine(message)}`);
  process.exit(code);
}

function parseFlags(argv) {
  const flags = {};
  for (let i = 0; i < argv.length; i += 2) {
    const name = argv[i];
    if (!KNOWN_FLAGS.has(name)) fail(`unknown flag ${name}`, 2);
    const value = argv[i + 1];
    if (value === undefined) fail(`missing value for ${name}`, 2);
    flags[name.slice(2)] = value;
  }
  return flags;
}

export function probeIntervalMsFor(value) {
  if (value === undefined) return 180000;
  if (!/^\d+$/.test(value)) return null;
  const seconds = Number(value);
  if (!Number.isSafeInteger(seconds) || seconds < 1) return null;
  return seconds * 1000;
}

async function resolveParentAddress(flags) {
  if (flags.parent) return flags.parent;
  try {
    const { stdout } = await execFileAsync("hc", ["get", "--json"]);
    const parsed = JSON.parse(stdout);
    if (!parsed.address) throw new Error("hc get --json returned no address");
    return parsed.address;
  } catch (err) {
    const stderr = typeof err.stderr === "string" && err.stderr.trim() ? err.stderr.trim() : err.message;
    fail(stderr, 1);
  }
}

async function main() {
  const flags = parseFlags(process.argv.slice(2));
  if (!flags.model) fail("missing required --model", 2);
  if (!flags.store) fail("missing required --store", 2);

  let cap = 4;
  if (flags.cap !== undefined) {
    if (!/^\d+$/.test(flags.cap)) fail(`invalid --cap ${flags.cap}`, 2);
    cap = Number(flags.cap);
    if (!Number.isSafeInteger(cap) || cap < 1) fail(`invalid --cap ${flags.cap}`, 2);
  }
  const thinking = flags.thinking ?? "high";
  const probeIntervalMs = probeIntervalMsFor(flags["probe-interval"]);
  if (probeIntervalMs === null) fail(`invalid --probe-interval ${flags["probe-interval"]}`, 2);
  const parentAddress = await resolveParentAddress(flags);

  const storePath = resolve(flags.store);
  const store = await createDurableStore(storePath);
  const writeLine = (line) => console.log(line);
  const humanChannel = new StdinHumanChannel(writeLine);
  const core = createCore({
    runtime: createHcRuntime({ parentAddress, cwd: process.cwd() }),
    store,
    labelReader: createGhLabelReader(),
    humanChannel,
    log: writeLine,
    cap,
    model: flags.model,
    thinking,
    probeIntervalMs,
    parentAddress,
    createId: () => `run-${randomUUID().replaceAll("-", "").slice(0, 12)}`,
    sessionDirFor: (runId) => join(dirname(storePath), "sessions", runId),
  });

  const readLine = {
    [Symbol.asyncIterator]() {
      return createInterface({ input: process.stdin, crlfDelay: Infinity })[Symbol.asyncIterator]();
    },
  };
  const loop = createLoop({
    core,
    humanChannel,
    readLine,
    writeLine,
    plansDir: join(process.cwd(), ".ai", "plans"),
    sddDir: join(process.cwd(), ".ai", "sdd"),
  });
  await loop.start();
  await core.settle();
  await store.close();
  process.exit(0);
}

const isMain = process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href;
if (isMain) {
  main().catch((err) => fail(err.stderr?.trim() || err.message || String(err), 1));
}
