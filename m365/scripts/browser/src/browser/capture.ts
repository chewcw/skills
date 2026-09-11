// Capture layer — replaces the extension's intercept.js/content.js pair.
// Playwright observes the page's own requests from outside (no injection):
//   - videomanifest URL (excluding stale tempauth URLs), trimmed at
//     index&format=dash — same rule as upstream
//   - x-spopactoken header from that request (required by the .svc.ms CDN)
//   - Authorization bearer from any /_api/v2.x/ sharepoint.com call
//   - transcript context from the page's g_fileInfo global (polled), the
//     load-time source that works even when playback never starts
import type { Page } from "playwright";
import { sanitizeUrl } from "../util/sanitize.js";

export interface TranscriptContext {
  driveId: string | null;
  itemId: string | null;
  sitePath: string | null;
  hasTranscripts: boolean | null;
  fileName: string | null;
}

export interface CaptureResult {
  manifestUrl: string | null;
  spopActoken: string | null;
  spApiBearer: string | null;
  transcriptContext: TranscriptContext | null;
}

// --- Pure helpers (unit-testable) ---

/** Trim the manifest URL at index&format=dash (upstream rule). */
export function trimManifestUrl(url: string): string {
  let manifestUrl = url;
  const dashIndex = manifestUrl.indexOf("index&format=dash");
  if (dashIndex !== -1) {
    manifestUrl = manifestUrl.substring(0, dashIndex + "index&format=dash".length);
  }
  return manifestUrl;
}

/** Extract drive/item/site from a g_fileInfo .spItemUrl pathname. */
export function parseSpItemUrl(pathname: string): { sitePath: string; driveId: string; itemId: string } | null {
  const m = pathname.match(/^(\/(?:personal|sites)\/[^/]+)\/_api\/v[0-9.]+\/drives\/([^/]+)\/items\/([^/?]+)/);
  if (!m) return null;
  return { sitePath: m[1], driveId: m[2], itemId: m[3] };
}

/** Read capture-relevant fields out of the page's g_fileInfo global. */
export interface GFileInfo {
  ".spItemUrl"?: string;
  displayName?: string;
  name?: string;
  title?: string;
  hasTranscripts?: boolean;
}
export function readGFileInfo(g: GFileInfo): TranscriptContext | null {
  const spItemUrl = g && g[".spItemUrl"];
  if (!spItemUrl) return null;
  try {
    const u = new URL(spItemUrl);
    const parsed = parseSpItemUrl(u.pathname);
    if (!parsed) return null;
    const fileName =
      g.displayName || (g.name ? g.name.replace(/\.[^.]+$/, "") : null) || g.title || null;
    return {
      sitePath: parsed.sitePath,
      driveId: parsed.driveId,
      itemId: parsed.itemId,
      hasTranscripts: typeof g.hasTranscripts === "boolean" ? g.hasTranscripts : null,
      fileName,
    };
  } catch {
    return null;
  }
}

/** Decide whether the current page URL means the session is not signed in. */
export function extractSpopActoken(headers: Record<string, string>): string | null {
  const key = Object.keys(headers).find((k) => k.toLowerCase() === "x-spopactoken");
  return key ? headers[key] : null;
}

// --- Page capture loop ---

/** Evaluate g_fileInfo inside the page (MAIN-world global, read directly). */
async function pollGFileInfo(page: Page): Promise<TranscriptContext | null> {
  try {
    const g = await page.evaluate(() => {
      const gi = (window as any).g_fileInfo;
      return gi ? { ".spItemUrl": gi[".spItemUrl"], displayName: gi.displayName, name: gi.name, title: gi.title, hasTranscripts: gi.hasTranscripts } : null;
    });
    return g ? readGFileInfo(g) : null;
  } catch {
    return null; // page navigating/closed — retry on next tick
  }
}

async function nudgePlayback(page: Page): Promise<void> {
  try {
    await page.evaluate(() => {
      const video = document.querySelector("video");
      if (video) {
        video.play().catch(() => {});
        return;
      }
      const btn = document.querySelector<HTMLButtonElement>('button[aria-label*="Play" i]');
      btn?.click();
    });
  } catch {
    /* best-effort */
  }
}

/**
 * Navigate to the URL and wait for the player to emit the artifacts we need.
 * Resolves early once the manifest + token + transcript context are captured;
 * otherwise returns whatever was gathered when timeoutMs expires. Nudges
 * playback once if nothing has fired after 15s.
 */
export async function captureFromPage(
  page: Page,
  url: string,
  timeoutMs: number,
  onProgress?: (text: string) => void
): Promise<CaptureResult> {
  const result: CaptureResult = {
    manifestUrl: null,
    spopActoken: null,
    spApiBearer: null,
    transcriptContext: null,
  };

  const onReq = (req: { url(): string; headers(): Record<string, string> }) => {
    const reqUrl = req.url();
    // Videomanifest request — capture URL + spopactoken (never downgrade from
    // "token present" to "token missing", as upstream).
    if (reqUrl.includes("videomanifest") && !/tempauth/i.test(reqUrl)) {
      result.manifestUrl = sanitizeUrl(trimManifestUrl(reqUrl));
      const tok = extractSpopActoken(req.headers());
      if (tok) result.spopActoken = tok;
      return;
    }
    // Any _api/v2.x sharepoint.com call — capture bearer for transcript
    // metadata fetches (guest scenarios where cookie auth alone is refused).
    if (/_api\/v[0-9.]+\//.test(reqUrl) && reqUrl.includes("sharepoint.com")) {
      const auth = Object.entries(req.headers()).find(([k]) => k.toLowerCase() === "authorization");
      if (auth && /^Bearer\s+/i.test(auth[1])) result.spApiBearer = auth[1];
    }
  };
  page.on("request", onReq as any);

  try {
    await page.goto(sanitizeUrl(url), { waitUntil: "domcontentloaded", timeout: timeoutMs });
  } catch (e: any) {
    if (!/session/i.test(e?.message || "")) onProgress?.(`navigation: ${e?.message || e}`);
  }

  const start = Date.now();
  let nudged = false;
  while (Date.now() - start < timeoutMs) {
    if (!result.transcriptContext) {
      result.transcriptContext = await pollGFileInfo(page);
    }
    const haveManifest = !!result.manifestUrl;
    const haveContext = !!(result.transcriptContext?.driveId && result.transcriptContext?.itemId);
    if (haveManifest && haveContext) break;
    if (!nudged && !haveManifest && Date.now() - start > 15_000) {
      nudged = true;
      onProgress?.("No manifest yet — nudging playback...");
      await nudgePlayback(page);
    }
    onProgress?.(
      `Capturing... manifest=${haveManifest ? "yes" : "no"} context=${haveContext ? "yes" : "no"} (${Math.round((Date.now() - start) / 1000)}s/${Math.round(timeoutMs / 1000)}s)`
    );
    await new Promise((r) => setTimeout(r, 250));
  }

  page.off("request", onReq as any);
  return result;
}
