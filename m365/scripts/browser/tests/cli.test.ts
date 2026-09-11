import { afterEach, describe, expect, it, vi } from "vitest";
import { EXIT } from "../src/util/output.js";

// Mock all I/O-bearing modules before importing cli.ts
vi.mock("../src/browser/session.js", () => ({
  launchSession: vi.fn(async () => ({
    context: { close: vi.fn(async () => {}) },
    page: { url: () => "https://contoso.sharepoint.com/page" },
  })),
  looksLikeLoginRedirect: (url: string) => url.includes("login.microsoft"),
  AUTH_DIR: "/tmp/test-auth",
}));
vi.mock("../src/browser/login.js", () => ({ runLogin: vi.fn(async () => {}) }));
vi.mock("../src/browser/capture.js", () => ({
  captureFromPage: vi.fn(async () => ({
    manifestUrl: "https://x.svc.ms/videomanifest?part=index&format=dash",
    spopActoken: "tok",
    spApiBearer: "Bearer x",
    transcriptContext: {
      sitePath: "/personal/adele",
      driveId: "d1",
      itemId: "i1",
      hasTranscripts: true,
      fileName: "My Meeting.mp4",
    },
  })),
}));
vi.mock("../src/download/video.js", () => ({
  downloadVideo: vi.fn(async () => "/abs/out/My Meeting.mp4"),
}));
vi.mock("../src/download/transcript.js", () => ({
  downloadTranscript: vi.fn(async () => ({ kind: "ok", path: "/abs/out/My Meeting_transcript_grouped.txt" })),
}));
vi.mock("../src/inspect/inspector.js", () => ({
  run: vi.fn(async () => "https://contoso.sharepoint.com/stream.aspx?v=abc"),
  NoTranscriptButtonError: class NoTranscriptButtonError extends Error {},
}));

import { main, parseCli } from "../src/cli.js";
import { runLogin } from "../src/browser/login.js";
import { downloadVideo } from "../src/download/video.js";
import { downloadTranscript } from "../src/download/transcript.js";
import { run as runInspectCapture } from "../src/inspect/inspector.js";

vi.mock("node:fs", async (importOriginal) => {
  const mod: any = await importOriginal();
  return { ...mod, existsSync: () => true };
});

afterEach(() => {
  vi.clearAllMocks();
  vi.spyOn(process.stdout, "write").mockImplementation(() => true);
  vi.spyOn(process.stderr, "write").mockImplementation(() => true);
  vi.restoreAllMocks();
});

describe("parseCli download", () => {
  it("rejects invalid concurrency with exit 2", () => {
    const spy = vi.spyOn(process, "exit").mockImplementation((() => {
      throw new Error("__exit__");
    }) as any);
    vi.spyOn(process.stderr, "write").mockImplementation(() => true);
    expect(() => parseCli(["download", "https://x"])).not.toThrow();
    expect(() => parseCli(["download", "https://x", "--concurrency", "32"])).toThrow("__exit__");
    expect(spy).toHaveBeenCalledWith(2);
  });
  it("rejects invalid format", () => {
    vi.spyOn(process, "exit").mockImplementation((() => {
      throw new Error("__exit__");
    }) as any);
    vi.spyOn(process.stderr, "write").mockImplementation(() => true);
    expect(() => parseCli(["download", "https://x", "--format", "wav"])).toThrow("__exit__");
  });
  it("accepts valid args", () => {
    const opts = parseCli(["download", "https://a", "https://b", "--concurrency", "8", "--format", "transcript"]);
    expect(opts.urls).toEqual(["https://a", "https://b"]);
    expect(opts.concurrency).toBe(8);
    expect(opts.format).toBe("transcript");
    expect(opts.transcriptFormat).toBe("vtt-grouped");
    expect(opts.command).toBe("download");
  });
});

describe("parseCli inspect", () => {
  it("parses inspect url + timeout", () => {
    const opts = parseCli(["inspect", "https://outlook.office.com/x", "--timeout", "45"]);
    expect(opts.command).toBe("inspect");
    expect(opts.urls).toEqual(["https://outlook.office.com/x"]);
    expect(opts.timeoutSec).toBe(45);
  });
  it("rejects missing url", () => {
    vi.spyOn(process, "exit").mockImplementation((() => {
      throw new Error("__exit__");
    }) as any);
    vi.spyOn(process.stderr, "write").mockImplementation(() => true);
    vi.spyOn(process.stdout, "write").mockImplementation(() => true);
    expect(() => parseCli(["inspect"])).toThrow("__exit__");
  });
});

describe("main dispatch", () => {
  it("routes login to runLogin without touching URLs", async () => {
    const code = await main(["login"]);
    expect(runLogin).toHaveBeenCalledOnce();
    expect(code).toBe(EXIT.OK);
  });

  it("processes 2 URLs sequentially, defaults to all formats", async () => {
    const code = await main(["download", "https://a", "https://b"]);
    expect(downloadVideo).toHaveBeenCalledTimes(2);
    expect(downloadTranscript).toHaveBeenCalledTimes(2);
    expect(code).toBe(EXIT.OK);
  });

  it("transcript-only skips video orchestrator", async () => {
    await main(["download", "https://a", "--format", "transcript"]);
    expect(downloadVideo).not.toHaveBeenCalled();
    expect(downloadTranscript).toHaveBeenCalledOnce();
  });

  it("video-only skips transcript orchestrator", async () => {
    await main(["download", "https://a", "--format", "video-audio"]);
    expect(downloadVideo).toHaveBeenCalledOnce();
    expect(downloadTranscript).not.toHaveBeenCalled();
  });

  it("inspect delegates to inspector run and returns OK", async () => {
    const code = await main(["inspect", "https://outlook.office.com/x"]);
    expect(runInspectCapture).toHaveBeenCalledOnce();
    expect(code).toBe(EXIT.OK);
  });
});
