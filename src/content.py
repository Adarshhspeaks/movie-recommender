import pandas as pd


def build_text_features(movies: pd.DataFrame) -> pd.Series:
    """Combine movie genres and tags into a single lowercase text feature."""
    genres_text = movies["genres_list"].apply(
        lambda gs: " ".join(g.lower().replace("-", "") for g in gs)
    )
    tags_text = movies["tags"].fillna("").astype(str).str.strip().str.lower()
    return (genres_text + " " + tags_text).str.strip()
