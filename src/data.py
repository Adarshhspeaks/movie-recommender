import re
from pathlib import Path

import pandas as pd

from src.config import DATA_DIR, RAW_DIR

TMDB_CATALOG_PATH = DATA_DIR / "tmdb_catalog.csv"
TMDB_EXTRA_COLS = (
    "language",
    "overview",
    "cast",
    "director",
    "keywords",
    "poster_path",
    "backdrop_path",
    "release_date",
    "vote_average",
    "vote_count",
)

YEAR_PATTERN = re.compile(r"\((\d{4})\)\s*$")


def load_movies(path=RAW_DIR / "movies.csv"):
    """Load the MovieLens movies dataset."""
    return pd.read_csv(path)


def load_ratings(path=RAW_DIR / "ratings.csv"):
    """Load the MovieLens ratings dataset."""
    return pd.read_csv(path)


def load_tags(path=RAW_DIR / "tags.csv"):
    """Load the MovieLens tags dataset."""
    return pd.read_csv(path)


def clean_tags(tags: pd.DataFrame) -> pd.DataFrame:
    """Normalize tag text, drop empty values, and deduplicate per user/movie."""
    cleaned = tags.copy()
    cleaned = cleaned.dropna(subset=["tag"])
    cleaned["tag"] = cleaned["tag"].astype(str).str.strip().str.lower()
    cleaned = cleaned[cleaned["tag"] != ""]
    cleaned = cleaned.drop_duplicates(subset=["userId", "movieId", "tag"])
    return cleaned.reset_index(drop=True)


def extract_release_year(title: str) -> int | None:
    """Extract a 4-digit release year from the end of a MovieLens title."""
    match = YEAR_PATTERN.search(str(title))
    return int(match.group(1)) if match else None


def clean_title(title: str) -> str:
    """Remove trailing release year and normalize MovieLens article formatting."""
    text = YEAR_PATTERN.sub("", str(title)).strip()
    for article in ("The", "A", "An"):
        suffix = f", {article}"
        if text.endswith(suffix):
            text = f"{article} {text[: -len(suffix)].strip()}"
            break
    return text


def split_genres(genres: str) -> list[str]:
    """Split pipe-separated MovieLens genres into a clean list."""
    if not isinstance(genres, str) or not genres.strip():
        return []
    if genres.strip() == "(no genres listed)":
        return []
    return [g.strip() for g in genres.split("|") if g.strip()]


def merge_tags(movies: pd.DataFrame, tags: pd.DataFrame) -> pd.DataFrame:
    """Aggregate cleaned tags per movie and merge them onto movies."""
    cleaned = clean_tags(tags)
    grouped = (
        cleaned.groupby("movieId")["tag"]
        .apply(lambda s: " ".join(sorted(set(s))))
        .reset_index()
        .rename(columns={"tag": "tags"})
    )
    merged = movies.merge(grouped, on="movieId", how="left")
    merged["tags"] = merged["tags"].fillna("")
    return merged


def prepare_movies(
    movies: pd.DataFrame | None = None,
    tags: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """Load and enrich movies with year, clean title, genre list, and tags."""
    if movies is None:
        movies = load_movies()
    if tags is None:
        tags = load_tags()
    df = movies.copy()
    df["year"] = df["title"].apply(extract_release_year).astype("Int64")
    df["clean_title"] = df["title"].apply(clean_title)
    df["genres_list"] = df["genres"].apply(split_genres)
    df = merge_tags(df, tags)
    return df.reset_index(drop=True)


def merge_tmdb_catalog(
    movies: pd.DataFrame,
    tmdb_df: pd.DataFrame,
    links: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """Merge TMDB catalog into MovieLens movies without duplicates (matching on tmdbId).

    Existing MovieLens rows keep their movieId and `has_ratings=True` and are enriched
    with TMDB metadata. New TMDB-only films receive `movieId = 1_000_000 + tmdbId`
    and `has_ratings=False` (never inventing ratings).
    """
    base = movies.copy()
    if links is None:
        links_path = RAW_DIR / "links.csv"
        links = pd.read_csv(links_path) if links_path.exists() else pd.DataFrame(columns=["movieId", "tmdbId"])

    if "tmdbId" not in base.columns:
        link_map = links[["movieId", "tmdbId"]].dropna(subset=["tmdbId"]).copy()
        link_map["tmdbId"] = link_map["tmdbId"].astype(int)
        base = base.merge(link_map, on="movieId", how="left")
    base["tmdbId"] = base["tmdbId"].astype("Int64")
    base["has_ratings"] = True

    for col in TMDB_EXTRA_COLS:
        if col not in base.columns:
            base[col] = "" if col not in ("vote_average", "vote_count") else 0.0

    if tmdb_df is None or tmdb_df.empty:
        return base.reset_index(drop=True)

    tmdb_clean = tmdb_df.dropna(subset=["tmdbId"]).drop_duplicates(subset=["tmdbId"]).copy()
    tmdb_clean["tmdbId"] = tmdb_clean["tmdbId"].astype(int)
    tmdb_lookup = tmdb_clean.set_index("tmdbId")

    existing_tmdb_ids = set(base["tmdbId"].dropna().astype(int).tolist())

    # Enrich overlapping MovieLens films in place
    for col in TMDB_EXTRA_COLS:
        if col not in tmdb_lookup.columns:
            continue
        mapped = base["tmdbId"].map(tmdb_lookup[col])
        has_val = mapped.notna() & (mapped.astype(str).str.strip() != "")
        base.loc[has_val, col] = mapped[has_val]

    # Build new rows strictly for TMDB films not already in MovieLens
    new_tmdb = tmdb_clean[~tmdb_clean["tmdbId"].isin(existing_tmdb_ids)].copy()
    if new_tmdb.empty:
        return base.reset_index(drop=True)

    new_rows = pd.DataFrame(
        {
            "movieId": 1_000_000 + new_tmdb["tmdbId"].astype(int),
            "title": new_tmdb.apply(
                lambda r: f"{r['title']} ({int(r['year'])})" if pd.notna(r.get("year")) else str(r["title"]),
                axis=1,
            ),
            "genres": new_tmdb["genres"].fillna(""),
            "year": new_tmdb["year"].astype("Int64"),
            "clean_title": new_tmdb["title"].astype(str).str.strip(),
            "genres_list": new_tmdb["genres"].fillna("").apply(split_genres),
            "tags": "",
            "tmdbId": new_tmdb["tmdbId"].astype("Int64"),
            "has_ratings": False,
        }
    )
    for col in TMDB_EXTRA_COLS:
        if col in new_tmdb.columns:
            new_rows[col] = new_tmdb[col].fillna("" if col not in ("vote_average", "vote_count") else 0.0)
        else:
            new_rows[col] = "" if col not in ("vote_average", "vote_count") else 0.0

    combined = pd.concat([base, new_rows], ignore_index=True)
    return combined.reset_index(drop=True)


def prepare_catalog(tmdb_path: Path = TMDB_CATALOG_PATH) -> pd.DataFrame:
    """Prepare the unified catalog (MovieLens + optional cached TMDB expansion)."""
    movies = prepare_movies()
    if Path(tmdb_path).exists():
        tmdb_df = pd.read_csv(tmdb_path)
        return merge_tmdb_catalog(movies, tmdb_df)
    return merge_tmdb_catalog(movies, pd.DataFrame())
