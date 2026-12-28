"""Build a compact committed index of TMDB poster/backdrop paths (no API key).

Usage:
    python -m src.build_image_index
    python -m src.build_image_index --top-movielens 150
"""

import argparse
import json
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import pandas as pd
import requests

from api.settings import get_tmdb_api_key
from src.config import DATA_DIR, RAW_DIR, ROOT

IMAGES_INDEX_PATH = ROOT / "assets" / "tmdb_images.json"
TMDB_CACHE_DIR = DATA_DIR / "tmdb_cache"
TMDB_CATALOG_PATH = DATA_DIR / "tmdb_catalog.csv"
TMDB_API_BASE = "https://api.themoviedb.org/3"


def _add_entry(index: dict[str, dict[str, str]], tmdb_id, poster_path, backdrop_path) -> None:
    if pd.isna(tmdb_id):
        return
    tid = str(int(tmdb_id))
    p = str(poster_path or "").strip()
    b = str(backdrop_path or "").strip()
    if not p and not b:
        return
    existing = index.get(tid, {})
    merged = {}
    if p or existing.get("p"):
        merged["p"] = p or existing["p"]
    if b or existing.get("b"):
        merged["b"] = b or existing["b"]
    if merged:
        index[tid] = merged


def _fetch_paths(tmdb_id: int, api_key: str) -> tuple[int, str, str]:
    try:
        resp = requests.get(
            f"{TMDB_API_BASE}/movie/{int(tmdb_id)}",
            params={"api_key": api_key},
            timeout=6,
        )
        if resp.status_code != 200:
            return tmdb_id, "", ""
        data = resp.json()
        return tmdb_id, str(data.get("poster_path") or ""), str(data.get("backdrop_path") or "")
    except requests.RequestException:
        return tmdb_id, "", ""


def build_image_index(
    output_path: Path = IMAGES_INDEX_PATH,
    cache_dir: Path = TMDB_CACHE_DIR,
    catalog_path: Path = TMDB_CATALOG_PATH,
    top_movielens: int = 120,
    max_workers: int = 8,
) -> dict[str, dict[str, str]]:
    """Collect TMDB image paths into a compact JSON index sorted by tmdbId."""
    index: dict[str, dict[str, str]] = {}

    # 1. Existing committed index (re-runnable)
    if Path(output_path).exists():
        try:
            existing = json.loads(Path(output_path).read_text(encoding="utf-8"))
            if isinstance(existing, dict):
                index.update(existing)
        except Exception:
            pass

    # 2. Local TMDB JSON cache
    if Path(cache_dir).exists():
        for path in Path(cache_dir).glob("*.json"):
            try:
                item = json.loads(path.read_text(encoding="utf-8"))
                _add_entry(index, item.get("tmdbId"), item.get("poster_path"), item.get("backdrop_path"))
            except Exception:
                continue

    # 3. Local TMDB CSV catalog
    if Path(catalog_path).exists():
        df = pd.read_csv(catalog_path)
        for row in df.itertuples(index=False):
            _add_entry(
                index,
                getattr(row, "tmdbId", None),
                getattr(row, "poster_path", ""),
                getattr(row, "backdrop_path", ""),
            )

    # 4. Top most-rated MovieLens films (so featured/popular loads need 0 TMDB calls)
    api_key = get_tmdb_api_key()
    ratings_path = RAW_DIR / "ratings.csv"
    links_path = RAW_DIR / "links.csv"
    if api_key and top_movielens > 0 and ratings_path.exists() and links_path.exists():
        ratings = pd.read_csv(ratings_path)
        links = pd.read_csv(links_path).dropna(subset=["tmdbId"])
        counts = ratings.groupby("movieId")["rating"].count().sort_values(ascending=False)
        top_ids = counts.head(top_movielens).index.tolist()
        link_map = {int(r.movieId): int(r.tmdbId) for r in links.itertuples(index=False)}
        missing = [link_map[int(mid)] for mid in top_ids if int(mid) in link_map and str(link_map[int(mid)]) not in index]
        if missing:
            print(f"Fetching image paths for {len(missing)} top MovieLens films...")
            with ThreadPoolExecutor(max_workers=max_workers) as pool:
                futures = [pool.submit(_fetch_paths, tid, api_key) for tid in missing]
                for fut in as_completed(futures):
                    tid, p, b = fut.result()
                    _add_entry(index, tid, p, b)

    sorted_index = {k: index[k] for k in sorted(index.keys(), key=lambda x: int(x))}
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(sorted_index, separators=(",", ":")), encoding="utf-8")
    size_kb = output_path.stat().st_size / 1024
    print(f"Saved {len(sorted_index)} TMDB image entries to {output_path} ({size_kb:.1f} KB)")
    return sorted_index


def main():
    parser = argparse.ArgumentParser(description="Build assets/tmdb_images.json index.")
    parser.add_argument("--top-movielens", type=int, default=120)
    args = parser.parse_args()
    build_image_index(top_movielens=args.top_movielens)


if __name__ == "__main__":
    main()
