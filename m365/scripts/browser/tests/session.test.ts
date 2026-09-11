import { describe, expect, it } from "vitest";
import { AUTH_DIR, looksLikeLoginRedirect } from "../src/browser/session.js";

describe("looksLikeLoginRedirect", () => {
  it("detects Microsoft login hosts", () => {
    expect(looksLikeLoginRedirect("https://login.microsoftonline.com/common/oauth2/")).toBe(true);
    expect(looksLikeLoginRedirect("https://login.live.com/ppsecure/post.srf")).toBe(true);
  });
  it("accepts content hosts", () => {
    expect(looksLikeLoginRedirect("https://contoso.sharepoint.com/personal/x/_layouts/15/stream.aspx")).toBe(false);
    expect(looksLikeLoginRedirect("https://teams.microsoft.com/v2/")).toBe(false);
    expect(looksLikeLoginRedirect("https://teams.cloud.microsoft/recap")).toBe(false);
  });
  it("does not match subdomain lookalikes partially", () => {
    // not a login host at all
    expect(looksLikeLoginRedirect("https://evil.example.com/login.microsoftonline.com")).toBe(false);
  });
});

describe("AUTH_DIR", () => {
  it("resolves to .auth under the project dir", () => {
    expect(AUTH_DIR.endsWith(".auth")).toBe(true);
  });
});
