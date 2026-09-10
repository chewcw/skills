// Video download orchestrator: manifest fetch → parse → segment download →
// decrypt → mux → write. Pure Node; the browser is already closed by now.
import { mkdirSync, writeFileSync } from "node:fs";
import { join, resolve } from "node:path";
import { parseDashManifest, detectHardDrm } from "./dash.js";
import { downloadTrack, svcMsFetchInit } from "./segments.js";
import { muxTracks } from "./mux.js";
import { sanitizeFilename, sanitizeUrl } from "../util/sanitize.js";
import type { CaptureResult } from "../browser/capture.js";
import type { FetchLike } from "./segments.js";

export type VideoFormat = "video-audio" | "video-only" | "audio-m4a";

export interface VideoOpts {
  capture: CaptureResult;
  format: VideoFormat;
  outDir: string;
  filename: string;
  concurrency: number;
  onProgress?: (done: number, total: number, text: string) => void;
}

/**
 * Download the video/audio for a captured recording page.
 * Returns the absolute path of the written file.
 */
export async function downloadVideo(opts: VideoOpts): Promise<string> {
  const { capture, format } = opts;
  if (!capture.manifestUrl) {
    throw new Error("No videomanifest URL captured — cannot download video");
  }
  const fetchImpl: FetchLike = (url, init) => fetch(url, init);
  const manifestUrl = sanitizeUrl(capture.manifestUrl || "");
  const res = await fetchImpl(manifestUrl, svcMsFetchInit({}, capture.spopActoken));
  if (!res.ok) {
    throw new Error(`Manifest fetch failed: HTTP ${res.status}`);
  }
  const xmlText = await res.text();
  // Hard DRM check before any heavy work (also enforced inside
  // parseDashManifest; this gives the clearer pre-flight error).
  if (detectHardDrm(xmlText)) {
    const err: any = new Error("DRM_PROTECTED");
    err.isDrm = true;
    throw err;
  }
  const allTracks = parseDashManifest(xmlText, manifestUrl);
  if (!allTracks.length) throw new Error("No tracks found in manifest");

  const videoTrack = allTracks.find((t) => t.type === "video" || t.type === "muxed");
  const audioTrack = allTracks.find((t) => t.type === "audio");

  let tracksToDownload: typeof allTracks;
  let isSeparate = false;
  if (format === "video-audio") {
    if (!audioTrack || allTracks.length === 1) {
      tracksToDownload = [videoTrack || allTracks[0]];
    } else {
      tracksToDownload = [videoTrack, audioTrack].filter((t): t is NonNullable<typeof t> => Boolean(t));
      isSeparate = tracksToDownload.length > 1;
    }
  } else if (format === "audio-m4a") {
    tracksToDownload = [audioTrack || allTracks[0]];
  } else {
    tracksToDownload = [videoTrack || allTracks[0]];
  }

  const trackData = await downloadTrack(tracksToDownload, {
    concurrency: opts.concurrency,
    spopActoken: capture.spopActoken,
    onProgress: opts.onProgress,
  });

  mkdirSync(opts.outDir, { recursive: true });
  const safeName = sanitizeFilename(opts.filename);
  let outPath: string;
  if (isSeparate) {
    const muxed = await muxTracks(trackData[0], trackData[1], opts.onProgress);
    outPath = resolve(join(opts.outDir, safeName + ".mp4"));
    writeFileSync(outPath, muxed);
  } else {
    const ext = format === "audio-m4a" ? ".m4a" : ".mp4";
    // Single track: write [init, ...segments] concatenated
    const chunks = trackData[0];
    outPath = resolve(join(opts.outDir, safeName + ext));
    writeFileSync(
      outPath,
      Buffer.concat(chunks.map((c) => Buffer.from(new Uint8Array(c))))
    );
  }
  return outPath;
}
