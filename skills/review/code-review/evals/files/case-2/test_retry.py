from retry import CACHE, fetch, fetch_with_retry


def test_stale_cache_is_refetched():
    CACHE.clear()
    CACHE[("http://example.com", "v1")] = {"body": "cached", "stale": True}
    body = fetch("http://example.com", "v1")
    assert body == "fresh"


def test_fresh_cache_is_not_refetched():
    CACHE.clear()
    CACHE[("http://example.com", "v1")] = {"body": "cached", "stale": False}
    body = fetch("http://example.com", "v1")
    assert body == "cached"
