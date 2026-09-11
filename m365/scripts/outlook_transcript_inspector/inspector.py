import time
from pathlib import Path
from playwright.sync_api import sync_playwright

AUTH_DIR = Path(__file__).resolve().parent.parent / ".auth"

class NoTranscriptButtonError(Exception):
    pass

def find_transcript_button(page) -> bool:
    selectors = [
        'button:has-text("Transcript")',
        'a:has-text("Transcript")',
        'button[aria-label*="transcript" i]',
        'a[href*="transcript" i]',
    ]
    for s in selectors:
        try:
            element = page.query_selector(s)
            if element and element.is_visible():
                return True
        except Exception:
            continue
    return False

def click_transcript(page):
    selectors = [
        'button:has-text("Transcript")',
        'a:has-text("Transcript")',
    ]
    for s in selectors:
        element = page.query_selector(s)
        if element and element.is_visible():
            element.click()
            return
    raise NoTranscriptButtonError("No transcript button found — meeting may not be recorded")

def find_watch_in_browser_button(page) -> str:
    selectors = [
        'a:has-text("Watch in browser")',
        'button:has-text("Watch in browser")',
        'a[href*="stream.aspx"]',
    ]
    for s in selectors:
        element = page.query_selector(s)
        if element:
            href = element.get_attribute("href")
            if href:
                return href
    raise Exception("Watch in browser button or stream URL not found")

def run(url: str, timeout: int = 30) -> str:
    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(
            str(AUTH_DIR),
            headless=True,
            viewport=None,
        )
        try:
            page = context.pages()[0] if context.pages() else context.new_page()
            page.goto(url, wait_until="domcontentloaded", timeout=timeout * 1000)

            if not find_transcript_button(page):
                raise NoTranscriptButtonError("No transcript button found — meeting may not be recorded")

            click_transcript(page)

            stream_url = None
            deadline = time.time() + timeout
            while time.time() < deadline:
                for p in context.pages():
                    try:
                        p.wait_for_load_state("domcontentloaded", timeout=500)
                        url_found = find_watch_in_browser_button(p)
                        if url_found:
                            stream_url = url_found
                            break
                    except Exception:
                        continue
                if stream_url:
                    break
                time.sleep(0.5)

            if stream_url is None:
                raise Exception("Failed to capture SharePoint stream URL within timeout")

            if stream_url.startswith("/"):
                from urllib.parse import urljoin
                stream_url = urljoin(url, stream_url)
            return stream_url
        finally:
            context.close()
