import pandas as pd


def build_user_item_matrix(ratings: pd.DataFrame) -> pd.DataFrame:
    """Build a user-by-movie rating pivot table filled with zeros for missing ratings."""
    return ratings.pivot_table(
        index="userId",
        columns="movieId",
        values="rating",
        fill_value=0.0,
    )
