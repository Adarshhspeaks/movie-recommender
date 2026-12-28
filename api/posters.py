import json
import time
from pathlib import Path
from threading import Lock

from src.build_image_index import IMAGES_INDEX_PATH
from src.tmdb import TMDB_BACKDROP_BASE, TMDB_POSTER_BASE, fetch_movie_images


def _build_urls(poster_path: str | None, backdrop_path: str | None) -> dict[str, str | None]:
    p = str(poster_path or "").strip()
    b = str(backdrop_path or "").strip()
    return {
        "poster_path": p or None,
        "backdrop_path": b or None,
        "poster_url": f"{TMDB_POSTER_BASE}{p}" if p else None,
        "backdrop_url": f"{TMDB_BACKDROP_BASE}{b}" if b else None,
    }


def load_static_image_index(path: Path = IMAGES_INDEX_PATH) -> dict[str, dict[str, str]]:
    """Load the committed assets/tmdb_images.json index if present."""
    path = Path(path)
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


class PosterCache:
    """Static-index-first + in-memory TTL cache for TMDB image paths and URLs."""

    def __init__(
        self,
        ttl_seconds: int = 86400,
        static_index_path: Path = IMAGES_INDEX_PATH,
    ):
        self.ttl_seconds = ttl_seconds
        self._static_index = load_static_image_index(static_index_path)
        self._cache: dict[int, tuple[float, dict[str, str | None]]] = {}
        self._lock = Lock()

    def get_images(self, tmdb_id: int | None, api_key: str | None) -> dict[str, str | None]:
        empty = _build_urls(None, None)
        if not tmdb_id:
            return empty
        tid = int(tmdb_id)

        # 1. Instant lookup from committed assets/tmdb_images.json (zero network call)
        static_entry = self._static_index.get(str(tid))
        if static_entry:
            return _build_urls(static_entry.get("p"), static_entry.get("b"))

        # 2. In-memory TTL cache
        now = time.monotonic()
        with self._lock:
            entry = self._cache.get(tid)
            if entry and (now - entry[0]) < self.ttl_seconds:
                return entry[1]

        # 3. Fallback: live TMDB API only for missing films
        if not api_key:
            return empty
        fetched = fetch_movie_images(tid, api_key)
        p_raw = fetched.get("poster_url") or ""
        b_raw = fetched.get("backdrop_url") or ""
        p_path = p_raw.replace(TMDB_POSTER_BASE, "") if p_raw else None
        b_path = b_raw.replace(TMDB_BACKDROP_BASE, "") if b_raw else None
        images = _build_urls(p_path, b_path)
        with self._lock:
            self._cache[tid] = (now, images)
        return images

    def get_poster_url(self, tmdb_id: int | None, api_key: str | None) -> str | None:
        return self.get_images(tmdb_id, api_key)["poster_url"]
