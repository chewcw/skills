CACHE = {}


def fetch(url, version):
    """Return the cached payload for this version; it may be stale."""
    return CACHE.get((url, version))


def fetch_with_retry(url, tries=3):
    for attempt in range(tries):
        data = fetch(url, "v1")
        if data is not None and not data.get("stale", False):
            return data
        CACHE[(url, "v1")] = {"url": url, "version": "v1", "body": "fresh", "stale": False}
    raise TimeoutError(url)
