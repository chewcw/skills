from retry import CACHE, fetch_with_retry


def test_stale_cache_is_refetched():
    CACHE[("u", "v1")] = {"url": "u", "version": "v1", "body": "old", "stale": True}
    assert fetch_with_retry("u")["body"] == "fresh"


def test_fresh_cache_is_not_refetched():
    CACHE[("u", "v1")] = {"url": "u", "version": "v1", "body": "cached", "stale": False}
    assert fetch_with_retry("u")["body"] == "cached"
