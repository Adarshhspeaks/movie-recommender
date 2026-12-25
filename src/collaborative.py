import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix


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
