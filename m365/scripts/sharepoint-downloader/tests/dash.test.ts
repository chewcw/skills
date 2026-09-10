import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import { detectHardDrm, DrmProtectedError, parseDashManifest } from "../src/download/dash.js";

const here = dirname(fileURLToPath(import.meta.url));
const readFixture = (name: string) => readFileSync(join(here, "fixtures", name), "utf8");

describe("parseDashManifest (SEA fixture)", () => {
  const manifestUrl =
    "https://contoso.sharepoint.com/personal/adele/_layouts/15/stream.aspx?v=abc";
  const tracks = parseDashManifest(readFixture("manifest-sea.xml"), manifestUrl);

  it("returns video + audio tracks, highest-bandwidth representation each", () => {
    expect(tracks.length).toBe(2);
    expect(tracks[0].type).toBe("video");
    expect(tracks[1].type).toBe("audio");
  });

  it("expands SegmentTimeline S(t,d,r) into segment URLs", () => {
    // video: r=2 → 3 segments + 1 more S entry = 4 total
    expect(tracks[0].segments).toEqual([
      "https://contoso.sharepoint.com/personal/adele/_api/v2.0/drives/b!abc/items/0123/transform/video/seg-v-1.mp4",
      "https://contoso.sharepoint.com/personal/adele/_api/v2.0/drives/b!abc/items/0123/transform/video/seg-v-2.mp4",
      "https://contoso.sharepoint.com/personal/adele/_api/v2.0/drives/b!abc/items/0123/transform/video/seg-v-3.mp4",
      "https://contoso.sharepoint.com/personal/adele/_api/v2.0/drives/b!abc/items/0123/transform/video/seg-v-4.mp4",
    ]);
    expect(tracks[0].initUrl).toBe(
      "https://contoso.sharepoint.com/personal/adele/_api/v2.0/drives/b!abc/items/0123/transform/video/init-v.mp4"
    );
    expect(tracks[1].segments.length).toBe(2);
  });

  it("extracts SEA AES-128-CBC encryption with 16-byte IV", () => {
    for (const t of tracks) {
      expect(t.encryption).not.toBeNull();
      expect(t.encryption!.scheme).toBe("aes-128-cbc");
      expect(t.encryption!.keyUri).toBe("https://example.svc.ms/key/abc");
      expect(t.encryption!.iv.length).toBe(16);
      expect(Array.from(t.encryption!.iv)).toEqual([
        0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07, 0x08,
        0x09, 0x0a, 0x0b, 0x0c, 0x0d, 0x0e, 0x0f, 0x10,
      ]);
    }
  });

  it("throws DrmProtectedError on hard-DRM manifest", () => {
    expect(() =>
      parseDashManifest(readFixture("manifest-drm.xml"), manifestUrl)
    ).toThrow(DrmProtectedError);
  });
});

describe("parseDashManifest (duration fixture, no BaseURL)", () => {
  it("resolves segment URLs against the manifest URL directory", () => {
    const manifestUrl = "https://contoso.sharepoint.com/path/to/manifest.curl";
    const tracks = parseDashManifest(readFixture("manifest-duration.xml"), manifestUrl);
    expect(tracks.length).toBe(1);
    // PT30S at timescale 10000000, duration 10000000 → 3 segments
    expect(tracks[0].segments).toEqual([
      "https://contoso.sharepoint.com/path/to/seg-1.mp4",
      "https://contoso.sharepoint.com/path/to/seg-2.mp4",
      "https://contoso.sharepoint.com/path/to/seg-3.mp4",
    ]);
    expect(tracks[0].initUrl).toBe("https://contoso.sharepoint.com/path/to/init.mp4");
    expect(tracks[0].encryption).toBeNull();
  });
});

describe("detectHardDrm", () => {
  it("detects Widevine UUID", () => {
    expect(detectHardDrm(readFixture("manifest-drm.xml"))).toBe(true);
  });
  it("returns false for SEA-only manifests", () => {
    expect(detectHardDrm(readFixture("manifest-sea.xml"))).toBe(false);
  });
  it("detects PlayReady and FairPlay UUIDs", () => {
    expect(
      detectHardDrm('<ContentProtection schemeIdUri="urn:uuid:9a04f079-9840-4286-ab92-e65be0885f95"/>')
    ).toBe(true);
    expect(
      detectHardDrm('<ContentProtection schemeIdUri="urn:uuid:94ce86fb-07ff-4f43-adb8-93d2fa968ca2"/>')
    ).toBe(true);
  });
});
