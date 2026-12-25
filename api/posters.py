import time
from threading import Lock

from src.tmdb import fetch_movie_images


class PosterCache:
    """In-memory TTL cache for server-side TMDB poster and backdrop URL lookups."""

    def __init__(self, ttl_seconds: int = 86400):
        self.ttl_seconds = ttl_seconds
        self._cache: dict[int, tuple[float, dict[str, str | None]]] = {}
        self._lock = Lock()

    def get_images(self, tmdb_id: int | None, api_key: str | None) -> dict[str, str | None]:
        empty = {"poster_url": None, "backdrop_url": None}
        if not tmdb_id or not api_key:
            return empty
        tid = int(tmdb_id)
        now = time.monotonic()
        with self._lock:
            entry = self._cache.get(tid)
            if entry and (now - entry[0]) < self.ttl_seconds:
                return entry[1]
        images = fetch_movie_images(tid, api_key)
        with self._lock:
            self._cache[tid] = (now, images)
        return images

    def get_poster_url(self, tmdb_id: int | None, api_key: str | None) -> str | None:
        return self.get_images(tmdb_id, api_key)["poster_url"]
