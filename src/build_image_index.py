"""Build a compact committed index of TMDB poster/backdrop paths (no API key).

Usage:
    python -m src.build_image_index
    python -m src.build_image_index --top-movielens 150
"""

import argparse
import json
import time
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


def _fetch_paths(
    tmdb_id: int,
    api_key: str,
    retries: int = 4,
) -> tuple[int, str, str]:
    for attempt in range(retries):
        try:
            resp = requests.get(
                f"{TMDB_API_BASE}/movie/{int(tmdb_id)}",
                params={"api_key": api_key},
                timeout=8,
            )
            if resp.status_code == 429:
                wait = float(resp.headers.get("Retry-After", str(1.0 + attempt)))
                time.sleep(min(wait, 5.0))
                continue
            if resp.status_code != 200:
                return tmdb_id, "", ""
            data = resp.json()
            return (
                tmdb_id,
                str(data.get("poster_path") or ""),
                str(data.get("backdrop_path") or ""),
            )
        except requests.RequestException:
            if attempt + 1 < retries:
                time.sleep(0.5 * (attempt + 1))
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

    # 4. Top most-rated MovieLens films (up to all 9,742 in links.csv)
    api_key = get_tmdb_api_key()
    ratings_path = RAW_DIR / "ratings.csv"
    links_path = RAW_DIR / "links.csv"
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    if api_key and top_movielens > 0 and links_path.exists():
        links = pd.read_csv(links_path).dropna(subset=["tmdbId"])
        link_map = {int(r.movieId): int(r.tmdbId) for r in links.itertuples(index=False)}
        if ratings_path.exists():
            ratings = pd.read_csv(ratings_path)
            counts = ratings.groupby("movieId")["rating"].count().sort_values(ascending=False)
            ordered_ids = [int(mid) for mid in counts.index.tolist()]
            seen_ids = set(ordered_ids)
            for mid in link_map:
                if mid not in seen_ids:
                    ordered_ids.append(mid)
        else:
            ordered_ids = list(link_map.keys())
        top_ids = ordered_ids[:top_movielens]
        missing = []
        seen_tmdb = set()
        for mid in top_ids:
            tid = link_map.get(mid)
            if tid and str(tid) not in index and tid not in seen_tmdb:
                seen_tmdb.add(tid)
                missing.append(tid)
        if missing:
            print(f"Fetching image paths for {len(missing)} MovieLens films...")
            done = 0
            with ThreadPoolExecutor(max_workers=max_workers) as pool:
                futures = [pool.submit(_fetch_paths, tid, api_key) for tid in missing]
                for fut in as_completed(futures):
                    tid, p, b = fut.result()
                    _add_entry(index, tid, p, b)
                    done += 1
                    if done % 500 == 0:
                        sorted_ckpt = {k: index[k] for k in sorted(index.keys(), key=lambda x: int(x))}
                        output_path.write_text(
                            json.dumps(sorted_ckpt, separators=(",", ":")), encoding="utf-8"
                        )
                        print(f"  progress: {done}/{len(missing)} ({len(index)} indexed)")

    sorted_index = {k: index[k] for k in sorted(index.keys(), key=lambda x: int(x))}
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
