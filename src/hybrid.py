import pandas as pd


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
) -> pd.DataFrame:
    """Align and normalize content and collaborative candidate scores by movieId."""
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
    combined["score"] = 0.5 * combined["content_score"] + 0.5 * combined["collab_score"]
    merged = movies.drop_duplicates(subset=["movieId"]).merge(combined, on="movieId", how="inner")
    return merged.sort_values("score", ascending=False).reset_index(drop=True)
