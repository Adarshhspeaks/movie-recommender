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
