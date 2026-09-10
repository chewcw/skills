// CLI output helpers: progress → stderr, results → stdout, exit codes.
export const EXIT = {
  OK: 0,
  AUTH: 1,
  ARGS: 2,
  CAPTURE: 3,
  DRM: 4,
  DOWNLOAD: 5,
} as const;

let lastProgressLen = 0;

/** Progress line to stderr — carriage-return overwrite for in-place updates. */
export function progress(text: string): void {
  // Trim to terminal-ish width so overwrite stays clean
  const cols = process.stderr.columns || 100;
  const line = text.length > cols - 1 ? text.slice(0, cols - 2) : text;
  process.stderr.write("\r" + line + " ".repeat(Math.max(0, lastProgressLen - line.length)));
  lastProgressLen = line.length;
}

/** Clear the in-place progress line (call before printing a final result). */
export function clearProgress(): void {
  if (lastProgressLen > 0) {
    process.stderr.write("\r" + " ".repeat(lastProgressLen) + "\r");
    lastProgressLen = 0;
  }
}

/** Final result line to stdout (pipe-friendly). */
export function result(line: string): void {
  clearProgress();
  process.stdout.write(line + "\n");
}

/** Print an error to stderr and exit with the given code. */
export function fail(code: keyof typeof EXIT, message: string): never {
  clearProgress();
  process.stderr.write(`ERROR: ${message}\n`);
  process.exit(EXIT[code]);
}
