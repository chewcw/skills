"""Segment fetcher with retry + auth token replay.

Port of fetchWithRetry from the browser extension's content.js:
- GET a segment URL with replayed auth headers (x-spopactoken / bearer)
- Retry 429/503 honoring Retry-After, else exponential backoff capped at 30s
- Max 6 attempts
- Abort support via threading.Event (equivalent of the extension's signal)
"""
import threading
import time
import urllib.error
import urllib.request

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

MAX_ATTEMPTS = 6
BACKOFF_CAP_SECONDS = 30


def decrypt_segment(buf, crypto_key, iv_bytes):
    """Decrypt an AES-128-CBC encrypted segment (crypto.subtle.decrypt port).

    Returns raw decrypted bytes; padding removal is left to the caller since
    SharePoint segments may be padded or padding-stripped upstream.
    """
    cipher = Cipher(algorithms.AES(crypto_key), modes.CBC(iv_bytes))
    decryptor = cipher.decryptor()
    return decryptor.update(buf) + decryptor.finalize()


def compute_backoff(attempt, retry_after=None):
    """Seconds to wait after `attempt` failed.

    Honors Retry-After (capped), else exponential backoff (1, 2, 4, ... capped).
    """
    if retry_after is not None:
        try:
            return min(float(retry_after), BACKOFF_CAP_SECONDS)
        except (TypeError, ValueError):
            pass
    return min(float(2 ** max(0, attempt - 1)), BACKOFF_CAP_SECONDS)


def fetch_with_retry(url, headers=None, abort_event=None, max_attempts=MAX_ATTEMPTS, timeout=30):
    """GET url, retrying 429/503 per the concurrency/retry budget.

    headers: dict of extra headers (e.g. {"x-spopactoken": "..."} replayed
    from the browser session capture).
    abort_event: threading.Event; when set, aborts with InterruptedError.

    Returns (body_bytes, status) on success; raises RuntimeError after
    exhausting attempts on a retryable status, or urllib.error.HTTPError for
    other non-retryable HTTP errors.
    """
    attempt = 0
    while attempt < max_attempts:
        if abort_event is not None and abort_event.is_set():
            raise InterruptedError("Fetch aborted")
        attempt += 1
        req = urllib.request.Request(url, headers=headers or {})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read(), resp.status
        except urllib.error.HTTPError as e:
            if e.code in (429, 503) and attempt < max_attempts:
                retry_after = e.headers.get("Retry-After") if e.headers else None
                time.sleep(compute_backoff(attempt, retry_after))
                continue
            raise
        except urllib.error.URLError:
            if attempt < max_attempts:
                time.sleep(compute_backoff(attempt))
                continue
            raise

    raise RuntimeError(f"Failed to fetch {url} after {max_attempts} attempts")


def fetch_segments_concurrent(urls, headers=None, concurrency=4, abort_event=None):
    """Fetch many segment URLs with a bounded worker pool.

    Default 4 in-flight, max 16 (per the concurrency budget).
    Returns list of (index, body_bytes) preserving input order.
    """
    concurrency = max(1, min(int(concurrency), 16))
    results = [None] * len(urls)
    lock = threading.Lock()
    next_idx = [0]
    errors = []

    def worker():
        while True:
            with lock:
                if errors or (abort_event is not None and abort_event.is_set()):
                    return
                if next_idx[0] >= len(urls):
                    return
                idx = next_idx[0]
                next_idx[0] += 1
            try:
                body, _ = fetch_with_retry(urls[idx], headers=headers, abort_event=abort_event)
                results[idx] = body
            except (Exception, InterruptedError) as e:  # noqa: BLE001
                with lock:
                    errors.append((idx, e))
                return

    threads = [threading.Thread(target=worker, daemon=True) for _ in range(concurrency)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    if errors:
        idx, e = errors[0]
        raise RuntimeError(f"Segment fetch failed at index {idx}: {e}") from e
    return results
