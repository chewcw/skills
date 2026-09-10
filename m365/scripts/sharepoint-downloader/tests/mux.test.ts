import { describe, expect, it } from "vitest";
import { muxTracks } from "../src/download/mux.js";

// Minimal box builders for constructing fake fMP4 input.
function u32(n: number): Uint8Array {
  return new Uint8Array([(n >>> 24) & 0xff, (n >>> 16) & 0xff, (n >>> 8) & 0xff, n & 0xff]);
}
function box(type: string, ...contents: Uint8Array[]): Uint8Array {
  const len = contents.reduce((s, c) => s + c.length, 0);
  const out = new Uint8Array(8 + len);
  out.set(u32(out.length), 0);
  for (let i = 0; i < 4; i++) out[4 + i] = type.charCodeAt(i);
  let off = 8;
  for (const c of contents) {
    out.set(c, off);
    off += c.length;
  }
  return out;
}
function concat(...arrs: Uint8Array[]): Uint8Array {
  const out = new Uint8Array(arrs.reduce((s, a) => s + a.length, 0));
  let o = 0;
  for (const a of arrs) {
    out.set(a, o);
    o += a.length;
  }
  return out;
}
const fourcc = (s: string) => Uint8Array.from([...s].map((c) => c.charCodeAt(0)));
const zeros = (n: number) => new Uint8Array(n);

// A minimal-but-valid fMP4 stream: ftyp + moov(mvhd+trak(tkhd+mdia(mdhd+hdlr
// (vide)+minf(vmhd+dinf+stbl(stsd+stts+stsc+stsz+stco))))+mvex(trex)) +
// moof(traf(tfhd+trun)) + mdat. Only box structure/timescales matter for the
// muxer; sample entries are zero-filled.
const asArrayBuffer = (u: Uint8Array): ArrayBuffer =>
  u.buffer.slice(u.byteOffset, u.byteOffset + u.byteLength) as ArrayBuffer;

function fakeStream(opts: { hdlr: string; trackId: number; numFrags: number; samplesPerFrag: number; timescale: number; fragDur: number }) {
  const mvhd = box("mvhd", concat(new Uint8Array([0]), zeros(3), u32(0), u32(0), u32(opts.timescale), u32(0), u32(0x00010000), zeros(8), u32(0x00010000), zeros(40), u32(2)));
  const tkhd = box("tkhd", concat(new Uint8Array([0]), zeros(3), u32(0), u32(0), u32(opts.trackId), zeros(56)));
  const mdhd = box("mdhd", concat(new Uint8Array([0]), zeros(3), u32(0), u32(0), u32(opts.timescale), u32(0), zeros(2), zeros(2)));
  const hdlr = box("hdlr", concat(u32(0), fourcc(opts.hdlr), zeros(12), fourcc("hand")));
  const stsd = box("stsd", concat(u32(0), zeros(4), u32(1)));
  const stbl = box("stbl", stsd, box("stts", zeros(4)), box("stsc", zeros(4)), box("stsz", zeros(4)), box("stco", zeros(4)));
  const xmhd = opts.hdlr === "vide" ? box("vmhd", zeros(8)) : box("smhd", zeros(4));
  const dinf = box("dinf", box("dref", concat(u32(0), u32(1))));
  const trak = box("trak", tkhd, box("mdia", mdhd, hdlr, box("minf", xmhd, dinf, stbl)));
  const trex = box("trex", concat(u32(0), u32(opts.trackId), u32(1), u32(0), u32(0), u32(0)));
  const moov = box("moov", mvhd, trak, box("mvex", trex));
  const frags: Uint8Array[] = [];
  for (let f = 0; f < opts.numFrags; f++) {
    // trun with 1 sample: flags 0x000201 (dataOffset present + duration+size per sample)
    const trun = box("trun", concat(u32(0x00020101), u32(opts.samplesPerFrag), u32(8), u32(opts.fragDur), u32(opts.fragDur), u32(0x02000000)));
    const tfhd = box("tfhd", concat(u32(0x020000), u32(opts.trackId)));
    const traf = box("traf", tfhd, trun);
    const moof = box("moof", box("mfhd", u32(f + 1)), traf);
    const mdat = box("mdat", zeros(opts.samplesPerFrag * opts.fragDur));
    frags.push(concat(moof, mdat));
  }
  const ftyp = box("ftyp", fourcc("isom"), u32(512), fourcc("isom"), fourcc("iso2"));
  return concat(ftyp, moov, ...frags);
}

describe("muxTracks", () => {
  it("rejects when video buffer has no moov", async () => {
    const garbage = new TextEncoder().encode("not an mp4").buffer;
    await expect(muxTracks([garbage], [garbage])).rejects.toThrow(/No moov/);
  });

  it("muxes two fake fMP4 streams into flat ftyp+moov+mdat", async () => {
    const video = fakeStream({ hdlr: "vide", trackId: 1, numFrags: 2, samplesPerFrag: 1, timescale: 1000, fragDur: 100 });
    const audio = fakeStream({ hdlr: "soun", trackId: 1, numFrags: 2, samplesPerFrag: 1, timescale: 8000, fragDur: 800 });
    const out = await muxTracks([asArrayBuffer(video)], [asArrayBuffer(audio)]);
    // Output box type sequence must be ftyp → moov → mdat
    const type = (off: number) => String.fromCharCode(out[off + 4], out[off + 5], out[off + 6], out[off + 7]);
    const ftypLen = (out[0] << 24) | (out[1] << 16) | (out[2] << 8) | out[3];
    const moovOff = ftypLen;
    const moovLen = (out[moovOff] << 24) | (out[moovOff + 1] << 16) | (out[moovOff + 2] << 8) | out[moovOff + 3];
    expect(type(0)).toBe("ftyp");
    expect(type(ftypLen)).toBe("moov");
    expect(type(ftypLen + moovLen)).toBe("mdat");
    // Total length must equal the declared sizes
    const mdatLen =
      (out[ftypLen + moovLen] << 24) |
      (out[ftypLen + moovLen + 1] << 16) |
      (out[ftypLen + moovLen + 2] << 8) |
      out[ftypLen + moovLen + 3];
    expect(ftypLen + moovLen + mdatLen).toBe(out.length);
  });

  it("reports progress messages", async () => {
    const video = fakeStream({ hdlr: "vide", trackId: 1, numFrags: 1, samplesPerFrag: 1, timescale: 1000, fragDur: 100 });
    const audio = fakeStream({ hdlr: "soun", trackId: 1, numFrags: 1, samplesPerFrag: 1, timescale: 8000, fragDur: 800 });
    const texts: string[] = [];
    await muxTracks([asArrayBuffer(video)], [asArrayBuffer(audio)], (_d, _t, text) => texts.push(text));
    expect(texts).toContain("Muxing tracks...");
    expect(texts).toContain("Building MP4...");
  });
});
