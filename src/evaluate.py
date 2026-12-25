import numpy as np
import pandas as pd


def train_test_split_ratings(
    ratings: pd.DataFrame,
    test_size: float = 0.2,
    random_state: int = 42,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Split ratings into train and held-out test sets per user (no leakage)."""
    rng = np.random.default_rng(random_state)
    train_indices: list[int] = []
    test_indices: list[int] = []

    for _, group in ratings.groupby("userId"):
        idxs = group.index.to_numpy().copy()
        if len(idxs) < 2:
            train_indices.extend(idxs.tolist())
            continue
        rng.shuffle(idxs)
        n_test = max(1, int(round(len(idxs) * test_size)))
        n_test = min(n_test, len(idxs) - 1)
        test_indices.extend(idxs[:n_test].tolist())
        train_indices.extend(idxs[n_test:].tolist())

    train = ratings.loc[train_indices].reset_index(drop=True)
    test = ratings.loc[test_indices].reset_index(drop=True)
    return train, test


def precision_at_k(recommended: list[int], relevant: set[int], k: int = 10) -> float:
    """Compute Precision@K for a single ranked recommendation list."""
    if k <= 0:
        return 0.0
    top_k = recommended[:k]
    if not top_k:
        return 0.0
    hits = sum(1 for item in top_k if item in relevant)
    return hits / k


def recall_at_k(recommended: list[int], relevant: set[int], k: int = 10) -> float:
    """Compute Recall@K for a single ranked recommendation list."""
    if k <= 0 or not relevant:
        return 0.0
    top_k = recommended[:k]
    hits = sum(1 for item in top_k if item in relevant)
    return hits / len(relevant)
