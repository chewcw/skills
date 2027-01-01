import { execFile } from "node:child_process";
import { promisify } from "node:util";
import { SENTINEL, takeEnvelope } from "../envelope.mjs";

const execFileAsync = promisify(execFile);

async function runHc(args) {
  try {
    return await execFileAsync("hc", args);
  } catch (err) {
    const stderr = typeof err.stderr === "string" ? err.stderr.trim() : "";
    throw new Error(stderr || err.message);
  }
}

async function runHcJson(args) {
  const { stdout } = await runHc(args);
  return JSON.parse(stdout);
}

function machineOf(address) {
  if (typeof address !== "string") return "local";
  const slash = address.indexOf("/");
  return slash > 0 ? address.slice(0, slash) : "local";
}

function extractAt(text, cursor) {
  const start = Number.isFinite(cursor) ? cursor : 0;
  const unseen = text.slice(start);
  if (!takeEnvelope(unseen)) return null;
  const lines = unseen.split("\n");
  let offset = start;
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i];
    offset += line.length + (i < lines.length - 1 ? 1 : 0);
    if (line.trim() === SENTINEL) return { raw: unseen.slice(0, offset - start), cursor: offset };
  }
  return null;
}

/**
 * @param {{ parentAddress: string, cwd: string }} options
 */
export function createHcRuntime(options) {
  async function startWorker(spec) {
    const parentAddress = spec.parentAddress || options.parentAddress;
    const cwd = spec.folder || options.cwd;
    let result = await runHcJson([
      "run", "--bg", "--json",
      "--parent", parentAddress,
      "--label", `run=${spec.runLabel}`,
      "--cwd", cwd,
      "--",
      "pi",
      "--model", spec.model,
      "--thinking", spec.thinking,
      "--session-id", spec.sessionId,
      "--session-dir", spec.sessionDir,
      "--",
      spec.taskText,
    ]);
    let address = result.address;
    let startedCwd = result.cwd;
    if ((!address || !startedCwd) && address) {
      const got = await runHcJson(["get", address, "--json"]);
      address = got.address ?? address;
      startedCwd = got.cwd ?? startedCwd;
    }
    return { machine: machineOf(address), address, folder: startedCwd };
  }

  async function send(address, text) {
    await runHc(["send", address, text]);
  }

  async function readText(address) {
    const result = await runHcJson(["read", address, "--json"]);
    return typeof result.text === "string" ? result.text : "";
  }

  async function workerFacts(address) {
    try {
      const parsed = await runHcJson(["get", address, "--json"]);
      return {
        live: parsed.finished_ms == null,
        state: typeof parsed.state === "string" ? parsed.state : null,
        turn: Number.isFinite(parsed.turn) ? parsed.turn : null,
      };
    } catch {
      return { live: false, state: null, turn: null };
    }
  }

  async function unreadEnvelope(address, cursor) {
    return extractAt(await readText(address), cursor);
  }

  async function waitForEnvelope(address, cursor) {
    const start = Number.isFinite(cursor) ? cursor : 0;
    for (let round = 0; round < 3; round++) {
      const found = extractAt(await readText(address), start);
      if (found !== null) return found;
      await runHc(["wait", address, "--output", SENTINEL, "--json"]);
    }
    const found = extractAt(await readText(address), start);
    if (found !== null) return found;
    throw new Error(`no envelope from ${address} after 3 rounds`);
  }

  return { startWorker, send, workerFacts, unreadEnvelope, waitForEnvelope };
}
