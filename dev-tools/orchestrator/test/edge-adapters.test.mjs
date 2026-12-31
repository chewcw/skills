// dev-tools/orchestrator/test/edge-adapters.test.mjs
import { test } from "node:test";
import assert from "node:assert/strict";
import { mkdtempSync, mkdirSync, writeFileSync, readFileSync, chmodSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, dirname } from "node:path";
import { fileURLToPath } from "node:url";
import { createGhLabelReader } from "../src/adapters/gh-labels.mjs";
import { ledgerExecutionFor } from "../src/adapters/ledger-skill.mjs";

const binDir = join(dirname(fileURLToPath(import.meta.url)), "fixtures", "bin");

test("gh label reader passes exact argv and parses labels and state", async () => {
  const dir = mkdtempSync(join(tmpdir(), "gh-fake-"));
  const jsonPath = join(dir, "issue.json");
  const logPath = join(dir, "argv.log");
  writeFileSync(jsonPath, JSON.stringify({ labels: [{ name: "agent:plan" }, { name: "kind:feature" }], state: "OPEN" }));
  writeFileSync(logPath, "");
  chmodSync(join(binDir, "gh"), 0o755);
  process.env.PATH = binDir + ":" + process.env.PATH;
  process.env.GH_FAKE_JSON = jsonPath;
  process.env.GH_FAKE_LOG = logPath;
  const reader = createGhLabelReader();
  assert.deepEqual(await reader.labelsForIssue(400), { labels: ["agent:plan", "kind:feature"], closed: false });
  const argv = JSON.parse(readFileSync(logPath, "utf8").trim()).argv;
  assert.deepEqual(argv, ["issue", "view", "400", "--json", "labels,state"]);
});

test("gh label reader reports closed state", async () => {
  const dir = mkdtempSync(join(tmpdir(), "gh-fake-"));
  const jsonPath = join(dir, "issue.json");
  writeFileSync(jsonPath, JSON.stringify({ labels: [], state: "CLOSED" }));
  process.env.GH_FAKE_JSON = jsonPath;
  const reader = createGhLabelReader();
  assert.equal((await reader.labelsForIssue(400)).closed, true);
});

test("ledger reader returns the saved execution skill for the issue plan", () => {
  const dir = mkdtempSync(join(tmpdir(), "ledger-"));
  const plansDir = join(dir, "plans");
  const sddDir = join(dir, "sdd");
  const planDir = join(plansDir, "2026-01-01-demo-plan");
  mkdirSync(planDir, { recursive: true });
  writeFileSync(join(planDir, "00-index.md"), "---\nissue: 400\nstage: plan\n---\n");
  const ledgerDir = join(sddDir, "2026-01-01-demo-plan");
  mkdirSync(ledgerDir, { recursive: true });
  writeFileSync(join(ledgerDir, "progress.md"), "# SDD ledger — plan: demo\nIsolation: worktree at /tmp/wt\nExecution: subagent-driven-development\n");
  assert.equal(ledgerExecutionFor(plansDir, sddDir, 400), "subagent-driven-development");
  assert.equal(ledgerExecutionFor(plansDir, sddDir, 999), null);
});

test("ledger reader returns null for missing or wrong ledger files", () => {
  const dir = mkdtempSync(join(tmpdir(), "ledger-"));
  const plansDir = join(dir, "plans");
  const sddDir = join(dir, "sdd");
  const planDir = join(plansDir, "p1");
  mkdirSync(planDir, { recursive: true });
  writeFileSync(join(planDir, "00-index.md"), "---\nissue: 7\n---\n");
  assert.equal(ledgerExecutionFor(plansDir, sddDir, 7), null);
  const ledgerDir = join(sddDir, "p1");
  mkdirSync(ledgerDir, { recursive: true });
  writeFileSync(join(ledgerDir, "progress.md"), "wrong title\nExecution: executing-plans\n");
  assert.equal(ledgerExecutionFor(plansDir, sddDir, 7), null);
});
