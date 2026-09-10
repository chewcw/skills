// bin.js — CLI entry. Delegates to src/cli.ts via tsx.
import { spawnSync } from "node:child_process";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const r = spawnSync(
  process.execPath,
  ["--import", "tsx", join(here, "src", "cli.ts"), ...process.argv.slice(2)],
  { stdio: "inherit" }
);
process.exit(r.status ?? 1);
