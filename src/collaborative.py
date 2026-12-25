import pickle
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix, diags

from src.config import MODEL_DIR


def build_user_item_matrix(ratings: pd.DataFrame) -> pd.DataFrame:
    """Build a user-by-movie rating pivot table filled with zeros for missing ratings."""
    return ratings.pivot_table(
        index="userId",
        columns="movieId",
        values="rating",
        fill_value=0.0,
    )


def filter_rare_movies(ratings: pd.DataFrame, min_movie_ratings: int = 10) -> pd.DataFrame:
    """Keep only movies with at least `min_movie_ratings` ratings."""
    counts = ratings.groupby("movieId")["rating"].count()
    valid_movies = counts[counts >= min_movie_ratings].index
    return ratings[ratings["movieId"].isin(valid_movies)].reset_index(drop=True)


def filter_inactive_users(ratings: pd.DataFrame, min_user_ratings: int = 20) -> pd.DataFrame:
    """Keep only users with at least `min_user_ratings` ratings."""
    counts = ratings.groupby("userId")["rating"].count()
    valid_users = counts[counts >= min_user_ratings].index
    return ratings[ratings["userId"].isin(valid_users)].reset_index(drop=True)


def to_sparse_matrix(user_item: pd.DataFrame) -> tuple[csr_matrix, list[int], list[int]]:
    """Convert a user-by-movie DataFrame into an item-by-user CSR sparse matrix."""
    item_user = csr_matrix(user_item.to_numpy(dtype=np.float32).T)
    movie_ids = [int(mid) for mid in user_item.columns.tolist()]
    user_ids = [int(uid) for uid in user_item.index.tolist()]
    return item_user, movie_ids, user_ids


def fit_item_knn(item_user: csr_matrix, n_neighbors: int = 20) -> dict:
    """Fit an exact cosine item-based KNN index on a sparse item-by-user matrix.

    Uses L2-normalized CSR matrix products (equivalent to brute-force cosine
    NearestNeighbors) so it stays fast and avoids blocked sklearn C extensions
    on restricted Windows environments.
    """
    row_norms = np.sqrt(np.asarray(item_user.multiply(item_user).sum(axis=1)).ravel())
    inv_norms = np.divide(
        1.0,
        row_norms,
        out=np.zeros_like(row_norms, dtype=np.float32),
        where=row_norms > 0,
    )
    item_norm = diags(inv_norms) @ item_user
    return {
        "item_norm": item_norm.tocsr(),
        "n_neighbors": n_neighbors,
    }


def query_item_knn(
    knn: dict,
    item_idx: int,
    n_neighbors: int | None = None,
) -> tuple[np.ndarray, np.ndarray]:
    """Return top-k neighbor indices and cosine similarities (excluding item_idx)."""
    item_norm: csr_matrix = knn["item_norm"]
    k = n_neighbors if n_neighbors is not None else knn["n_neighbors"]
    k = max(0, min(k, item_norm.shape[0] - 1))
    if k == 0:
        return np.array([], dtype=int), np.array([], dtype=np.float32)
    sims = (item_norm @ item_norm[item_idx].T).toarray().ravel().astype(np.float32)
    sims[item_idx] = -1.0
    top_indices = np.argsort(sims)[::-1][:k]
    return top_indices, sims[top_indices]


def recommend_similar_movies(
    movie_id: int,
    knn: dict,
    movie_ids: list[int],
    movies: pd.DataFrame,
    top_n: int = 10,
) -> pd.DataFrame:
    """Return top-N collaboratively similar movies for a given movieId."""
    id_to_idx = {mid: i for i, mid in enumerate(movie_ids)}
    if movie_id not in id_to_idx:
        return movies.iloc[0:0].assign(score=pd.Series(dtype=float))
    nbr_indices, sims = query_item_knn(knn, id_to_idx[movie_id], n_neighbors=top_n)
    nbr_movie_ids = [movie_ids[i] for i in nbr_indices]
    score_map = {mid: float(s) for mid, s in zip(nbr_movie_ids, sims)}
    recs = movies[movies["movieId"].isin(nbr_movie_ids)].copy()
    recs["score"] = recs["movieId"].map(score_map)
    return recs.sort_values("score", ascending=False).reset_index(drop=True)


def get_popular_movies(
    ratings: pd.DataFrame,
    movies: pd.DataFrame,
    top_n: int = 10,
) -> pd.DataFrame:
    """Return top-N most rated movies as a cold-start popularity fallback."""
    stats = (
        ratings.groupby("movieId")["rating"]
        .agg(rating_count="count", mean_rating="mean")
        .reset_index()
    )
    merged = movies.merge(stats, on="movieId", how="inner")
    merged = merged.sort_values(
        ["rating_count", "mean_rating"], ascending=[False, False]
    )
    return merged.head(top_n).reset_index(drop=True)


def compute_weighted_ratings(
    ratings: pd.DataFrame,
    movies: pd.DataFrame,
    min_votes: float | None = None,
    quantile: float = 0.8,
    top_n: int | None = None,
) -> pd.DataFrame:
    """Rank movies using IMDb Bayesian weighted rating."""
    stats = (
        ratings.groupby("movieId")["rating"]
        .agg(rating_count="count", mean_rating="mean")
        .reset_index()
    )
    global_mean = float(ratings["rating"].mean())
    m = float(stats["rating_count"].quantile(quantile)) if min_votes is None else float(min_votes)
    v = stats["rating_count"]
    r = stats["mean_rating"]
    stats["weighted_rating"] = (v / (v + m)) * r + (m / (v + m)) * global_mean
    merged = movies.merge(stats, on="movieId", how="inner")
    merged = merged.sort_values("weighted_rating", ascending=False).reset_index(drop=True)
    if top_n is not None:
        return merged.head(top_n).reset_index(drop=True)
    return merged


def build_collaborative_model(
    ratings: pd.DataFrame,
    movies: pd.DataFrame,
    min_movie_ratings: int = 10,
    min_user_ratings: int = 20,
    n_neighbors: int = 20,
) -> dict:
    """Build all artifacts for the item-based collaborative recommender."""
    filtered = filter_rare_movies(ratings, min_movie_ratings=min_movie_ratings)
    filtered = filter_inactive_users(filtered, min_user_ratings=min_user_ratings)
    user_item = build_user_item_matrix(filtered)
    item_user, movie_ids, user_ids = to_sparse_matrix(user_item)
    knn = fit_item_knn(item_user, n_neighbors=n_neighbors)
    weighted = compute_weighted_ratings(ratings, movies)
    return {
        "knn": knn,
        "movie_ids": movie_ids,
        "user_ids": user_ids,
        "weighted_ratings": weighted,
        "min_movie_ratings": min_movie_ratings,
        "min_user_ratings": min_user_ratings,
    }


def save_collaborative_model(
    model: dict,
    path: Path = MODEL_DIR / "collaborative_model.pkl",
) -> Path:
    """Persist the collaborative model artifacts to disk."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "wb") as f:
        pickle.dump(model, f)
    return path


def load_collaborative_model(
    path: Path = MODEL_DIR / "collaborative_model.pkl",
) -> dict:
    """Load the collaborative model artifacts from disk."""
    with open(path, "rb") as f:
        return pickle.load(f)
