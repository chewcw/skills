import { launchSession } from "../browser/session.js";
type AnyPage = any;

export class NoTranscriptButtonError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "NoTranscriptButtonError";
  }
}

const TRANSCRIPT_SELECTORS = [
  'button:has-text("Transcript")',
  'a:has-text("Transcript")',
  'button[aria-label*="transcript" i]',
  'a[href*="transcript" i]',
];

/** Wait up to timeoutMs for any transcript selector to become visible. Polls instead of returning immediately so slow-loading Outlook pages are handled. */
export async function findTranscriptButton(page: AnyPage, timeoutMs: number = 15000): Promise<boolean> {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    for (const s of TRANSCRIPT_SELECTORS) {
      try {
        const locator = page.locator(s).first();
        if (await locator.isVisible({ timeout: 1000 })) return true;
      } catch {
        // not visible yet — try next selector / next poll tick
      }
    }
    const remaining = deadline - Date.now();
    if (remaining <= 0) break;
    await new Promise((r) => setTimeout(r, Math.min(500, remaining)));
  }
  return false;
}

export async function clickTranscript(page: AnyPage, timeoutMs: number = 10000): Promise<void> {
  const selectors = [
    'button:has-text("Transcript")',
    'a:has-text("Transcript")',
  ];
  for (const s of selectors) {
    try {
      const locator = page.locator(s).first();
      await locator.waitFor({ state: "visible", timeout: timeoutMs });
      await locator.click({ timeout: 5000 });
      return;
    } catch {
      // try next selector
    }
  }
  throw new NoTranscriptButtonError("No transcript button found — meeting may not be recorded");
}

export const WATCH_SELECTORS = [
  '[data-tid="recap-open-in-stream-button"]',
  'button[aria-label="Watch in browser"]',
  'button:has-text("Watch in browser")',
  'a:has-text("Watch in browser")', 'a[href*="stream.aspx"]', 'xpath=//button[@data-tid="recap-open-in-stream-button"]', 'xpath=//button[@aria-label="Watch in browser"]', 'xpath=//button[.//span[contains(text(),"Watch in browser")]]', 'xpath=/html/body/div[1]/div/div/div/div/div[6]/div/div[4]/div/div[1]/div[1]/div/div[2]/div[2]/button'
];
export async function findWatchInBrowserButton(page: AnyPage): Promise<string | null> {
  for (const s of WATCH_SELECTORS) {
    try {
      const locator = page.locator(s).first();
      if (await locator.count() === 0) continue;
      const href = await locator.getAttribute("href");
      if (href) return href;
    } catch {
      // ignore
    }
  }
  return null;
}
export async function waitForWatchButton(page: AnyPage, timeoutMs: number): Promise<any | null> {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    for (const s of WATCH_SELECTORS) {
      try {
        const locator = page.locator(s).first();
        if (await locator.isVisible({ timeout: 1000 })) return locator;
      } catch {
        // not visible yet
      }
    }
    await new Promise((r) => setTimeout(r, 500));
  }
  return null;
}
export async function clickWatchAndGetUrl(page: AnyPage, context: AnyPage, timeoutMs: number): Promise<string | null> {
  const locator = await waitForWatchButton(page, timeoutMs);
  if (!locator) return null;
  const href = await locator.getAttribute("href").catch(() => null);
  if (href) return href;
  const tag = await locator.evaluate((el: any) => el.tagName.toLowerCase()).catch(() => "");
  if (tag === "a" && href) return href;
  const beforeUrl = page.url();
  const pagesBefore = context.pages().length;
  await locator.scrollIntoViewIfNeeded({ timeout: 5000 }).catch(() => {});
  let popup: AnyPage | null = null;
  try {
    const clickAttempt = async () => {
      try {
        await locator.click({ timeout: 8000, force: true });
      } catch {
        await locator.evaluate((el: any) => el.click()).catch(() => {});
      }
    };
    const results = await Promise.all([context.waitForEvent("page", { timeout: 15000 }).catch(() => null), clickAttempt().then(() => null)]);
    popup = results[0] as AnyPage | null;
  } catch {
    popup = null;
  }
  let target: AnyPage = popup || page;
  await target.waitForLoadState("domcontentloaded", { timeout: 20000 }).catch(() => {});
  const deadline = Date.now() + 30000;
  while (Date.now() < deadline) {
    try {
      const u = target.url();
      if (u.includes("stream.aspx") && !u.includes("login.microsoftonline")) return u;
      for (const p of context.pages()) {
        try {
          const pu = p.url();
          if (pu.includes("stream.aspx") && !pu.includes("login.microsoftonline")) {
            target = p;
            return pu;
          }
        } catch {
          // ignore
        }
      }
    } catch {
      // ignore
    }
    await new Promise((r) => setTimeout(r, 1000));
    try {
      await target.waitForLoadState("domcontentloaded", { timeout: 5000 }).catch(() => {});
    } catch {
      // ignore
    }
  }
  const address = target.url();
  if (address && address !== "about:blank" && address !== beforeUrl) return address;
  if (address && address !== "about:blank") return address;
  return null;
}

export const VIEW_RECAP_SELECTORS = ['button:has-text("View recap")', '[data-tid="recap-view-button"]', 'xpath=//button[contains(.,"View recap")]'];
export async function findWatchPage(context: AnyPage, timeoutMs: number = 20000): Promise<AnyPage | null> {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    for (const p of context.pages()) {
      try {
        const url = p.url();
        if (url.includes("teams.cloud.microsoft") || url.includes("teams.microsoft.com")) {
          const loc = p.locator('[data-tid="recap-open-in-stream-button"]').first();
          if (await loc.count() > 0) return p;
        }
        for (const s of WATCH_SELECTORS) {
          try {
            const loc = p.locator(s).first();
            if (await loc.count() > 0 && await loc.isVisible({ timeout: 500 }).catch(() => false)) return p;
          } catch {
            // continue
          }
        }
      } catch {
        // ignore
      }
    }
    await new Promise((r) => setTimeout(r, 500));
  }
  return null;
}
export async function clickViewRecapIfPresent(page: AnyPage, timeoutMs: number = 15000): Promise<boolean> {
  for (const s of VIEW_RECAP_SELECTORS) {
    try {
      const locator = page.locator(s).first();
      await locator.waitFor({ state: "visible", timeout: Math.min(5000, timeoutMs) });
      await locator.click({ timeout: 5000 });
      await page.waitForLoadState("domcontentloaded", { timeout: 15000 }).catch(() => {});
      await page.waitForTimeout(3000);
      return true;
    } catch {
      // try next selector
    }
  }
  return false;
}
export async function run(url: string, timeoutSec: number = 30, headed: boolean = false): Promise<string> {
  const { context, page } = await launchSession(headed);
  try {
    await page.goto(url, { waitUntil: "domcontentloaded", timeout: timeoutSec * 1000 });

    const hasTranscriptOnOutlook = await findTranscriptButton(page, 15000);
    await clickViewRecapIfPresent(page, 15000);
    const watchPage = await findWatchPage(context, 20000);
    const activePage = watchPage || page;
    if (!watchPage && !hasTranscriptOnOutlook) {
      if (!(await findTranscriptButton(activePage, timeoutSec * 1000))) {
        throw new NoTranscriptButtonError("No transcript button found — meeting may not be recorded");
      }
      await clickTranscript(activePage);
    }
    const remainingMs = Math.max(5000, timeoutSec * 1000 - 5000);

    let streamUrl: string | null = await clickWatchAndGetUrl(activePage, context, remainingMs);
    if (!streamUrl) {
      const deadline = Date.now() + 10000;
      while (Date.now() < deadline) {
        for (const p of context.pages()) {
          try {
            await p.waitForLoadState("domcontentloaded", { timeout: 500 });
            const urlFound = await findWatchInBrowserButton(p);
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
