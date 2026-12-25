import pandas as pd

from src.collaborative import recommend_similar_movies
from src.content import lookup_movie, recommend_similar


def normalize_scores(scores: pd.Series) -> pd.Series:
    """Min-max normalize a score Series into [0.0, 1.0]."""
    if scores.empty:
        return scores.astype(float)
    s = scores.astype(float)
    min_val = s.min()
    max_val = s.max()
    if max_val == min_val:
        return pd.Series(1.0 if max_val > 0 else 0.0, index=s.index, dtype=float)
    return (s - min_val) / (max_val - min_val)


def combine_model_scores(
    content_recs: pd.DataFrame,
    collab_recs: pd.DataFrame,
    movies: pd.DataFrame,
    content_weight: float = 0.5,
) -> pd.DataFrame:
    """Align, normalize, and blend content and collaborative scores by movieId."""
    if not 0.0 <= content_weight <= 1.0:
        raise ValueError(f"content_weight must be between 0.0 and 1.0, got {content_weight}")
    c_df = (
        content_recs[["movieId", "score"]]
        .drop_duplicates(subset=["movieId"])
        .assign(content_score=lambda d: normalize_scores(d["score"]))[["movieId", "content_score"]]
    )
    k_df = (
        collab_recs[["movieId", "score"]]
        .drop_duplicates(subset=["movieId"])
        .assign(collab_score=lambda d: normalize_scores(d["score"]))[["movieId", "collab_score"]]
    )
    combined = c_df.merge(k_df, on="movieId", how="outer").fillna(0.0)
    combined["score"] = (
        content_weight * combined["content_score"]
        + (1.0 - content_weight) * combined["collab_score"]
    )
    merged = movies.drop_duplicates(subset=["movieId"]).merge(combined, on="movieId", how="inner")
    return merged.sort_values("score", ascending=False).reset_index(drop=True)


def recommend_hybrid(
    title: str,
    movies: pd.DataFrame,
    content_model: dict,
    collab_model: dict,
    content_weight: float = 0.5,
    top_n: int = 10,
    year: int | None = None,
    movie_id: int | None = None,
    pool_size: int | None = None,
) -> pd.DataFrame:
    """Generate hybrid top-N recommendations with a tunable content/collaborative weight."""
    if not 0.0 <= content_weight <= 1.0:
        raise ValueError(f"content_weight must be between 0.0 and 1.0, got {content_weight}")
    n_candidates = pool_size if pool_size is not None else max(top_n * 5, 50)
    content_recs = recommend_similar(
        title,
        content_model["movies"],
        content_model.get("similarity_matrix"),
        top_n=n_candidates,
        title_index=content_model["title_index"],
        year=year,
        movie_id=movie_id,
        tfidf_matrix=content_model.get("tfidf_matrix"),
    )
    idx = lookup_movie(
        title,
        content_model["movies"],
        title_index=content_model["title_index"],
        year=year,
        movie_id=movie_id,
    )
    resolved_movie_id = int(content_model["movies"].iloc[idx]["movieId"])
    collab_recs = recommend_similar_movies(
        resolved_movie_id,
        collab_model["knn"],
        collab_model["movie_ids"],
        movies,
        top_n=n_candidates,
    )
    if collab_recs.empty:
        out = content_recs.copy()
        out["content_score"] = normalize_scores(out["score"])
        out["collab_score"] = 0.0
        out["score"] = out["content_score"]
        return out.head(top_n).reset_index(drop=True)
    combined = combine_model_scores(
        content_recs,
        collab_recs,
        movies,
        content_weight=content_weight,
    )
    return combined.head(top_n).reset_index(drop=True)
