// Persistent browser session management for the headless capture flow.
// The profile lives in .auth/ (git-ignored) and is shared between the
// interactive `login` command and all download commands.
import { mkdirSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { chromium, type BrowserContext, type Page } from "playwright";

const projectDir = dirname(dirname(dirname(fileURLToPath(import.meta.url))));

export const AUTH_DIR = join(projectDir, "..", ".auth");

export interface BrowserSession {
  context: BrowserContext;
  page: Page;
}

/** Launch a persistent-context browser session (headless unless headed=true). */
export async function launchSession(headed: boolean): Promise<BrowserSession> {
  mkdirSync(AUTH_DIR, { recursive: true });
  const context = await chromium.launchPersistentContext(AUTH_DIR, {
    headless: !headed,
    viewport: null,
  });
  const page = context.pages()[0] || (await context.newPage());
  return { context, page };
}

const LOGIN_HOSTS = ["login.microsoftonline.com", "login.live.com"];

/** True when the browser is sitting on a Microsoft sign-in page (no session). */
export function looksLikeLoginRedirect(url: string): boolean {
  try {
    const host = new URL(url).hostname.toLowerCase();
    return LOGIN_HOSTS.some((h) => host === h || host.endsWith("." + h));
  } catch {
    return false;
  }
}
