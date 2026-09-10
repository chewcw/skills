import { afterEach, describe, expect, it, vi } from "vitest";
import { EXIT, clearProgress, progress, result } from "../src/util/output.js";

afterEach(() => {
  vi.restoreAllMocks();
  clearProgress();
});

describe("output helpers", () => {
  it("exit codes match the spec", () => {
    expect(EXIT).toEqual({ OK: 0, AUTH: 1, ARGS: 2, CAPTURE: 3, DRM: 4, DOWNLOAD: 5 });
  });

  it("progress writes to stderr with carriage return", () => {
    const err = vi.spyOn(process.stderr, "write").mockImplementation(() => true);
    progress("Downloading segments... (42/210)");
    expect(err).toHaveBeenCalled();
    const arg = String(err.mock.calls[0][0]);
    expect(arg.startsWith("\r")).toBe(true);
    expect(arg).toContain("(42/210)");
  });

  it("result writes line + newline to stdout", () => {
    const out = vi.spyOn(process.stdout, "write").mockImplementation(() => true);
    result("/abs/path/file.mp4");
    expect(out).toHaveBeenCalledWith("/abs/path/file.mp4\n");
  });

  it("result clears pending progress first", () => {
    const err = vi.spyOn(process.stderr, "write").mockImplementation(() => true);
    const out = vi.spyOn(process.stdout, "write").mockImplementation(() => true);
    progress("working");
    result("done.txt");
    // Second stderr write is the clear sequence (spaces + \r)
    expect(err.mock.calls.length).toBeGreaterThanOrEqual(2);
  });
});
