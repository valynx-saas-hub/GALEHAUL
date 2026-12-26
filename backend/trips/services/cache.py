"""Bounded in-process TTL cache. No database."""

from __future__ import annotations

import threading
import time
from collections import OrderedDict
from typing import Any


class TtlLruCache:
    def __init__(self, *, max_entries: int = 256) -> None:
        self.max_entries = max_entries
        self._data: OrderedDict[str, tuple[float, Any]] = OrderedDict()
        self._lock = threading.Lock()

    def get(self, key: str) -> Any | None:
        now = time.monotonic()
        with self._lock:
            item = self._data.get(key)
            if item is None:
                return None
            expires_at, value = item
            if expires_at <= now:
                del self._data[key]
                return None
            self._data.move_to_end(key)
            return value

    def set(self, key: str, value: Any, *, ttl_seconds: int) -> None:
        expires_at = time.monotonic() + ttl_seconds
        with self._lock:
            self._data[key] = (expires_at, value)
            self._data.move_to_end(key)
            while len(self._data) > self.max_entries:
                self._data.popitem(last=False)

    def clear(self) -> None:
        with self._lock:
            self._data.clear()


GEOCODE_CACHE = TtlLruCache(max_entries=256)
ROUTE_CACHE = TtlLruCache(max_entries=128)
WEATHER_CACHE = TtlLruCache(max_entries=512)
ANALYSIS_CACHE = TtlLruCache(max_entries=128)
HEATMAP_CACHE = TtlLruCache(max_entries=64)

GEOCODE_TTL = 24 * 60 * 60
ROUTE_TTL = 6 * 60 * 60
WEATHER_TTL = 45 * 60
ANALYSIS_TTL = 20 * 60
HEATMAP_TTL = 20 * 60
