"""Fetch and cache Indian & recent (2019-present) films from the TMDB API.

Usage:
    python -m src.fetch_tmdb_catalog
    python -m src.fetch_tmdb_catalog --max-films 5000 --max-pages 3
    python -m src.fetch_tmdb_catalog --start-year 2025 --end-year 2026
"""

import argparse
import json
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date
from pathlib import Path

import pandas as pd
import requests

from api.settings import get_tmdb_api_key
from src.config import DATA_DIR

TMDB_API_BASE = "https://api.themoviedb.org/3"
TMDB_CATALOG_PATH = DATA_DIR / "tmdb_catalog.csv"
TMDB_CACHE_DIR = DATA_DIR / "tmdb_cache"

INDIAN_LANGUAGES = ("hi", "te", "ta", "ml", "kn", "bn", "or")
REGIONAL_LOWER_VOTE_LANGS = ("kn", "bn", "or")
ENGLISH_START_YEAR = 2019
INDIAN_START_YEAR = 1950
DEFAULT_MAX_FILMS = 5000

TMDB_GENRE_MAP = {
    28: "Action",
    12: "Adventure",
    16: "Animation",
    35: "Comedy",
    80: "Crime",
    99: "Documentary",
    18: "Drama",
    10751: "Children",
    14: "Fantasy",
    36: "History",
    27: "Horror",
    10402: "Musical",
    9648: "Mystery",
    10749: "Romance",
    878: "Sci-Fi",
    10770: "TV Movie",
    53: "Thriller",
    10752: "War",
    37: "Western",
}


def get_min_votes(language: str, year: int, current_year: int | None = None) -> int:
    """Return a language- and year-aware minimum vote_count threshold."""
    now_year = current_year if current_year is not None else date.today().year
    if language in INDIAN_LANGUAGES:
        if year >= now_year:
            return 5
        if year >= now_year - 2:
            return 10
        if language in REGIONAL_LOWER_VOTE_LANGS:
            return 8
        return 20
    # English recent releases (2019+)
    if year >= now_year:
        return 25
    if year >= now_year - 2:
        return 60
    return 150


def extract_movie_record(details: dict, today_iso: str | None = None) -> dict | None:
    """Extract normalized catalogue fields from TMDB /movie/{id} payload."""
    cutoff = today_iso or date.today().isoformat()
    release_date = str(details.get("release_date") or "").strip()
    if not release_date or release_date > cutoff:
        return None

    tmdb_id = details.get("id")
    title = str(details.get("title") or details.get("original_title") or "").strip()
    if not tmdb_id or not title:
        return None

    year = int(release_date[:4]) if len(release_date) >= 4 and release_date[:4].isdigit() else None
    genres = [g["name"] for g in (details.get("genres") or []) if g.get("name")]

    kw_block = details.get("keywords") or {}
    kw_list = kw_block.get("keywords") or kw_block.get("results") or []
    keywords = [k["name"].strip().lower() for k in kw_list if k.get("name")][:10]

    credits = details.get("credits") or {}
    cast = [c["name"].strip() for c in (credits.get("cast") or []) if c.get("name")][:5]
    directors = [
        member["name"].strip()
        for member in (credits.get("crew") or [])
        if member.get("job") == "Director" and member.get("name")
    ]

    return {
        "tmdbId": int(tmdb_id),
        "title": title,
        "year": year,
        "release_date": release_date,
        "language": str(details.get("original_language") or "").strip().lower(),
        "genres": "|".join(genres),
        "keywords": " ".join(keywords),
        "cast": ", ".join(cast),
        "director": ", ".join(directors[:2]),
        "overview": str(details.get("overview") or "").strip().replace("\n", " "),
        "poster_path": details.get("poster_path") or "",
        "backdrop_path": details.get("backdrop_path") or "",
        "vote_count": int(details.get("vote_count") or 0),
        "vote_average": float(details.get("vote_average") or 0.0),
        "popularity": float(details.get("popularity") or 0.0),
    }


def _tmdb_get(
    session: requests.Session,
    endpoint: str,
    api_key: str,
    params: dict | None = None,
    retries: int = 3,
) -> dict | None:
    query = dict(params or {})
    query["api_key"] = api_key
    url = f"{TMDB_API_BASE}{endpoint}"
    for attempt in range(retries):
        try:
            resp = session.get(url, params=query, timeout=15)
            if resp.status_code == 429:
                wait = float(resp.headers.get("Retry-After", "1.5"))
                time.sleep(min(wait, 5.0))
                continue
            if resp.status_code != 200:
                return None
            return resp.json()
        except requests.RequestException:
            if attempt + 1 < retries:
                time.sleep(0.5 * (attempt + 1))
    return None


def discover_year_ids(
    session: requests.Session,
    api_key: str,
    language: str,
    year: int,
    today_iso: str,
    max_pages: int = 2,
) -> list[dict]:
    """Discover released TMDB movie summaries for a single language and year."""
    start_date = f"{year}-01-01"
    end_date = min(f"{year}-12-31", today_iso)
    if start_date > end_date:
        return []

    min_votes = get_min_votes(language, year, current_year=int(today_iso[:4]))
    collected: list[dict] = []
    for page in range(1, max_pages + 1):
        data = _tmdb_get(
            session,
            "/discover/movie",
            api_key,
            params={
                "with_original_language": language,
                "primary_release_date.gte": start_date,
                "primary_release_date.lte": end_date,
                "vote_count.gte": min_votes,
                "sort_by": "vote_count.desc",
                "include_adult": "false",
                "page": page,
            },
        )
        if not data:
            break
        results = data.get("results") or []
        if not results:
            break
        for item in results:
            rel = str(item.get("release_date") or "")
            if rel and rel <= today_iso and item.get("id"):
                collected.append(item)
        if page >= int(data.get("total_pages") or 1):
            break
    return collected


def cap_catalog_df(df: pd.DataFrame, max_films: int = DEFAULT_MAX_FILMS) -> pd.DataFrame:
    """Cap the catalogue cleanly while preserving both Indian & recent English films."""
    if df.empty or len(df) <= max_films:
        return df.reset_index(drop=True)

    df = df.drop_duplicates(subset=["tmdbId"]).copy()
    is_indian = df["language"].isin(INDIAN_LANGUAGES)
    indian_df = df[is_indian].sort_values(["vote_count", "popularity"], ascending=False)
    english_df = df[~is_indian].sort_values(["vote_count", "popularity"], ascending=False)

    # Reserve up to half the budget for Indian cinema so it stays richly represented
    indian_quota = min(len(indian_df), max_films // 2)
    english_quota = min(len(english_df), max_films - indian_quota)
    if indian_quota + english_quota < max_films:
        indian_quota = min(len(indian_df), max_films - english_quota)

    selected = pd.concat(
        [indian_df.head(indian_quota), english_df.head(english_quota)],
        ignore_index=True,
    )
    return selected.sort_values(["vote_count", "popularity"], ascending=False).reset_index(drop=True)


def load_cached_record(tmdb_id: int, cache_dir: Path = TMDB_CACHE_DIR) -> dict | None:
    path = cache_dir / f"{int(tmdb_id)}.json"
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def save_cached_record(record: dict, cache_dir: Path = TMDB_CACHE_DIR) -> None:
    cache_dir.mkdir(parents=True, exist_ok=True)
    path = cache_dir / f"{int(record['tmdbId'])}.json"
    path.write_text(json.dumps(record, ensure_ascii=False), encoding="utf-8")


def fetch_tmdb_catalog(
    api_key: str | None = None,
    output_path: Path = TMDB_CATALOG_PATH,
    cache_dir: Path = TMDB_CACHE_DIR,
    start_year: int | None = None,
    end_year: int | None = None,
    max_films: int = DEFAULT_MAX_FILMS,
    max_pages_indian: int = 2,
    max_pages_english: int = 5,
    today_iso: str | None = None,
) -> pd.DataFrame:
    """Fetch, cache, deduplicate, and cap the expanded TMDB catalogue."""
    key = api_key or get_tmdb_api_key()
    if not key:
        raise RuntimeError(
            "TMDB_API_KEY is not configured. Set it as an env var or in .streamlit/secrets.toml."
        )

    cutoff = today_iso or date.today().isoformat()
    current_year = int(cutoff[:4])
    final_year = end_year if end_year is not None else current_year
    indian_from = start_year if start_year is not None else INDIAN_START_YEAR
    english_from = max(start_year, ENGLISH_START_YEAR) if start_year is not None else ENGLISH_START_YEAR

    discovered: dict[int, dict] = {}
    session = requests.Session()

    # 1. Discover Indian films year by year
    for lang in INDIAN_LANGUAGES:
        for yr in range(final_year, indian_from - 1, -1):
            pages = 1 if yr < 2000 else max_pages_indian
            for item in discover_year_ids(session, key, lang, yr, cutoff, max_pages=pages):
                discovered.setdefault(int(item["id"]), item)

    # 2. Discover English films from 2019 to today, year by year
    for yr in range(final_year, english_from - 1, -1):
        for item in discover_year_ids(session, key, "en", yr, cutoff, max_pages=max_pages_english):
            discovered.setdefault(int(item["id"]), item)

    print(f"Discovered {len(discovered)} unique candidate films (cutoff {cutoff}).")

    # 3. Prioritize candidates before fetching full details to stay fast & within cap
    summary_df = pd.DataFrame(
        [
            {
                "tmdbId": int(mid),
                "language": str(item.get("original_language") or "").lower(),
                "vote_count": int(item.get("vote_count") or 0),
                "popularity": float(item.get("popularity") or 0.0),
            }
            for mid, item in discovered.items()
        ]
    )
    prioritized_ids = cap_catalog_df(summary_df, max_films=max_films)["tmdbId"].tolist()

    # Preserve previously saved catalog entries for re-runnability
    records_by_id: dict[int, dict] = {}
    if Path(output_path).exists():
        existing = pd.read_csv(output_path)
        for row in existing.to_dict(orient="records"):
            records_by_id[int(row["tmdbId"])] = row

    fetched_new = 0
    for mid in prioritized_ids:
        cached = load_cached_record(mid, cache_dir=cache_dir)
        if cached:
            records_by_id[mid] = cached
            continue
        details = _tmdb_get(
            session,
            f"/movie/{mid}",
            key,
            params={"append_to_response": "keywords,credits"},
        )
        if not details:
            continue
        record = extract_movie_record(details, today_iso=cutoff)
        if not record:
            continue
        save_cached_record(record, cache_dir=cache_dir)
        records_by_id[mid] = record
        fetched_new += 1
        if fetched_new % 100 == 0:
            print(f"Fetched {fetched_new} new film details...")

    catalog_df = pd.DataFrame(list(records_by_id.values()))
    if not catalog_df.empty:
        catalog_df = cap_catalog_df(catalog_df, max_films=max_films)
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    catalog_df.to_csv(output_path, index=False)
    print(f"Saved {len(catalog_df)} films ({fetched_new} newly fetched) to {output_path}")
    return catalog_df


def fetch_tmdb_quick_catalog(
    api_key: str | None = None,
    output_path: Path = TMDB_CATALOG_PATH,
    max_films: int = 3000,
    today_iso: str | None = None,
    max_workers: int = 8,
) -> pd.DataFrame:
    """Fast first-run TMDB /discover/movie fetcher for cloud deploys (e.g. Render).

    Fetches 20 films per HTTP call concurrently across Indian cinema (selected
    years) and English recent releases (2019-present) so cold startup completes
    in seconds without committing `data/` files.
    """
    key = api_key or get_tmdb_api_key()
    if not key:
        return pd.DataFrame()

    cutoff = today_iso or date.today().isoformat()
    final_year = int(cutoff[:4])

    tasks: list[tuple[str, int, int]] = []
    # Top Indian cinema years (broad coverage across classics + modern hits)
    indian_key_years = list(range(final_year, 1999, -1)) + [1998, 1995, 1994, 1991, 1989, 1987, 1983, 1975, 1971, 1960, 1957, 1955]
    for lang in INDIAN_LANGUAGES:
        for yr in indian_key_years:
            pages = 1 if yr < 2010 or lang in REGIONAL_LOWER_VOTE_LANGS else 2
            tasks.append((lang, yr, pages))
    # English 2019-present
    for yr in range(final_year, ENGLISH_START_YEAR - 1, -1):
        tasks.append(("en", yr, 3))

    def _run(task: tuple[str, int, int]) -> list[dict]:
        lang, yr, pages = task
        return discover_year_ids(requests.Session(), key, lang, yr, cutoff, max_pages=pages)

    discovered: dict[int, dict] = {}
    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        futures = [pool.submit(_run, t) for t in tasks]
        for fut in as_completed(futures):
            try:
                for item in fut.result():
                    discovered.setdefault(int(item["id"]), item)
            except Exception:
                continue

    rows = []
    for mid, item in discovered.items():
        rel = str(item.get("release_date") or "").strip()
        title = str(item.get("title") or item.get("original_title") or "").strip()
        if not rel or rel > cutoff or not title:
            continue
        yr = int(rel[:4]) if len(rel) >= 4 and rel[:4].isdigit() else None
        genres = [TMDB_GENRE_MAP[g] for g in (item.get("genre_ids") or []) if g in TMDB_GENRE_MAP]
        rows.append(
            {
                "tmdbId": int(mid),
                "title": title,
                "year": yr,
                "release_date": rel,
                "language": str(item.get("original_language") or "").strip().lower(),
                "genres": "|".join(genres),
                "keywords": "",
                "cast": "",
                "director": "",
                "overview": str(item.get("overview") or "").strip().replace("\n", " "),
                "poster_path": item.get("poster_path") or "",
                "backdrop_path": item.get("backdrop_path") or "",
                "vote_count": int(item.get("vote_count") or 0),
                "vote_average": float(item.get("vote_average") or 0.0),
                "popularity": float(item.get("popularity") or 0.0),
            }
        )

    catalog_df = pd.DataFrame(rows)
    if not catalog_df.empty:
        catalog_df = cap_catalog_df(catalog_df, max_films=max_films)
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        catalog_df.to_csv(output_path, index=False)
        print(f"Quick-fetched {len(catalog_df)} TMDB films to {output_path}")
    return catalog_df


def main():
    parser = argparse.ArgumentParser(description="Fetch expanded TMDB movie catalogue.")
    parser.add_argument("--start-year", type=int, default=None)
    parser.add_argument("--end-year", type=int, default=None)
    parser.add_argument("--max-films", type=int, default=DEFAULT_MAX_FILMS)
    parser.add_argument("--max-pages-indian", type=int, default=2)
    parser.add_argument("--max-pages-english", type=int, default=5)
    args = parser.parse_args()

    fetch_tmdb_catalog(
        start_year=args.start_year,
        end_year=args.end_year,
        max_films=args.max_films,
        max_pages_indian=args.max_pages_indian,
        max_pages_english=args.max_pages_english,
    )


if __name__ == "__main__":
    main()
