// Port of upstream content.js parseDashManifest + DRM detection.
// Browser DOMParser/querySelector/closest are replaced with @xmldom/xmldom and
// small tree-walk helpers; the parsing semantics are otherwise 1:1.
import { DOMParser } from "@xmldom/xmldom";

export interface DashEncryption {
  scheme: "aes-128-cbc";
  keyUri: string;
  iv: Uint8Array;
}

export interface DashTrack {
  type: "video" | "audio" | "muxed";
  mimeType: string;
  initUrl: string;
  segments: string[];
  encryption: DashEncryption | null;
}

// Hard CDM-required DRM schemes — bytes are only decryptable by the browser's
// DRM module during playback. Detected upstream via ContentProtection
// schemeIdUri UUIDs; the CLI reports and refuses rather than producing a
// broken file.
const HARD_DRM_SCHEMES = [
  "edef8ba9-79d6-4ace-a3c8-27dcd51d21ed", // Widevine
  "9a04f079-9840-4286-ab92-e65be0885f95", // PlayReady
  "94ce86fb-07ff-4f43-adb8-93d2fa968ca2", // FairPlay
];

export class DrmProtectedError extends Error {
  readonly isDrm = true;
  constructor() {
    super(
      "This video is DRM-protected. The bytes the CDN returns are AES-encrypted and can only be decrypted by the browser's built-in DRM module during playback. It cannot be downloaded by this tool, ffmpeg, yt-dlp, or any other client-side tool."
    );
    this.name = "DrmProtectedError";
  }
}

export function detectHardDrm(xmlText: string): boolean {
  const cpSchemes = [...xmlText.matchAll(/<ContentProtection\b[^>]*schemeIdUri="([^"]+)"/gi)].map(
    (m) => m[1].toLowerCase()
  );
  return cpSchemes.some((s) => HARD_DRM_SCHEMES.some((uuid) => s.includes(uuid)));
}

// --- xmldom tree helpers (querySelector has no xmldom equivalent) ---

type Elem = { nodeName: string; getAttribute: (n: string) => string; textContent: string; childNodes: any[]; parentNode: Elem | null };

function isElem(n: any): n is Elem {
  return n && n.nodeType === 1;
}

// xmldom childNodes is a NodeList-like object without Symbol.iterator —
// convert via numeric indexing.
function toArray(list: any): any[] {
  const out: any[] = [];
  if (!list) return out;
  if (Array.isArray(list)) return list;
  for (let i = 0; i < list.length; i++) out.push(list[i]);
  return out;
}

function childrenByName(el: Elem, name: string): Elem[] {
  return toArray(el.childNodes).filter((c) => isElem(c) && c.nodeName === name);
}

function descendants(el: Elem, name: string, out: Elem[] = []): Elem[] {
  for (const c of toArray(el.childNodes)) {
    if (!isElem(c)) continue;
    if (c.nodeName === name) out.push(c);
    descendants(c, name, out);
  }
  return out;
}

function firstDescendant(el: Elem, name: string): Elem | null {
  const found = descendants(el, name);
  return found.length > 0 ? found[0] : null;
}

function closest(el: Elem, name: string): Elem | null {
  let cur: Elem | null = el;
  while (cur) {
    if (cur.nodeName === name) return cur;
    cur = cur.parentNode;
  }
  return null;
}

function parseXml(xmlText: string): Elem {
  const doc = new DOMParser({
    errorHandler: { warning: () => {}, error: (m: string) => { throw new Error(m); }, fatalError: (m: string) => { throw new Error(m); } },
  }).parseFromString(xmlText, "application/xml");
  return doc.documentElement as unknown as Elem;
}

function hexToBytes(hex: string): Uint8Array {
  const out = new Uint8Array(hex.length / 2);
  for (let i = 0; i < out.length; i++) out[i] = parseInt(hex.substr(i * 2, 2), 16);
  return out;
}

export function parseDashManifest(xmlText: string, manifestUrl: string): DashTrack[] {
  if (detectHardDrm(xmlText)) {
    throw new DrmProtectedError();
  }
  const root = parseXml(xmlText);
  // Honor a top-level <BaseURL> if the manifest provides one. Microsoft
  // returns an absolute BaseURL on the same origin as the page
  // (sharepoint.com/_api_cached/...), keeping segment fetches same-origin.
  const baseUrlEl = firstDescendant(root, "BaseURL");
  const manifestDerivedBase = manifestUrl.split("?")[0].replace(/\/[^/]*$/, "/");
  const baseUrl = (baseUrlEl && baseUrlEl.textContent.trim()) || manifestDerivedBase;

  function toAbsolute(url: string): string {
    if (!url) return "";
    if (/^https:\/\//.test(url)) return url;
    if (/^[a-z][a-z0-9+\-.]*:/i.test(url)) throw new Error("Unsafe URL scheme in manifest: " + url);
    return new URL(url, baseUrl).href;
  }

  function expandTemplate(tpl: string, repId: string, bandwidth: string, number: number, time: number): string {
    return tpl
      .replace(/\$RepresentationID\$/g, repId)
      .replace(/\$Bandwidth\$/g, bandwidth)
      .replace(/\$Number%0(\d+)d\$/g, (_: string, w: string) => String(number).padStart(parseInt(w, 10), "0"))
      .replace(/\$Number\$/g, String(number))
      .replace(/\$Time\$/g, String(time));
  }

  const rootChildren = childrenByName(root, "Period");
  const adaptationSets: Elem[] = [];
  for (const period of rootChildren) adaptationSets.push(...childrenByName(period, "AdaptationSet"));
  const isMuxed = adaptationSets.length === 1;
  const tracks: DashTrack[] = [];

  for (const as of adaptationSets) {
    let type = as.getAttribute("contentType") || "";
    if (!type) {
      const mime = as.getAttribute("mimeType") || "";
      type = mime.startsWith("video") ? "video" : mime.startsWith("audio") ? "audio" : "";
    }
    if (isMuxed) type = "muxed";

    const reps = childrenByName(as, "Representation").sort(
      (a, b) => parseInt(b.getAttribute("bandwidth") || "0", 10) - parseInt(a.getAttribute("bandwidth") || "0", 10)
    );
    const rep = reps[0];
    if (!rep) continue;
    const repId = rep.getAttribute("id") || "";
    const bandwidth = rep.getAttribute("bandwidth") || "";
    const mimeType = rep.getAttribute("mimeType") || as.getAttribute("mimeType") || "";
    const segTpl =
      childrenByName(rep, "SegmentTemplate")[0] || childrenByName(as, "SegmentTemplate")[0];
    if (!segTpl) continue;
    const startNumber = parseInt(segTpl.getAttribute("startNumber") || "1", 10);
    const initTpl = segTpl.getAttribute("initialization") || "";
    const mediaTpl = segTpl.getAttribute("media") || "";
    const initUrl = toAbsolute(expandTemplate(initTpl, repId, bandwidth, startNumber, 0));
    const segments: string[] = [];
    const timeline = childrenByName(segTpl, "SegmentTimeline")[0];
    if (timeline) {
      let t = 0;
      let segNum = startNumber;
      for (const s of childrenByName(timeline, "S")) {
        const sT = s.getAttribute("t");
        if (sT !== null && sT !== "") t = parseInt(sT, 10);
        const d = parseInt(s.getAttribute("d") || "0", 10);
        const r = parseInt(s.getAttribute("r") || "0", 10);
        for (let i = 0; i <= r; i++) {
          segments.push(toAbsolute(expandTemplate(mediaTpl, repId, bandwidth, segNum, t)));
          t += d;
          segNum++;
        }
      }
    } else {
      const duration = parseInt(segTpl.getAttribute("duration") || "0", 10);
      const timescale = parseInt(segTpl.getAttribute("timescale") || "1", 10);
      const period = closest(as, "Period");
      const periodDur = period
        ? (() => {
            const m = (period.getAttribute("duration") || "").match(/PT(?:(\d+)H)?(?:(\d+)M)?(?:([\d.]+)S)?/);
            return m ? parseInt(m[1] || "0") * 3600 + parseInt(m[2] || "0") * 60 + parseFloat(m[3] || "0") : 0;
          })()
        : 0;
      if (duration > 0 && periodDur > 0) {
        const count = Math.ceil(periodDur / (duration / timescale));
        for (let i = 0; i < count; i++) {
          segments.push(toAbsolute(expandTemplate(mediaTpl, repId, bandwidth, startNumber + i, i * duration)));
        }
      }
    }
    // Extract DASH-SEA AES-128-CBC encryption info per AdaptationSet.
    // SEA (urn:mpeg:dash:sea:2012) declares per-CryptoPeriod AES keys
    // delivered via plain HTTPS — client-decryptable, unlike hard DRM above.
    let encryption: DashEncryption | null = null;
    const seaCp = descendants(as, "ContentProtection").find(
      (cp) => cp.getAttribute("schemeIdUri") === "urn:mpeg:dash:sea:2012"
    );
    if (seaCp) {
      const segEnc = firstDescendant(seaCp, "SegmentEncryption");
      const scheme = segEnc ? segEnc.getAttribute("schemeIdUri") : "";
      const period = firstDescendant(seaCp, "CryptoPeriod");
      const keyUri = period ? period.getAttribute("keyUriTemplate") : null;
      const ivAttr = period ? period.getAttribute("IV") || "" : "";
      if (/aes128-cbc/i.test(scheme) && keyUri && ivAttr) {
        encryption = {
          scheme: "aes-128-cbc",
          keyUri,
          iv: hexToBytes(ivAttr.replace(/^0x/i, "")),
        };
      }
    }
    tracks.push({ type: type as DashTrack["type"], mimeType, initUrl, segments, encryption });
  }
  return tracks;
}
