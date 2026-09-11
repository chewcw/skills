#!/usr/bin/env node
import { parseArgs } from "node:util";
import { run, NoTranscriptButtonError } from "./browser/inspector";

const HELP = `outlook-transcript-inspector — capture SharePoint stream URL from Outlook event

USAGE
  node bin.js <url> [--timeout <sec>] [--headed]

OPTIONS
  --timeout <sec>  Capture timeout (default: 30)
  --headed          Run browser visibly (debug)
  -h, --help        Show help
`;

function main(argv: string[] = process.argv.slice(2)): void {
  const { values, positionals } = parseArgs({
    args: argv,
    allowPositionals: true,
    options: {
      timeout: { type: "string", default: "30" },
      headed: { type: "boolean", default: false },
      help: { type: "boolean", short: "h", default: false },
    },
  });
  if (values.help) {
    console.log(HELP);
    process.exit(0);
  }
  const timeoutSec = parseInt(values.timeout as string, 10);
  if (!Number.isFinite(timeoutSec) || timeoutSec <= 0) {
    console.error("ERROR: --timeout must be positive (got: " + values.timeout + ")");
    process.exit(2);
  }
  const url = positionals[0];
  if (!url) {
    console.log(HELP);
    console.error("ERROR: No URL provided. Pass the outlook_url from calendar_cli search.");
    process.exit(2);
  }
  const headed = !!values.headed;
  run(url, timeoutSec, headed)
    .then((streamUrl: string) => {
      console.log(streamUrl);
      process.exit(0);
    })
    .catch((e: any) => {
      if (e instanceof NoTranscriptButtonError) {
        console.error(String(e));
        process.exit(1);
      }
      console.error("Capture failed: " + (e?.message || e));
      process.exit(1);
    });
}

main();
