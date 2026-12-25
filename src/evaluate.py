import numpy as np
import pandas as pd

from src.collaborative import build_collaborative_model, query_item_knn
from src.content import build_content_model, compute_similarity_matrix
from src.data import load_ratings, prepare_movies
from src.hybrid import normalize_scores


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


def _rank_unseen_from_scores(
    score_map: dict[int, float],
    seen: set[int],
    k: int = 10,
) -> list[int]:
    filtered = [(mid, sc) for mid, sc in score_map.items() if mid not in seen]
    filtered.sort(key=lambda pair: pair[1], reverse=True)
    return [mid for mid, _ in filtered[:k]]


def evaluate_models(
    movies: pd.DataFrame | None = None,
    ratings: pd.DataFrame | None = None,
    k: int = 10,
    min_relevant_rating: float = 4.0,
    test_size: float = 0.2,
    random_state: int = 42,
    pool_size: int = 100,
) -> pd.DataFrame:
    """Compare Popularity, Content, Collaborative, and Hybrid models on held-out test data."""
    if movies is None:
        movies = prepare_movies()
    if ratings is None:
        ratings = load_ratings()

    train, test = train_test_split_ratings(
        ratings, test_size=test_size, random_state=random_state
    )

    content_model = build_content_model(movies)
    sim_matrix = compute_similarity_matrix(content_model["tfidf_matrix"])
    content_movie_ids = content_model["movies"]["movieId"].astype(int).tolist()
    content_id_to_idx = {mid: i for i, mid in enumerate(content_movie_ids)}

    collab_model = build_collaborative_model(
        train, movies, min_movie_ratings=10, min_user_ratings=20, n_neighbors=pool_size
    )
    collab_movie_ids = collab_model["movie_ids"]
    collab_id_to_idx = {mid: i for i, mid in enumerate(collab_movie_ids)}

    pop_order = (
        train.groupby("movieId")["rating"]
        .count()
        .sort_values(ascending=False)
        .index.astype(int)
        .tolist()
    )

    train_seen = train.groupby("userId")["movieId"].apply(set).to_dict()
    train_liked = (
        train[train["rating"] >= min_relevant_rating]
        .sort_values(["userId", "rating", "timestamp"], ascending=[True, False, False])
        .groupby("userId")
    )
    test_relevant = (
        test[test["rating"] >= min_relevant_rating]
        .groupby("userId")["movieId"]
        .apply(set)
        .to_dict()
    )

    model_names = [
        "Popularity",
        "Content (TF-IDF)",
        "Collaborative (Item-KNN)",
        "Hybrid (w=0.3)",
        "Hybrid (w=0.5)",
        "Hybrid (w=0.7)",
    ]
    precision_scores: dict[str, list[float]] = {name: [] for name in model_names}
    recall_scores: dict[str, list[float]] = {name: [] for name in model_names}

    evaluated_users = 0
    for user_id, group in train_liked:
        relevant = test_relevant.get(user_id)
        if not relevant:
            continue
        seed_id = int(group.iloc[0]["movieId"])
        if seed_id not in content_id_to_idx:
            continue
        seen = train_seen.get(user_id, set()) | {seed_id}

        # Popularity
        pop_recs = [mid for mid in pop_order if mid not in seen][:k]

        # Content
        c_idx = content_id_to_idx[seed_id]
        c_sims = sim_matrix[c_idx].copy()
        c_sims[c_idx] = -1.0
        c_top = np.argsort(c_sims)[::-1][: pool_size + len(seen)]
        c_map = {
            content_movie_ids[i]: float(c_sims[i])
            for i in c_top
            if content_movie_ids[i] not in seen
        }
        content_recs = _rank_unseen_from_scores(c_map, seen, k=k)

        # Collaborative
        k_map: dict[int, float] = {}
        if seed_id in collab_id_to_idx:
            k_idx = collab_id_to_idx[seed_id]
            nbrs, sims = query_item_knn(
                collab_model["knn"], k_idx, n_neighbors=min(pool_size + len(seen), len(collab_movie_ids) - 1)
            )
            k_map = {
                collab_movie_ids[i]: float(s)
                for i, s in zip(nbrs, sims)
                if collab_movie_ids[i] not in seen
            }
        collab_recs = _rank_unseen_from_scores(k_map, seen, k=k)

        # Normalized union for hybrid
        c_norm = normalize_scores(pd.Series(c_map, dtype=float)).to_dict() if c_map else {}
        k_norm = normalize_scores(pd.Series(k_map, dtype=float)).to_dict() if k_map else {}
        all_candidates = set(c_norm.keys()) | set(k_norm.keys())

        recs_by_model = {
            "Popularity": pop_recs,
            "Content (TF-IDF)": content_recs,
            "Collaborative (Item-KNN)": collab_recs,
        }
        for w, label in ((0.3, "Hybrid (w=0.3)"), (0.5, "Hybrid (w=0.5)"), (0.7, "Hybrid (w=0.7)")):
            blended = {
                mid: w * c_norm.get(mid, 0.0) + (1.0 - w) * k_norm.get(mid, 0.0)
                for mid in all_candidates
            }
            recs_by_model[label] = _rank_unseen_from_scores(blended, seen, k=k)

        for name in model_names:
            precision_scores[name].append(precision_at_k(recs_by_model[name], relevant, k=k))
            recall_scores[name].append(recall_at_k(recs_by_model[name], relevant, k=k))
        evaluated_users += 1

    rows = []
    for name in model_names:
        rows.append(
            {
                "model": name,
                f"precision@{k}": float(np.mean(precision_scores[name])),
                f"recall@{k}": float(np.mean(recall_scores[name])),
                "users_evaluated": evaluated_users,
            }
        )
    return pd.DataFrame(rows)


if __name__ == "__main__":
    results = evaluate_models(k=10)
    print(results.to_string(index=False))
