from pathlib import Path

import pandas as pd
import requests

from src.config import RAW_DIR

TMDB_API_BASE = "https://api.themoviedb.org/3"
TMDB_IMAGE_BASE = "https://image.tmdb.org/t/p/w342"


def load_tmdb_links(path: Path = RAW_DIR / "links.csv") -> dict[int, int]:
    """Load MovieLens movieId -> TMDB tmdbId mapping from links.csv."""
    links = pd.read_csv(path)
    valid = links.dropna(subset=["tmdbId"])
    return {
        int(row.movieId): int(row.tmdbId)
        for row in valid.itertuples(index=False)
    }


def fetch_poster_url(
    tmdb_id: int | None,
    api_key: str | None,
    timeout: int = 5,
) -> str | None:
    """Fetch a movie poster URL from the TMDB API using a v3 API key."""
    if not tmdb_id or not api_key:
        return None
    try:
        response = requests.get(
            f"{TMDB_API_BASE}/movie/{int(tmdb_id)}",
            params={"api_key": api_key},
            timeout=timeout,
        )
        if response.status_code != 200:
            return None
        poster_path = response.json().get("poster_path")
        if not poster_path:
            return None
        return f"{TMDB_IMAGE_BASE}{poster_path}"
    except requests.RequestException:
        return None
