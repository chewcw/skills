// Port of upstream content.js downloadDashSegments + fetchWithRetry.
// Global concurrency budget across all tracks, AES-128-CBC decrypt via
// node:crypto webcrypto, 429/503 retry honoring Retry-After (cap 30s, 6 attempts).
import { webcrypto } from "node:crypto";

export type FetchLike = (url: string, init?: RequestInit) => Promise<Response>;
export type SleepLike = (ms: number) => Promise<void>;

export interface DownloadTrackOpts {
  concurrency: number;
  spopActoken?: string | null;
  fetchImpl?: FetchLike;
  sleepImpl?: SleepLike;
  onProgress?: (done: number, total: number, text: string) => void;
  signal?: AbortSignal;
}

const MAX_ATTEMPTS = 6;
const BACKOFF_CAP_MS = 30_000;

export function svcMsFetchInit(extra: RequestInit = {}, spopActoken?: string | null): RequestInit {
  const init: RequestInit = { ...extra };
  if (spopActoken) {
    init.headers = { ...(init.headers as Record<string, string> | undefined), "x-spopactoken": spopActoken };
  }
  return init;
}

const defaultSleep: SleepLike = (ms) => new Promise((r) => setTimeout(r, ms));

// Retry on 429/503 + transient network errors. Honors Retry-After (seconds)
// when the server sends one; otherwise exponential backoff capped at 30s.
export async function fetchWithRetry(
  url: string,
  init: RequestInit | undefined,
  fetchImpl: FetchLike,
  signal: AbortSignal | undefined,
  sleep: SleepLike,
  onThrottle?: (info: { attempt: number; delayMs: number; status: number }) => void,
  maxAttempts: number = MAX_ATTEMPTS
): Promise<Response> {
  let attempt = 0;
  for (;;) {
    attempt++;
    if (signal?.aborted) throw new Error("Cancelled");
    let resp: Response;
    try {
      resp = await fetchImpl(url, init);
    } catch (e: any) {
      if (e?.name === "AbortError") throw e;
      if (attempt >= maxAttempts) throw e;
      const delayMs = Math.min(1000 * Math.pow(2, attempt - 1), BACKOFF_CAP_MS);
      onThrottle?.({ attempt, delayMs, status: 0 });
      await sleep(delayMs);
      continue;
    }
    // 429 = throttle; 503 = transient overload. Anything else: surface to caller.
    if ((resp.status === 429 || resp.status === 503) && attempt < maxAttempts) {
      const headerSecs = parseInt(resp.headers.get("Retry-After") || "", 10);
      const delayMs =
        Number.isFinite(headerSecs) && headerSecs > 0
          ? Math.min(headerSecs * 1000, BACKOFF_CAP_MS)
          : Math.min(1000 * Math.pow(2, attempt - 1), BACKOFF_CAP_MS);
      onThrottle?.({ attempt, delayMs, status: resp.status });
      await sleep(delayMs);
      continue;
    }
    return resp;
  }
}

async function importAesKey(keyBuf: ArrayBuffer): Promise<CryptoKey> {
  return webcrypto.subtle.importKey("raw", keyBuf, { name: "AES-CBC" }, false, ["decrypt"]);
}

/** Returns one ordered chunk array [init, ...segments] per track — the shape
 * the mux worker and file writer consume (upstream downloadDashSegments). */
export async function downloadTrack(
  tracks: import("./dash.js").DashTrack[],
  opts: DownloadTrackOpts
): Promise<ArrayBuffer[][]> {
  const fetchImpl = opts.fetchImpl ?? ((u: string, i?: RequestInit) => fetch(u, i));
  const sleep = opts.sleepImpl ?? defaultSleep;
  const signal = opts.signal;
  const concurrency = Math.max(1, Math.min(16, opts.concurrency));

  const totalSegs = tracks.reduce((s, t) => s + (t.initUrl ? 1 : 0) + t.segments.length, 0);
  let done = 0;
  const report = (text: string) => opts.onProgress?.(done, totalSegs, text);
  const noteThrottle = ({ attempt, delayMs, status }: { attempt: number; delayMs: number; status: number }) => {
    report(
      `HTTP ${status || "network"} — backing off ${Math.round(delayMs / 1000)}s (attempt ${attempt})...`
    );
  };

  // Per-track preamble (encryption key + init segment) — parallel across
  // tracks, exempt from the segment budget.
  const trackStates = await Promise.all(
    tracks.map(async (track) => {
      let cryptoKey: CryptoKey | null = null;
      if (track.encryption) {
        report(`Fetching encryption key...`);
        const init = track.encryption.keyUri.includes("svc.ms")
          ? svcMsFetchInit({ signal }, opts.spopActoken)
          : { signal };
        const keyResp = await fetchWithRetry(track.encryption.keyUri, init, fetchImpl, signal, sleep, noteThrottle);
        if (!keyResp.ok) throw new Error(`Encryption key fetch failed: HTTP ${keyResp.status}`);
        cryptoKey = await importAesKey(await keyResp.arrayBuffer());
      }
      async function decryptIfNeeded(buf: ArrayBuffer): Promise<ArrayBuffer> {
        if (!cryptoKey) return buf;
        return (await webcrypto.subtle.decrypt(
          { name: "AES-CBC", iv: track.encryption!.iv as BufferSource },
          cryptoKey,
          buf
        )) as ArrayBuffer;
      }
      const orderedBufs = new Array<ArrayBuffer>((track.initUrl ? 1 : 0) + track.segments.length);
      let segStart = 0;
      if (track.initUrl) {
        report(`Fetching init segment...`);
        const r = await fetchWithRetry(track.initUrl, { signal }, fetchImpl, signal, sleep, noteThrottle);
        if (!r.ok) throw new Error(`Init segment failed: HTTP ${r.status} for ${track.initUrl}`);
        orderedBufs[0] = await decryptIfNeeded(await r.arrayBuffer());
        done++;
        segStart = 1;
      }
      return { track, orderedBufs, segStart, decryptIfNeeded };
    })
  );

  // Flat work queue of (trackState, segmentIndex) pairs across all tracks,
  // drained by a single global concurrency limiter.
  const queue: { st: (typeof trackStates)[0]; si: number }[] = [];
  for (const st of trackStates) {
    for (let si = 0; si < st.track.segments.length; si++) queue.push({ st, si });
  }
  report(`Downloading ${queue.length} segments (${concurrency} parallel)...`);

  await new Promise<void>((resolve, reject) => {
    if (queue.length === 0) {
      resolve();
      return;
    }
    let qIdx = 0;
    let inFlight = 0;
    let rejected = false;
    function launch() {
      while (!rejected && inFlight < concurrency && qIdx < queue.length) {
        if (signal?.aborted) {
          rejected = true;
          reject(new Error("Cancelled"));
          return;
        }
        const job = queue[qIdx++];
        inFlight++;
        fetchWithRetry(job.st.track.segments[job.si], { signal }, fetchImpl, signal, sleep, noteThrottle)
          .then((r) => {
            if (!r.ok)
              throw new Error(`Segment failed: HTTP ${r.status} for ${job.st.track.segments[job.si]}`);
            return r.arrayBuffer();
          })
          .then((buf) => job.st.decryptIfNeeded(buf))
          .then((buf) => {
            if (rejected) return;
            job.st.orderedBufs[job.st.segStart + job.si] = buf;
            done++;
            report(`Downloading segments... (${done}/${totalSegs})`);
            inFlight--;
            if (inFlight === 0 && qIdx >= queue.length) resolve();
            else launch();
          })
          .catch((err) => {
            if (rejected) return;
            rejected = true;
            reject(err);
          });
      }
    }
    launch();
  });

  return trackStates.map((s) => s.orderedBufs);
}
