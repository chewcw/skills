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

/**
 * @param {{ parentAddress: string, cwd: string }} options
 */
export function createHcRuntime(options) {
  const cursors = new Map();

  async function startWorker(spec) {
    const parentAddress = spec.parentAddress || options.parentAddress;
    let result = await runHcJson([
      "run", "--bg", "--json",
      "--parent", parentAddress,
      "--label", `run=${spec.runLabel}`,
      "--cwd", options.cwd,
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
    let cwd = result.cwd;
    if ((!address || !cwd) && address) {
      const got = await runHcJson(["get", address, "--json"]);
      address = got.address ?? address;
      cwd = got.cwd ?? cwd;
    }
    return { machine: machineOf(address), address, folder: cwd };
  }

  async function send(address, text) {
    await runHc(["send", address, text]);
  }

  async function readText(address) {
    const result = await runHcJson(["read", address, "--json"]);
    return typeof result.text === "string" ? result.text : "";
  }

  function extractUnseen(address, text) {
    const cursor = cursors.get(address) ?? 0;
    const unseen = text.slice(cursor);
    if (!takeEnvelope(unseen)) return null;
    const lines = unseen.split("\n");
    let offset = cursor;
    for (let i = 0; i < lines.length; i++) {
      const line = lines[i];
      offset += line.length + (i < lines.length - 1 ? 1 : 0);
      if (line.trim() === SENTINEL) {
        cursors.set(address, offset);
        return unseen.slice(0, offset - cursor);
      }
    }
    return null;
  }

  async function waitForEnvelope(address) {
    for (let round = 0; round < 3; round++) {
      const found = extractUnseen(address, await readText(address));
      if (found !== null) return found;
      await runHc(["wait", address, "--output", SENTINEL, "--json"]);
    }
    const found = extractUnseen(address, await readText(address));
    if (found !== null) return found;
    throw new Error(`no envelope from ${address} after 3 rounds`);
  }

  return { startWorker, send, waitForEnvelope };
}
