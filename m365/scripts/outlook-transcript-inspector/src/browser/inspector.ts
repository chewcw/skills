import { Page, BrowserContext, chromium } from "playwright";
import { mkdirSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const AUTH_DIR_PATH = join(dirname(dirname(dirname(dirname(fileURLToPath(import.meta.url))))), ".auth");

async function launchSharedSession(headed = false): Promise<{ context: BrowserContext; page: Page }> {
  mkdirSync(AUTH_DIR_PATH, { recursive: true });
  const context = await chromium.launchPersistentContext(AUTH_DIR_PATH, {
    headless: !headed,
    viewport: null,
  } as any);
  const page = context.pages()[0] || await context.newPage();
  return { context, page };
}

export class NoTranscriptButtonError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "NoTranscriptButtonError";
  }
}

export function findTranscriptButton(page: Page): boolean {
  const selectors = [
    'button:has-text("Transcript")',
    'a:has-text("Transcript")',
    'button[aria-label*="transcript" i]',
    'a[href*="transcript" i]',
  ];
  for (const s of selectors) {
    try {
      const element = page.querySelector(s);
      if (element && element.isVisible()) return true;
    } catch {
      // ignore
    }
  }
  return false;
}

export function clickTranscript(page: Page): void {
  const selectors = [
    'button:has-text("Transcript")',
    'a:has-text("Transcript")',
  ];
  for (const s of selectors) {
    const element = page.querySelector(s);
    if (element && element.isVisible()) {
      element.click();
      return;
    }
  }
  throw new NoTranscriptButtonError("No transcript button found — meeting may not be recorded");
}

export function findWatchInBrowserButton(page: Page): string | null {
  const selectors = [
    'a:has-text("Watch in browser")',
    'button:has-text("Watch in browser")',
    'a[href*="stream.aspx"]',
  ];
  for (const s of selectors) {
    const element = page.querySelector(s);
    if (element) {
      const href = element.getAttribute("href");
      if (href) return href;
    }
  }
  return null;
}

export async function run(url: string, timeoutSec: number = 30, headed: boolean = false): Promise<string> {
  const { context, page } = await launchSharedSession(headed);
  try {
    await page.goto(url, { waitUntil: "domcontentloaded", timeout: timeoutSec * 1000 });

    if (!findTranscriptButton(page)) {
      throw new NoTranscriptButtonError("No transcript button found — meeting may not be recorded");
    }

    clickTranscript(page);

    let streamUrl: string | null = null;
    const deadline = Date.now() + timeoutSec * 1000;
    while (Date.now() < deadline) {
      for (const p of context.pages()) {
        try {
          await p.waitForLoadState("domcontentloaded", { timeout: 500 });
          const urlFound = findWatchInBrowserButton(p);
          if (urlFound) {
            streamUrl = urlFound;
            break;
          }
        } catch {
          // ignore
        }
      }
      if (streamUrl) break;
      await new Promise((r) => setTimeout(r, 500));
    }

    if (!streamUrl) {
      throw new Error("Failed to capture SharePoint stream URL within timeout");
    }

    if (streamUrl.startsWith("/")) {
      const u = new URL(url);
      streamUrl = u.origin + streamUrl;
    }
    return streamUrl;
  } finally {
    await context.close();
  }
}
