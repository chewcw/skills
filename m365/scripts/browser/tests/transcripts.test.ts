import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import { convertJSONToGrouped, convertJSONToVTT } from "../src/download/transcripts.js";

const here = dirname(fileURLToPath(import.meta.url));
const fixture = readFileSync(join(here, "fixtures", "transcript.json"), "utf8");

describe("convertJSONToVTT", () => {
  it("produces WEBVTT with speaker tags and timestamps", () => {
    const vtt = convertJSONToVTT(fixture);
    expect(vtt.startsWith("WEBVTT\n\n")).toBe(true);
    expect(vtt).toContain("1\n00:00:00.000 --> 00:00:02.500\n<v Adele>Hello world\n\n");
    expect(vtt).toContain("3\n00:00:05.200 --> 00:00:08.000\n<v Megan>Hi Adele\n\n");
  });
  it("falls back to index+1 when id missing, Unknown speaker, empty text", () => {
    const vtt = convertJSONToVTT(
      JSON.stringify({
        entries: [{ startOffset: "00:00:01", endOffset: "00:00:02", text: "" }],
      })
    );
    expect(vtt).toContain("1\n00:00:01.000 --> 00:00:02.000\n<v Unknown>\n\n");
  });
  it("handles empty entries", () => {
    expect(convertJSONToVTT(JSON.stringify({ entries: [] }))).toBe("WEBVTT\n\n");
  });
});

describe("convertJSONToGrouped", () => {
  it("collapses consecutive same-speaker entries into blocks", () => {
    const grouped = convertJSONToGrouped(fixture);
    expect(grouped).toBe("Adele: Hello world Second line\n\nMegan: Hi Adele");
  });
  it("uses Unknown for missing speakers", () => {
    const grouped = convertJSONToGrouped(
      JSON.stringify({ entries: [{ startOffset: "00:00:01", endOffset: "00:00:02", text: "hey" }] })
    );
    expect(grouped).toBe("Unknown: hey");
  });
});
