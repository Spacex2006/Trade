"""Tiny thread-safe TTL cache decorator for sharing downloads across callbacks.

Multiple Dash callbacks may read the same prices, daily history, news or
option chain inside a single refresh window. Caching avoids hitting Yahoo
Finance redundantly and keeps page refreshes fast and polite.
"""

from __future__ import annotations

import functools
import threading
import time
from collections.abc import Callable
from typing import Any, ParamSpec, TypeVar

P = ParamSpec("P")
R = TypeVar("R")


def ttl_cache(
    seconds: float,
    clock: Callable[[], float] = time.monotonic,
) -> Callable[[Callable[P, R]], Callable[P, R]]:
    """Cache function return values for ``seconds`` in a thread-safe dict.

    Attaches ``.clear()`` to the wrapped function so tests or manual refreshes
    can invalidate cached entries immediately.
    """

    def decorator(func: Callable[P, R]) -> Callable[P, R]:
        store: dict[tuple[Any, ...], tuple[float, R]] = {}
        lock = threading.Lock()

        @functools.wraps(func)
        def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
            key = (args, tuple(sorted(kwargs.items())))
            now = clock()
            with lock:
                hit = store.get(key)
                if hit is not None and (now - hit[0]) < seconds:
                    return hit[1]
            # Compute outside the lock so slow network calls do not block reads
            # for unrelated argument keys.
            value = func(*args, **kwargs)
            with lock:
                store[key] = (clock(), value)
            return value

        def clear() -> None:
            with lock:
                store.clear()

        wrapper.clear = clear  # type: ignore[attr-defined]
        return wrapper

    return decorator
