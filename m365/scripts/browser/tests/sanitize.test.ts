import { describe, expect, it } from "vitest";
import { sanitizeBaseName, sanitizeFilename } from "../src/util/sanitize.js";

describe("sanitizeBaseName", () => {
  it("replaces non-alphanumerics with underscore and lowercases", () => {
    // Upstream rule: name.replace(/[^a-z0-9\s]/gi, "_") then .toLowerCase()
    // (\s keeps spaces)
    expect(sanitizeBaseName("Weekly Sync: Q3 (Recap)")).toBe("weekly sync_ q3 _recap_");
  });
  it("keeps whitespace, lowercases, no trim", () => {
    expect(sanitizeBaseName("  My Meeting  ")).toBe("  my meeting  ");
  });
});

describe("sanitizeFilename", () => {
  it("keeps dashes and case, replaces other specials", () => {
    // dash and space are in the allowed class [^a-z0-9\s_-]
    expect(sanitizeFilename("My-Recording 1")).toBe("My-Recording 1");
    expect(sanitizeFilename("Q3 All-Hands (final)")).toBe("Q3 All-Hands _final_");
    expect(sanitizeFilename("a/b\\c:d")).toBe("a_b_c_d");
  });
});
