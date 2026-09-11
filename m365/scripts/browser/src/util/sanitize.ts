// Port of upstream filename rules (content.js).
// - sanitizeBaseName: transcript modal default name — replace [^a-z0-9\s] with
//   "_", then lowercase. (Upstream: proceedWithDownload.)
// - sanitizeFilename: video download name — replace [^a-z0-9\s_-] with "_",
//   case preserved. (Upstream: triggerBrowserVideoDownload.)
export function sanitizeBaseName(name: string): string {
  return name.replace(/[^a-z0-9\s]/gi, "_").toLowerCase();
}

export function sanitizeFilename(name: string): string {
  return name.replace(/[^a-z0-9\s_-]/gi, "_");
}

/** Strip literal backslash escapes that sometimes appear when URLs are
    copy-pasted through shells (e.g. \? \= \& \%). */
export function sanitizeUrl(url: string): string {
  return url
    .replace(/\\\?/g, "?")
    .replace(/\\=/g, "=")
    .replace(/\\&/g, "&")
    .replace(/\\%/g, "%")
    .replace(/\\\\/g, "\\");
}
