from playwright.sync_api import sync_playwright

class NoTranscriptButtonError(Exception):
    pass

def run(url: str, timeout: int = 30) -> str:
    raise NotImplementedError("Implemented in Task 3")
