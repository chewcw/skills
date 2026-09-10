// Transcript download orchestrator: derive drive/item identity → fetch
// metadata (expand → collection fallback) → fetch JSON via temporaryDownloadUrl
// → convert → write. Metadata + content fetches run INSIDE the page (page
// context fetch) for same-origin cookie auth, matching upstream behavior.
import { mkdirSync, writeFileSync } from "node:fs";
import { join, resolve } from "node:path";
import { convertJSONToGrouped, convertJSONToVTT } from "./transcripts.js";
import { sanitizeBaseName, sanitizeUrl } from "../util/sanitize.js";
import type { CaptureResult, TranscriptContext } from "../browser/capture.js";

export type TranscriptFormat = "json" | "vtt" | "vtt-grouped";

export interface TranscriptOpts {
  page: import("playwright").Page;
  pageUrl: string;
  capture: CaptureResult;
  format: TranscriptFormat;
  outDir: string;
  filename: string;
}

export type TranscriptStatus =
  | { kind: "ok"; path: string }
  | { kind: "none"; message: string }
  | { kind: "unknown"; message: string };

/** Port of upstream deriveTranscriptContext (manifest docid → g_fileInfo → page URL). */
export function deriveContext(
  capture: CaptureResult,
  pageUrl: string
): TranscriptContext | null {
  let driveId: string | null = null;
  let itemId: string | null = null;
  let sitePath: string | null = null;

  // 1. videomanifest.docid carries the canonical drives/{id}/items/{id} path
  if (capture.manifestUrl) {
    try {
      const docidRaw = new URL(capture.manifestUrl).searchParams.get("docid");
      if (docidRaw) {
        const docUrl = new URL(decodeURIComponent(docidRaw));
        const m = docUrl.pathname.match(
          /^(\/(?:personal|sites)\/[^/]+)\/_api\/v[0-9.]+\/drives\/([^/]+)\/items\/([^/?]+)/
        );
        if (m) {
          sitePath = m[1];
          driveId = m[2];
          itemId = m[3];
        }
      }
    } catch {
      /* ignore */
    }
  }
  // 2. g_fileInfo context (present on page load without playback)
  const ctx = capture.transcriptContext;
  if ((!driveId || !itemId || !sitePath) && ctx) {
    driveId = driveId || ctx.driveId;
    itemId = itemId || ctx.itemId;
    sitePath = sitePath || ctx.sitePath;
  }
  // 3. Fall back to current page path for sitePath
  if (!sitePath) {
    const m = new URL(pageUrl).pathname.match(/^(\/(?:personal|sites)\/[^/]+)/);
    if (m) sitePath = m[0];
  }
  if (!driveId || !itemId || !sitePath) return null;
  return { driveId, itemId, sitePath, hasTranscripts: ctx?.hasTranscripts ?? null, fileName: ctx?.fileName ?? null };
}

function writeTranscript(jsonText: string, format: TranscriptFormat, base: string, outDir: string): string {
  let outputData: string;
  let ext: string;
  if (format === "json") {
    outputData = JSON.stringify(JSON.parse(jsonText), null, 2);
    ext = ".json";
  } else if (format === "vtt") {
    outputData = convertJSONToVTT(jsonText);
    ext = ".vtt";
  } else {
    outputData = convertJSONToGrouped(jsonText);
    ext = ".txt";
  }
  mkdirSync(outDir, { recursive: true });
  const suffix = format === "vtt-grouped" ? "_transcript_grouped" : "_transcript";
  const path = resolve(join(outDir, base + suffix + ext));
  writeFileSync(path, outputData, "utf8");
  return path;
}

/**
 * Download the transcript for a captured recording page.
 * Fetches happen inside the page (same-origin cookies + captured bearer).
 */
export async function downloadTranscript(opts: TranscriptOpts): Promise<TranscriptStatus> {
  const cleanPageUrl = sanitizeUrl(opts.pageUrl);
  const ctx = deriveContext(opts.capture, cleanPageUrl);
  const gCtx = opts.capture.transcriptContext;
  // g_fileInfo definitively says never transcribed — skip the API round-trip
  if (gCtx && gCtx.hasTranscripts === false) {
    return { kind: "none", message: "SharePoint Stream confirms no transcript was generated for this recording." };
  }
  if (!ctx) {
    return { kind: "unknown", message: "Could not determine drive/item identity from the page (missing manifest and g_fileInfo context)." };
  }

  const baseUrl = `https://${new URL(cleanPageUrl).hostname}${ctx.sitePath}/_api/v2.1/drives/${ctx.driveId}/items/${ctx.itemId}`;
  const expandUrl = `${baseUrl}?select=media%2Ftranscripts%2CaudioTracks&%24expand=media%2Ftranscripts%2Cmedia%2FaudioTracks`;
  const collectionUrl = `${baseUrl}/media/transcripts`;
  const bearer = opts.capture.spApiBearer;

  const pageFetch = async (url: string): Promise<{ ok: boolean; status: number; json: any }> => {
    return pageEvaluateFetch(opts.page, url, bearer);
  };

  let resp = await pageFetch(expandUrl);
  if (!resp.ok) {
    resp = await pageFetch(collectionUrl);
  }
  if (!resp.ok) {
    return { kind: "unknown", message: `Transcript metadata fetch failed: HTTP ${resp.status}` };
  }
  const data = resp.json;
  let transcript: any = null;
  if (data && data.media && Array.isArray(data.media.transcripts) && data.media.transcripts.length > 0) {
    transcript = data.media.transcripts[0];
  } else if (data && Array.isArray(data.value) && data.value.length > 0 && data.value[0].temporaryDownloadUrl) {
    transcript = data.value.find((t: any) => t.isDefault) || data.value[0];
  } else if (data && data.temporaryDownloadUrl) {
    transcript = data;
  }
  if (!transcript || !transcript.temporaryDownloadUrl) {
    const definitivelyEmpty =
      (data && data.media && (!Array.isArray(data.media.transcripts) || data.media.transcripts.length === 0)) ||
      (data && Array.isArray(data.value) && data.value.length === 0);
    return definitivelyEmpty
      ? { kind: "none", message: "SharePoint Stream confirms no transcript was generated for this recording." }
      : { kind: "unknown", message: "Metadata response had no temporaryDownloadUrl (unexpected response shape)." };
  }

  // Fetch JSON content — temporaryDownloadUrl is pre-authed; add format=json
  const jsonUrl = transcript.temporaryDownloadUrl.includes("?")
    ? `${transcript.temporaryDownloadUrl}&format=json`
    : `${transcript.temporaryDownloadUrl}?format=json`;
  const contentResp = await pageEvaluateFetchRaw(opts.page, jsonUrl);
  if (!contentResp.ok) {
    return { kind: "unknown", message: `Transcript content fetch failed: HTTP ${contentResp.status}` };
  }
  const jsonText = contentResp.text;
  const base = sanitizeBaseName(opts.filename);
  const path = writeTranscript(jsonText, opts.format, base, opts.outDir);
  return { kind: "ok", path };
}

async function pageEvaluateFetch(
  page: import("playwright").Page,
  url: string,
  bearer: string | null
): Promise<{ ok: boolean; status: number; json: any }> {
  return page.evaluate(
    async ({ url, bearer }) => {
      const headers: Record<string, string> = { Accept: "application/json" };
      if (bearer) headers.Authorization = bearer;
      const r = await fetch(url, { credentials: "include", headers });
      let json: any = null;
      try {
        json = await r.json();
      } catch {
        json = null;
      }
      return { ok: r.ok, status: r.status, json };
    },
    { url, bearer }
  );
}

async function pageEvaluateFetchRaw(
  page: import("playwright").Page,
  url: string
): Promise<{ ok: boolean; status: number; text: string }> {
  return page.evaluate(async (u) => {
    const r = await fetch(u, { credentials: "include" });
    return { ok: r.ok, status: r.status, text: await r.text() };
  }, url);
}
