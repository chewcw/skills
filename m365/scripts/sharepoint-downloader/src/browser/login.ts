// Interactive login: opens a headed browser, waits for the user to complete
// M365 sign-in, persists the session profile to .auth/.
import { progress, clearProgress, fail } from "../util/output.js";
import { launchSession, looksLikeLoginRedirect } from "./session.js";

const LOGIN_URL = "https://login.microsoftonline.com/";
const POLL_MS = 500;
const TIMEOUT_MS = 5 * 60 * 1000;

// Governance / intermediate redirect hosts that should NOT count as signed-in.
const BLOCKED_HOSTS = ["tokenprovider.", "identitygovernance.azure.com"];

function isBlockedHost(url: string): boolean {
  try {
    const host = new URL(url).hostname.toLowerCase();
    return BLOCKED_HOSTS.some((b) => host.includes(b));
  } catch {
    return false;
  }
}

async function hasValidM365Cookies(context: any): Promise<boolean> {
  try {
    const cookies = await context.cookies();
    return cookies.some(
      (c: any) =>
        (c.name === "ESTSAUTH" || c.name === "ESTSAUTHPERSISTENT") &&
        c.domain && c.domain.includes("microsoftonline.com")
    );
  } catch {
    return false;
  }
}

export async function runLogin(): Promise<void> {
  const { context, page } = await launchSession(true);
  try {
    await page.goto(LOGIN_URL, { waitUntil: "domcontentloaded" });
    console.error(
      "A browser window is open — sign in to your Microsoft 365 account.\n" +
        "This CLI exits automatically once sign-in completes."
    );
    const start = Date.now();
    for (;;) {
      const url = page.url();
      if (!looksLikeLoginRedirect(url)) {
        // Reject intermediate/governance redirects that aren't real sign-ins.
        // Governance / terms redirect: don't close — user needs the open
        // browser window to interact (accept terms, consent, etc.).
        if (isBlockedHost(url)) {
          clearProgress();
          console.error(
            "NOTE: Reached a terms/governance page (" + url + ").\n" +
              "Please complete any prompts / accept terms in the open browser window.\n" +
              "The CLI will continue polling for a valid M365 session..."
          );
          progress("Waiting for terms/consent to complete...");
          await new Promise((r) => setTimeout(r, POLL_MS));
          continue; // keep browser open, keep polling
        }
        // Verify real M365 auth cookies are present before saving session.
        const cookiesValid = await hasValidM365Cookies(context);
        if (!cookiesValid) {
          // No session cookies yet but not on a blocked governance page.
          // Keep browser open and continue polling — user may still complete sign-in.
          progress("Waiting for M365 session cookies...");
          await new Promise((r) => setTimeout(r, POLL_MS));
          continue;
        }
        clearProgress();
        console.error(`Session saved to .auth/ (signed in as ${url})`);
        await context.close();
        return;
      }
      if (Date.now() - start > TIMEOUT_MS) {
        await context.close();
        fail("AUTH", "Timed out waiting for sign-in to complete (5 minutes).");
      }
      progress("Waiting for sign-in to complete...");
      await new Promise((r) => setTimeout(r, POLL_MS));
    }
  } catch (e: any) {
    await context.close().catch(() => {});
    fail("AUTH", `Login failed: ${e?.message || e}`);
  }
}
