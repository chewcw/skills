import { describe, expect, it } from "vitest";
import {
  parseSpItemUrl,
  readGFileInfo,
  trimManifestUrl,
  extractSpopActoken,
} from "../src/browser/capture.js";

describe("trimManifestUrl", () => {
  it("trims at index&format=dash", () => {
    expect(
      trimManifestUrl("https://x.svc.ms/videomanifest?part=index&format=dash&extra=1")
    ).toBe("https://x.svc.ms/videomanifest?part=index&format=dash");
  });
  it("leaves URLs without the marker untouched", () => {
    expect(trimManifestUrl("https://x.svc.ms/videomanifest?a=1")).toBe("https://x.svc.ms/videomanifest?a=1");
  });
});

describe("parseSpItemUrl", () => {
  it("extracts site/drive/item from a personal-path spItemUrl", () => {
    const parsed = parseSpItemUrl(
      "/personal/adele/_api/v2.0/drives/b!abc123/items/0123456789abcdef"
    );
    expect(parsed).toEqual({
      sitePath: "/personal/adele",
      driveId: "b!abc123",
      itemId: "0123456789abcdef",
    });
  });
  it("works for sites paths and v2.1", () => {
    expect(parseSpItemUrl("/sites/TeamA/_api/v2.1/drives/d1/items/i1")?.sitePath).toBe("/sites/TeamA");
  });
  it("rejects non-drive paths", () => {
    expect(parseSpItemUrl("/personal/adele/Documents/file.mp4")).toBeNull();
  });
});

describe("readGFileInfo", () => {
  it("builds transcript context from g_fileInfo", () => {
    const ctx = readGFileInfo({
      ".spItemUrl": "https://contoso.sharepoint.com/personal/adele/_api/v2.0/drives/b!abc/items/0123",
      displayName: "Weekly Sync.mp4",
      hasTranscripts: true,
    });
    // displayName is used verbatim upstream (extension NOT stripped); only
    // g.name gets stripped.
    expect(ctx?.fileName).toBe("Weekly Sync.mp4");
    expect(ctx?.sitePath).toBe("/personal/adele");
    expect(ctx?.driveId).toBe("b!abc");
    expect(ctx?.itemId).toBe("0123");
    expect(ctx?.hasTranscripts).toBe(true);
  });
  it("falls back through name (extension-stripped) then title", () => {
    const ctx = readGFileInfo({
      ".spItemUrl": "https://contoso.sharepoint.com/sites/T/_api/v2.0/drives/d/items/i",
      name: "recording.mp4",
      title: "fallback",
    });
    expect(ctx?.fileName).toBe("recording");
    const ctx2 = readGFileInfo({
      ".spItemUrl": "https://contoso.sharepoint.com/sites/T/_api/v2.0/drives/d/items/i",
      title: "fallback",
    });
    expect(ctx2?.fileName).toBe("fallback");
  });
  it("returns null without .spItemUrl", () => {
    expect(readGFileInfo({ displayName: "x" })).toBeNull();
  });
  it("passes hasTranscripts=false through (definitive no-transcript)", () => {
    const ctx = readGFileInfo({
      ".spItemUrl": "https://contoso.sharepoint.com/sites/T/_api/v2.0/drives/d/items/i",
      hasTranscripts: false,
    });
    expect(ctx?.hasTranscripts).toBe(false);
  });
});

describe("extractSpopActoken", () => {
  it("is case-insensitive", () => {
    expect(extractSpopActoken({ "X-SpopActoken": "tok" })).toBe("tok");
    expect(extractSpopActoken({ "x-spopactoken": "tok" })).toBe("tok");
  });
  it("returns null when absent", () => {
    expect(extractSpopActoken({ authorization: "Bearer x" })).toBeNull();
  });
});
