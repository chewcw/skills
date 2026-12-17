CACHE = {}


def get(url, version):
    return CACHE.get((url, version))


def fetch(url, version):
    entry = get(url, version)
    if entry and not entry.get("stale", False):
        return entry["body"]
    body = "fresh"
    CACHE[(url, version)] = {"body": body, "stale": False}
    return body


def fetch_with_retry(url, tries=3):
    for attempt in range(tries):
        try:
            return fetch(url, "v1")
        except Exception:
            if attempt == tries - 1:
                raise TimeoutError(url)
    raise TimeoutError(url)

