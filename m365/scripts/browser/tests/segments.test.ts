import { webcrypto } from "node:crypto";
import { describe, expect, it } from "vitest";
import { downloadTrack, svcMsFetchInit, type FetchLike } from "../src/download/segments.js";
import type { DashTrack } from "../src/download/dash.js";

const encoder = new TextEncoder();
const bytes = (s: string) => encoder.encode(s);
const decodeTrack = (chunks: ArrayBuffer[]) =>
  new TextDecoder().decode(new Uint8Array(chunks.flatMap((c) => Array.from(new Uint8Array(c)))));

function resp(status: number, body: string | Uint8Array, headers: Record<string, string> = {}): Response {
  const b = typeof body === "string" ? bytes(body) : body;
  return new Response(b.slice().buffer as ArrayBuffer, { status, headers });
}

function makeTrack(partial: Partial<DashTrack>): DashTrack {
  return {
    type: "video",
    mimeType: "video/mp4",
    initUrl: "https://cdn.example/init.mp4",
    segments: ["https://cdn.example/seg-1.mp4", "https://cdn.example/seg-2.mp4"],
    encryption: null,
    ...partial,
  };
}

describe("downloadTrack", () => {
  it("returns ordered buffers: init first, then segments in manifest order", async () => {
    const calls: string[] = [];
    const fetchImpl: FetchLike = async (url) => {
      calls.push(url);
      return resp(200, url.endsWith("init.mp4") ? "INIT" : url.endsWith("-1.mp4") ? "S1" : "S2");
    };
    const out = await downloadTrack([makeTrack({})], { concurrency: 2, fetchImpl });
    expect(out.length).toBe(1);
    expect(decodeTrack(out[0])).toBe("INITS1S2");
  });

  it("retries 429 honoring Retry-After then succeeds", async () => {
    let attempts = 0;
    const sleeps: number[] = [];
    const fetchImpl: FetchLike = async () => {
      attempts++;
      if (attempts <= 2) return resp(429, "throttled", { "Retry-After": "1" });
      return resp(200, "ok");
    };
    // initUrl "" → init skipped; only the segment is fetched (3 attempts)
    const out = await downloadTrack(
      [makeTrack({ initUrl: "", segments: ["https://cdn.example/seg-1.mp4"] })],
      { concurrency: 1, fetchImpl, sleepImpl: async (ms) => void sleeps.push(ms) }
    );
    expect(decodeTrack(out[0])).toBe("ok");
    expect(attempts).toBe(3);
    expect(sleeps).toEqual([1000, 1000]);
  });

  it("AES-decrypts SEA-encrypted segments with the fetched key", async () => {
    const rawKey = webcrypto.getRandomValues(new Uint8Array(16));
    const iv = new Uint8Array(16);
    webcrypto.getRandomValues(iv);
    const key = await webcrypto.subtle.importKey("raw", rawKey, { name: "AES-CBC" }, false, ["encrypt"]);
    // Upstream decrypts the init segment too — encrypt both.
    const encInit = await webcrypto.subtle.encrypt({ name: "AES-CBC", iv }, key, bytes("I"));
    const enc = await webcrypto.subtle.encrypt({ name: "AES-CBC", iv }, key, bytes("secret-payload"));

    const track = makeTrack({
      segments: ["https://cdn.example/seg-1.mp4"],
      encryption: { scheme: "aes-128-cbc", keyUri: "https://cdn.example/key", iv },
    });
    const fetchImpl: FetchLike = async (url) => {
      if (url.endsWith("/key")) return resp(200, new Uint8Array(rawKey));
      if (url.includes("init")) return resp(200, new Uint8Array(encInit));
      return resp(200, new Uint8Array(enc));
    };
    const out = await downloadTrack([track], { concurrency: 1, fetchImpl });
    expect(decodeTrack(out[0])).toContain("secret-payload");
  });

  it("sends x-spopactoken for .svc.ms key fetches only", async () => {
    const headersSeen: string[] = [];
    const track = makeTrack({
      segments: ["https://cdn.example/seg-1.mp4"],
      encryption: { scheme: "aes-128-cbc", keyUri: "https://example.svc.ms/key/abc", iv: new Uint8Array(16) },
    });
    const rawKey = webcrypto.getRandomValues(new Uint8Array(16));
    const key = await webcrypto.subtle.importKey("raw", rawKey, { name: "AES-CBC" }, false, ["encrypt"]);
    const encInit = await webcrypto.subtle.encrypt({ name: "AES-CBC", iv: new Uint8Array(16) }, key, bytes("I"));
    const enc = await webcrypto.subtle.encrypt({ name: "AES-CBC", iv: new Uint8Array(16) }, key, bytes("data"));
    const fetchImpl: FetchLike = async (url, init) => {
      const h = (init?.headers || {}) as Record<string, string>;
      headersSeen.push(`${url} :: ${h["x-spopactoken"] ?? "none"}`);
      if (url.includes("svc.ms")) return resp(200, new Uint8Array(rawKey));
      if (url.includes("init")) return resp(200, new Uint8Array(encInit));
      return resp(200, new Uint8Array(enc));
    };
    await downloadTrack([track], { concurrency: 1, fetchImpl, spopActoken: "tok123" });
    expect(headersSeen.find((h) => h.includes("svc.ms"))).toContain("tok123");
    expect(headersSeen.find((h) => h.includes("seg-1"))).toContain("none");
  });

  it("throws after 6 attempts on persistent 429", async () => {
    let attempts = 0;
    const fetchImpl: FetchLike = async () => {
      attempts++;
      return resp(429, "throttled");
    };
    await expect(
      downloadTrack([makeTrack({ segments: ["https://cdn.example/seg-1.mp4"] })], {
        concurrency: 1,
        fetchImpl,
        sleepImpl: async () => {},
      })
    ).rejects.toThrow();
    expect(attempts).toBe(6);
  });

  it("retries transient network errors", async () => {
    let attempts = 0;
    const fetchImpl: FetchLike = async () => {
      attempts++;
      if (attempts === 1) throw new Error("ECONNRESET");
      return resp(200, "ok");
    };
    const out = await downloadTrack(
      [makeTrack({ initUrl: "", segments: ["https://cdn.example/seg-1.mp4"] })],
      { concurrency: 1, fetchImpl, sleepImpl: async () => {} }
    );
    expect(decodeTrack(out[0])).toBe("ok");
  });
});

describe("svcMsFetchInit", () => {
  it("adds x-spopactoken header for .svc.ms requests when token present", () => {
    const init = svcMsFetchInit({ signal: undefined }, "tok");
    expect(init.headers).toMatchObject({ "x-spopactoken": "tok" });
  });
  it("passes through when no token", () => {
    const init = svcMsFetchInit({}, null);
    expect(init.headers).toBeUndefined();
  });
});
