import pandas as pd

from src.config import RAW_DIR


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
