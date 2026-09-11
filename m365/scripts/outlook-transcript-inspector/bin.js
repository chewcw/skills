import { spawnSync } from "node:child_process";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const tsxBin = join(here, "..", "sharepoint-downloader", "node_modules", ".bin", "tsx");
const r = spawnSync(
  process.execPath,
  [tsxBin, join(here, "src", "cli.ts"), ...process.argv.slice(2)],
  { stdio: "inherit" }
);
process.exit(r.status ?? 1);
