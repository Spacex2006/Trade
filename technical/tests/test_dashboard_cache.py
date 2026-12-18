"""Unit tests for the thread-safe TTL cache decorator."""

from __future__ import annotations

from dashboard.cache import ttl_cache


def test_ttl_cache_hits_and_expires() -> None:
    now = [100.0]
    calls = [0]

    @ttl_cache(seconds=10.0, clock=lambda: now[0])
    def fetch(x: int) -> int:
        calls[0] += 1
        return x * 10 + calls[0]

    first = fetch(2)
    assert first == 21
    assert calls[0] == 1

    # Inside TTL: cached value returned without recomputing.
    now[0] = 109.5
    assert fetch(2) == 21
    assert calls[0] == 1

    # Past TTL: function executes again.
    now[0] = 110.1
    assert fetch(2) == 22
    assert calls[0] == 2

    # Different argument has its own cache slot.
    assert fetch(3) == 33
    assert calls[0] == 3

    # Manual clear invalidates all cached entries.
    fetch.clear()
    assert fetch(2) == 24
    assert calls[0] == 4
