from pathlib import Path

import pandas as pd
import requests

from src.config import RAW_DIR

TMDB_API_BASE = "https://api.themoviedb.org/3"
TMDB_POSTER_BASE = "https://image.tmdb.org/t/p/w780"
TMDB_BACKDROP_BASE = "https://image.tmdb.org/t/p/original"


def load_tmdb_links(path: Path = RAW_DIR / "links.csv") -> dict[int, int]:
    """Load MovieLens movieId -> TMDB tmdbId mapping from links.csv."""
    links = pd.read_csv(path)
    valid = links.dropna(subset=["tmdbId"])
    return {
        int(row.movieId): int(row.tmdbId)
        for row in valid.itertuples(index=False)
    }


def fetch_movie_images(
    tmdb_id: int | None,
    api_key: str | None,
    timeout: int = 5,
) -> dict[str, str | None]:
    """Fetch poster and backdrop URLs for a movie from TMDB in a single request."""
    empty = {"poster_url": None, "backdrop_url": None}
    if not tmdb_id or not api_key:
        return empty
    try:
        response = requests.get(
            f"{TMDB_API_BASE}/movie/{int(tmdb_id)}",
            params={"api_key": api_key},
            timeout=timeout,
        )
        if response.status_code != 200:
            return empty
        data = response.json()
        poster_path = data.get("poster_path")
        backdrop_path = data.get("backdrop_path")
        return {
            "poster_url": f"{TMDB_POSTER_BASE}{poster_path}" if poster_path else None,
            "backdrop_url": f"{TMDB_BACKDROP_BASE}{backdrop_path}" if backdrop_path else None,
        }
    except requests.RequestException:
        return empty


def fetch_poster_url(
    tmdb_id: int | None,
    api_key: str | None,
    timeout: int = 5,
) -> str | None:
    """Fetch a movie poster URL from the TMDB API using a v3 API key."""
    return fetch_movie_images(tmdb_id, api_key, timeout=timeout)["poster_url"]
