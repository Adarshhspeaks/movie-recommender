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
