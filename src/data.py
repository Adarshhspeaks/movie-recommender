import re

import pandas as pd

from src.config import RAW_DIR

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
