// browser CLI — unified entry for download + inspect + login.
// Shared session/auth in ./browser/, subcommands in ./download/ and ./inspect/.
// The --help text is the authoritative documentation.
import { parseArgs } from "node:util";
import { resolve } from "node:path";
import { launchSession, looksLikeLoginRedirect, AUTH_DIR } from "./browser/session.js";
import { runLogin } from "./browser/login.js";
import { captureFromPage } from "./browser/capture.js";
import { downloadVideo, type VideoFormat } from "./download/video.js";
import { downloadTranscript, type TranscriptFormat } from "./download/transcript.js";
import { run as runInspectCapture, NoTranscriptButtonError } from "./inspect/inspector.js";
import { EXIT, progress, clearProgress, result, fail } from "./util/output.js";
import { sanitizeUrl } from "./util/sanitize.js";
import { existsSync } from "node:fs";

const HELP = `browser — unified MS 365 browser automation (SharePoint + Outlook)

USAGE
  browser login
      One-time interactive login: opens a visible browser window, you sign in
      to Microsoft 365, the session profile is saved to src/browser/.auth/
      and reused by all later (headless) runs.

  browser download <url>... [options]
      Download video, audio, and/or transcript for one or more recording URLs.
      Accepts *.sharepoint.com stream/recording links and Teams recording /
      meeting-recap pages. Multiple URLs are processed sequentially.

  browser inspect <url> [options]
      Capture SharePoint stream URL from an Outlook event URL
      (from calendar_cli search). Prints the stream URL to stdout.

DOWNLOAD OPTIONS
  --format <f>            Which output(s) to produce:
                            video-audio   MP4 (video+audio muxed)
                            video-only    MP4 (video track only)
                            audio-m4a     M4A (audio only)
                            transcript    transcript only
                            all           video-audio + transcript (default)
  --transcript-format <f> json | vtt | vtt-grouped   (default: vtt-grouped)
  --out <dir>             Output directory (default: ./downloads)
  --filename <base>       Base filename without extension
                          (default: derived from page title / g_fileInfo)
  --concurrency <n>       Parallel segment downloads, 1–16 (default: 4).
  --timeout <sec>         Capture timeout per URL (default: 60)
  --headed                Run the browser visibly (debug)

INSPECT OPTIONS
  --timeout <sec>  Capture timeout (default: 30)
  --headed         Run browser visibly (debug)

GLOBAL
  -h, --help              Show this help

EXIT CODES
  0  success
  1  auth/session failure        → run: browser login
  2  bad invocation
  3  capture failure             → no manifest/context within timeout
  4  DRM-protected recording     → cannot be downloaded by any client-side tool
  5  download/decrypt/mux failure

EXAMPLES
  browser login
  browser download "https://contoso.sharepoint.com/personal/me/_layouts/15/stream.aspx?v=abc"
  browser download <url> --format transcript --transcript-format vtt --out ./out
  browser download <url1> <url2> --format video-audio --concurrency 8
  browser inspect "https://outlook.office.com/calendar/..." --timeout 30
`;

export interface CliOptions {
  command: "login" | "download" | "inspect";
  urls: string[];
  format: string;
  transcriptFormat: string;
  out: string;
  filename?: string;
  concurrency: number;
  timeoutSec: number;
  headed: boolean;
}

const VIDEO_FORMATS = ["video-audio", "video-only", "audio-m4a", "transcript", "all"];
const TRANSCRIPT_FORMATS = ["json", "vtt", "vtt-grouped"];

export function parseCli(argv: string[]): CliOptions {
  const [sub, ...rest] = argv;
  if (!sub || sub === "-h" || sub === "--help") {
    process.stdout.write(HELP);
    process.exit(0);
  }
  if (sub === "login") {
    const { values } = parseArgs({
      args: rest,
      allowPositionals: true,
      options: {
        help: { type: "boolean", short: "h", default: false },
      },
    });
    if (values.help) {
      process.stdout.write(HELP);
      process.exit(0);
    }
    return {
      command: "login",
      urls: [],
      format: "all",
      transcriptFormat: "vtt-grouped",
      out: "./downloads",
      concurrency: 4,
      timeoutSec: 60,
      headed: false,
    };
  }
  if (sub === "download") {
    let parsed: any;
    try {
      parsed = parseArgs({
        args: rest,
        allowPositionals: true,
        options: {
          format: { type: "string", default: "all" },
          "transcript-format": { type: "string", default: "vtt-grouped" },
          out: { type: "string", default: "./downloads" },
          filename: { type: "string" },
          concurrency: { type: "string", default: "4" },
          timeout: { type: "string", default: "60" },
          headed: { type: "boolean", default: false },
          help: { type: "boolean", short: "h", default: false },
        },
      });
    } catch (e: any) {
      fail("ARGS", e?.message || String(e));
    }
    const { values, positionals } = parsed;
    if (values.help) {
      process.stdout.write(HELP);
      process.exit(0);
    }
    const concurrency = parseInt(values.concurrency, 10);
    if (!Number.isFinite(concurrency) || concurrency < 1 || concurrency > 16) {
      fail("ARGS", `--concurrency must be 1–16 (got: ${values.concurrency})`);
    }
    const timeoutSec = parseInt(values.timeout, 10);
    if (!Number.isFinite(timeoutSec) || timeoutSec <= 0) {
      fail("ARGS", `--timeout must be a positive number of seconds (got: ${values.timeout})`);
    }
    if (!VIDEO_FORMATS.includes(values.format!)) {
      fail("ARGS", `--format must be one of: ${VIDEO_FORMATS.join(", ")} (got: ${values.format})`);
    }
    if (!TRANSCRIPT_FORMATS.includes(values["transcript-format"]!)) {
      fail("ARGS", `--transcript-format must be one of: ${TRANSCRIPT_FORMATS.join(", ")} (got: ${values["transcript-format"]})`);
    }
    if (positionals.length === 0) {
      process.stdout.write(HELP);
      fail("ARGS", "No URL provided. Usage: browser download <url>... [options]");
    }
    return {
      command: "download",
      urls: positionals,
      format: values.format!,
      transcriptFormat: values["transcript-format"]!,
      out: values.out!,
      filename: values.filename,
      concurrency,
      timeoutSec,
      headed: !!values.headed,
    };
  }
  if (sub === "inspect") {
    let parsed: any;
    try {
      parsed = parseArgs({
        args: rest,
        allowPositionals: true,
        options: {
          timeout: { type: "string", default: "30" },
          headed: { type: "boolean", default: false },
          help: { type: "boolean", short: "h", default: false },
        },
      });
    } catch (e: any) {
      fail("ARGS", e?.message || String(e));
    }
    const { values, positionals } = parsed;
    if (values.help) {
      process.stdout.write(HELP);
      process.exit(0);
    }
    const timeoutSec = parseInt(values.timeout as string, 10);
    if (!Number.isFinite(timeoutSec) || timeoutSec <= 0) {
      fail("ARGS", `--timeout must be positive (got: ${values.timeout})`);
    }
    const url = positionals[0];
    if (!url) {
      process.stdout.write(HELP);
      fail("ARGS", "No URL provided. Usage: browser inspect <url> [--timeout <sec>] [--headed]");
    }
    return {
      command: "inspect",
      urls: [url],
      format: "all",
      transcriptFormat: "vtt-grouped",
      out: "./downloads",
      concurrency: 4,
      timeoutSec,
      headed: !!values.headed,
    };
  }
  process.stdout.write(HELP);
  fail("ARGS", `Unknown subcommand: ${sub}. Expected one of: login, download, inspect`);
}

function defaultFileName(capture: { transcriptContext: { fileName: string | null } | null }, url: string): string {
  const fromCtx = capture.transcriptContext?.fileName;
  if (fromCtx) return fromCtx;
  try {
    return new URL(sanitizeUrl(url)).pathname.split("/").filter(Boolean).pop() || "recording";
  } catch {
    return "recording";
  }
}

function hasAuthProfile(): boolean {
  try {
    return existsSync(AUTH_DIR) && existsSync(AUTH_DIR + "/Default") && existsSync(AUTH_DIR + "/Default/Cookies");
  } catch {
    return false;
  }
}

async function runDownload(opts: CliOptions): Promise<number> {
  if (!hasAuthProfile()) {
    console.error("No .auth/ session found. Opening interactive login...");
    await runLogin();
  }
  let anyFailed = false;
  for (const rawUrl of opts.urls) {
    const url = sanitizeUrl(rawUrl);
    progress(`Opening ${url}`);
    const { context, page } = await launchSession(opts.headed);
    try {
      const capture = await captureFromPage(page, url, opts.timeoutSec * 1000, (t) => progress(t));
      if (looksLikeLoginRedirect(page.url())) {
        clearProgress();
        console.error("ERROR: Browser landed on a Microsoft sign-in page — no valid session.");
        console.error("Run: browser login   (then retry this command)");
        return EXIT.AUTH;
      }
      const baseName = opts.filename || defaultFileName(capture, url);
      const outDir = resolve(opts.out);
      if (opts.format !== "transcript") {
        progress("Downloading video/audio...");
        const path = await downloadVideo({
          capture,
          format: opts.format as VideoFormat,
          outDir,
          filename: baseName,
          concurrency: opts.concurrency,
          onProgress: (_d, _t, text) => progress(text),
        });
        result(path);
      }
      if (opts.format === "transcript" || opts.format === "all") {
        progress("Downloading transcript...");
        const status = await downloadTranscript({
          page,
          pageUrl: url,
          capture,
          format: opts.transcriptFormat as TranscriptFormat,
          outDir,
          filename: baseName,
        });
        if (status.kind === "ok") {
          result(status.path);
        } else {
          clearProgress();
          console.error(`WARNING (${status.kind}): ${status.message}`);
          if (opts.format === "transcript") anyFailed = true;
        }
      }
    } catch (e: any) {
      clearProgress();
      if (e?.isDrm) {
        console.error(`ERROR: ${e.message}`);
        return EXIT.DRM;
      }
      if (/No videomanifest|capture/i.test(e?.message || "") && !anyFailed) {
        console.error(`ERROR: Capture failed for ${url}: ${e?.message || e}`);
        anyFailed = true;
        continue;
      }
      console.error(`ERROR: ${e?.message || e}`);
      anyFailed = true;
    } finally {
      await context.close().catch(() => {});
      clearProgress();
    }
  }
  return anyFailed ? EXIT.CAPTURE : EXIT.OK;
}

async function runInspect(opts: CliOptions): Promise<number> {
  if (!hasAuthProfile()) {
    console.error("No .auth/ session found. Opening interactive login...");
    await runLogin();
  }
  const url = opts.urls[0];
  try {
    const streamUrl = await runInspectInner(url, opts.timeoutSec, opts.headed);
    result(streamUrl);
    return EXIT.OK;
  } catch (e: any) {
    if (e instanceof NoTranscriptButtonError) {
      console.error(String(e));
      return EXIT.AUTH;
    }
    console.error("Capture failed: " + (e?.message || e));
    return EXIT.AUTH;
  }
}

async function runInspectInner(url: string, timeoutSec: number, headed: boolean): Promise<string> {
  return runInspectCapture(url, timeoutSec, headed);
}

export async function main(argv: string[]): Promise<number> {
  const opts = parseCli(argv);
  if (opts.command === "login") {
    await runLogin();
    return EXIT.OK;
  }
  if (opts.command === "download") {
    return runDownload(opts);
  }
  if (opts.command === "inspect") {
    return runInspect(opts);
  }
  fail("ARGS", "Unknown command");
}

// Entry when run directly (bin.js spawns this file)
if (process.argv[1] && /cli\.ts$/.test(process.argv[1])) {
  main(process.argv.slice(2)).then(
    (code) => process.exit(code),
    (e) => {
      console.error(e);
      process.exit(EXIT.DOWNLOAD);
    }
  );
}
