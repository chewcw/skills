import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";

const ALLOWED = new Set(["executing-plans", "subagent-driven-development"]);

function readText(path) {
  try {
    return readFileSync(path, "utf8");
  } catch {
    return null;
  }
}

function issueOf(indexText) {
  for (const line of indexText.split("\n")) {
    const match = /^issue:\s*(.+?)\s*$/.exec(line);
    if (match) {
      let value = match[1];
      if (
        (value.startsWith('"') && value.endsWith('"')) ||
        (value.startsWith("'") && value.endsWith("'"))
      ) {
        value = value.slice(1, -1);
      }
      return value;
    }
  }
  return null;
}

export function ledgerExecutionFor(plansDir, sddDir, issue) {
  let entries;
  try {
    entries = readdirSync(plansDir, { withFileTypes: true });
  } catch {
    return null;
  }
  const planNames = entries
    .filter((entry) => entry.isDirectory())
    .map((entry) => entry.name)
    .sort();
  let planName = null;
  for (const name of planNames) {
    const indexText = readText(join(plansDir, name, "00-index.md"));
    if (indexText === null) continue;
    if (issueOf(indexText) === String(issue)) {
      planName = name;
      break;
    }
  }
  if (planName === null) return null;

  const ledgerText = readText(join(sddDir, planName, "progress.md"));
  if (ledgerText === null) return null;
  const lines = ledgerText.split("\n");
  if (!lines[0] || !lines[0].startsWith("# SDD ledger")) return null;
  for (const line of lines) {
    if (line.startsWith("Execution:")) {
      const value = line.slice("Execution:".length).trim();
      return ALLOWED.has(value) ? value : null;
    }
  }
  return null;
}
