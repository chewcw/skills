// sharepoint-downloader CLI — arg parsing, dispatch, batch processing.
// The --help text is the authoritative documentation (no separate README).
import { parseArgs } from "node:util";
import { resolve } from "node:path";
import { launchSession, looksLikeLoginRedirect } from "./browser/session.js";
import { runLogin } from "./browser/login.js";
import { captureFromPage } from "./browser/capture.js";
import { downloadVideo, type VideoFormat } from "./download/video.js";
import { downloadTranscript, type TranscriptFormat } from "./download/transcript.js";
import { EXIT, progress, clearProgress, result, fail } from "./util/output.js";
import { sanitizeUrl } from "./util/sanitize.js";
import { existsSync } from "node:fs";
import { AUTH_DIR } from "./browser/session.js";

const HELP = `sharepoint-downloader — download MS Teams / SharePoint Stream recordings & transcripts

Port of the ms-teams-sharepoint-downloader Chrome extension as a CLI.
Uses a headless browser only to capture the player's manifest URL + tokens;
the download engine is pure Node (parallel segments, AES-128-CBC decrypt, fMP4 mux).

USAGE
  sharepoint-downloader login
      One-time interactive login: opens a visible browser window, you sign in
      to Microsoft 365, the session profile is saved to .auth/ and reused by
      all later (headless) runs.

  sharepoint-downloader <url>... [options]
      Download video, audio, and/or transcript for one or more recording URLs.
      Accepts *.sharepoint.com stream/recording links and Teams recording /
      meeting-recap pages. Multiple URLs are processed sequentially.

OPTIONS
  --format <f>            Which output(s) to produce:
                            video-audio   MP4 (video+audio muxed)
                            video-only    MP4 (video track only)
                            audio-m4a     M4A (audio only)
                            transcript    transcript only
                            all           video-audio + transcript (default)
  --transcript-format <f> json | vtt | vtt-grouped   (default: vtt-grouped)
                          json          raw MS Stream JSON (full metadata)
                          vtt           WebVTT subtitles with <v Speaker> tags
                          vtt-grouped   consecutive same-speaker lines collapsed
                                        into blocks — best for LLM consumption
  --out <dir>             Output directory (default: ./downloads)
  --filename <base>       Base filename without extension
                          (default: derived from page title / g_fileInfo)
  --concurrency <n>       Parallel segment downloads, 1–16 (default: 4).
                          Higher is faster but risks SharePoint 429 throttling;
                          429s are auto-retried honoring Retry-After.
  --timeout <sec>         Capture timeout per URL (default: 60)
  --headed                Run the browser visibly (debug)
  -h, --help              Show this help

EXIT CODES
  0  success
  1  auth/session failure        → run: sharepoint-downloader login
  2  bad invocation
  3  capture failure             → no manifest/context within timeout
  4  DRM-protected recording     → cannot be downloaded by any client-side tool
  5  download/decrypt/mux failure

EXAMPLES
  sharepoint-downloader login
  sharepoint-downloader "https://contoso.sharepoint.com/personal/me/_layouts/15/stream.aspx?v=abc"
  sharepoint-downloader <url> --format transcript --transcript-format vtt --out ./out
  sharepoint-downloader <url1> <url2> --format video-audio --concurrency 8

LIMITATIONS
  - DRM-protected recordings cannot be downloaded (detected, exit 4).
  - Guest/unauthenticated viewers may fail token minting (sign in as a tenant
    member, or ask the owner to share via OneDrive).
  - The recording must be viewable by the signed-in account; access rules are
    enforced by SharePoint, not bypassed here.
`;

export interface CliOptions {
  urls: string[];
  command?: string;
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
  let opts: CliOptions;
  try {
    const { values, positionals } = parseArgs({
      args: argv,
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
    const command = positionals[0] === "login" ? "login" : undefined;
    const urls = command ? positionals.slice(1) : positionals;
    if (!command && urls.length === 0) {
      process.stdout.write(HELP);
      fail("ARGS", "No URL provided. Pass one or more recording URLs, or `login` first.");
    }
    opts = {
      urls,
      command,
      format: values.format!,
      transcriptFormat: values["transcript-format"]!,
      out: values.out!,
      filename: values.filename,
      concurrency,
      timeoutSec,
      headed: values.headed,
    };
  } catch (e: any) {
    if (e && typeof e.message === "string" && e.message.includes("failed to parse")) {
      fail("ARGS", e.message);
    }
    throw e;
  }
  return opts;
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

export async function main(argv: string[]): Promise<number> {
  const opts = parseCli(argv);

  if (opts.command === "login") {
    await runLogin();
    return EXIT.OK;
  }

  // Auto-trigger interactive login if .auth/ profile is missing.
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
        console.error("Run: node bin.js login   (then retry this command)");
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
          // "none"/"unknown" transcript is not fatal for the overall run —
          // but per spec semantics it is a capture-level failure when the
          // user asked ONLY for the transcript.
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
