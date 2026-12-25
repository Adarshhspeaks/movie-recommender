import pandas as pd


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
