import time
from threading import Lock

from src.tmdb import fetch_poster_url


class PosterCache:
    """In-memory TTL cache for server-side TMDB poster URL lookups."""

    def __init__(self, ttl_seconds: int = 86400):
        self.ttl_seconds = ttl_seconds
        self._cache: dict[int, tuple[float, str | None]] = {}
        self._lock = Lock()

    def get_poster_url(self, tmdb_id: int | None, api_key: str | None) -> str | None:
        if not tmdb_id or not api_key:
            return None
        tid = int(tmdb_id)
        now = time.monotonic()
        with self._lock:
            entry = self._cache.get(tid)
            if entry and (now - entry[0]) < self.ttl_seconds:
                return entry[1]
        url = fetch_poster_url(tid, api_key)
        with self._lock:
            self._cache[tid] = (now, url)
        return url
