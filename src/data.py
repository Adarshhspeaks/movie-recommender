import pandas as pd

from src.config import RAW_DIR


def load_movies(path=RAW_DIR / "movies.csv"):
    """Load the MovieLens movies dataset."""
    return pd.read_csv(path)
