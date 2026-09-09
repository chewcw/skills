"""Task 5: segment fetcher tests (TDD)."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))


def test_fetch_with_retry_exists():
    from segment_fetcher import fetch_with_retry

    assert callable(fetch_with_retry)


def test_backoff_capped_at_30s():
    from segment_fetcher import compute_backoff

    assert compute_backoff(attempt=1, retry_after=None) <= 30
    assert compute_backoff(attempt=10, retry_after=None) == 30


def test_backoff_honors_retry_after():
    from segment_fetcher import compute_backoff

    assert compute_backoff(attempt=1, retry_after=7) == 7
    # Retry-After larger than the 30s cap is capped
    assert compute_backoff(attempt=1, retry_after=120) == 30


def test_max_attempts_constant():
    from segment_fetcher import MAX_ATTEMPTS

    assert MAX_ATTEMPTS == 6
