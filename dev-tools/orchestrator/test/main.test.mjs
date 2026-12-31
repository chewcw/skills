import { test } from "node:test";
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { probeIntervalMsFor } from "../src/main.mjs";

const mainPath = join(dirname(fileURLToPath(import.meta.url)), "..", "src", "main.mjs");

test("probe interval defaults to 180 seconds and accepts positive integer seconds", () => {
  assert.equal(probeIntervalMsFor(undefined), 180000);
  assert.equal(probeIntervalMsFor("60"), 60000);
});

test("probe interval refuses zero and non-number values", () => {
  assert.equal(probeIntervalMsFor("0"), null);
  assert.equal(probeIntervalMsFor("abc"), null);
});

test("main exits 2 with one error line on a bad probe interval", () => {
  for (const bad of ["0", "abc"]) {
    const result = spawnSync(process.execPath, [mainPath, "--model", "m", "--store", "/tmp/unused.sqlite", "--probe-interval", bad], { encoding: "utf8" });
    assert.equal(result.status, 2);
    const lines = result.stderr.trim().split("\n").filter(Boolean);
    assert.equal(lines.length, 1);
    assert.equal(lines[0], `error: invalid --probe-interval ${bad}`);
  }
});
