import pandas as pd
import pytest

from src.collaborative import (
    build_collaborative_model,
    build_user_item_matrix,
    compute_weighted_ratings,
    filter_inactive_users,
    filter_rare_movies,
    fit_item_knn,
    get_popular_movies,
    load_collaborative_model,
    query_item_knn,
    recommend_similar_movies,
    save_collaborative_model,
    to_sparse_matrix,
)


@pytest.fixture
def sample_movies() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {"movieId": 1, "title": "Movie A (2000)", "clean_title": "Movie A", "year": 2000},
            {"movieId": 2, "title": "Movie B (2001)", "clean_title": "Movie B", "year": 2001},
            {"movieId": 3, "title": "Movie C (2002)", "clean_title": "Movie C", "year": 2002},
            {"movieId": 4, "title": "Rare Movie (2003)", "clean_title": "Rare Movie", "year": 2003},
        ]
    )


@pytest.fixture
def sample_ratings() -> pd.DataFrame:
    rows = [
        # Users 1, 2, 3 love Movie A and Movie B together
        (1, 1, 5.0), (1, 2, 5.0), (1, 3, 1.0),
        (2, 1, 4.5), (2, 2, 4.5), (2, 3, 1.5),
        (3, 1, 5.0), (3, 2, 4.0), (3, 3, 2.0),
        # User 4 prefers Movie C and also rated rare movie 4 once
        (4, 3, 5.0), (4, 4, 5.0),
    ]
    return pd.DataFrame(rows, columns=["userId", "movieId", "rating"])


def test_build_user_item_matrix(sample_ratings):
    mat = build_user_item_matrix(sample_ratings)
    assert mat.shape == (4, 4)
    assert mat.loc[1, 4] == 0.0
    assert mat.loc[1, 1] == 5.0


def test_filter_rare_movies_and_inactive_users(sample_ratings):
    no_rare = filter_rare_movies(sample_ratings, min_movie_ratings=2)
    assert 4 not in no_rare["movieId"].values
    assert set(no_rare["movieId"].unique()) == {1, 2, 3}

    active = filter_inactive_users(no_rare, min_user_ratings=2)
    assert 4 not in active["userId"].values
    assert set(active["userId"].unique()) == {1, 2, 3}


def test_sparse_matrix_and_item_knn(sample_ratings):
    filtered = filter_inactive_users(filter_rare_movies(sample_ratings, 2), 2)
    user_item = build_user_item_matrix(filtered)
    item_user, movie_ids, user_ids = to_sparse_matrix(user_item)
    assert item_user.shape == (3, 3)
    assert len(movie_ids) == 3
    assert len(user_ids) == 3

    knn = fit_item_knn(item_user, n_neighbors=2)
    idx_a = movie_ids.index(1)
    nbrs, sims = query_item_knn(knn, idx_a, n_neighbors=2)
    assert idx_a not in nbrs
    assert movie_ids[nbrs[0]] == 2
    assert sims[0] > sims[1]


def test_recommend_similar_movies(sample_ratings, sample_movies):
    model = build_collaborative_model(
        sample_ratings, sample_movies, min_movie_ratings=2, min_user_ratings=2, n_neighbors=2
    )
    recs = recommend_similar_movies(1, model["knn"], model["movie_ids"], sample_movies, top_n=2)
    assert len(recs) == 2
    assert 1 not in recs["movieId"].values
    assert recs.iloc[0]["movieId"] == 2
    assert recs["score"].is_monotonic_decreasing

    missing = recommend_similar_movies(999, model["knn"], model["movie_ids"], sample_movies)
    assert missing.empty


def test_popularity_fallback_and_weighted_rating(sample_ratings, sample_movies):
    popular = get_popular_movies(sample_ratings, sample_movies, top_n=3)
    assert len(popular) == 3
    assert 4 not in popular["movieId"].values
    assert popular.iloc[0]["rating_count"] == 4

    weighted = compute_weighted_ratings(sample_ratings, sample_movies, min_votes=2, top_n=4)
    # Single 5.0 vote (movie 4) should be pulled down below movie 1 with 3 high votes
    assert weighted.iloc[0]["movieId"] == 1
    assert weighted.loc[weighted["movieId"] == 4, "weighted_rating"].iloc[0] < 5.0


def test_save_and_load_collaborative_model(sample_ratings, sample_movies, tmp_path):
    model = build_collaborative_model(
        sample_ratings, sample_movies, min_movie_ratings=2, min_user_ratings=2, n_neighbors=2
    )
    path = tmp_path / "collaborative_model.pkl"
    saved = save_collaborative_model(model, path=path)
    assert saved.exists()

    loaded = load_collaborative_model(path=saved)
    recs = recommend_similar_movies(1, loaded["knn"], loaded["movie_ids"], sample_movies, top_n=1)
    assert recs.iloc[0]["movieId"] == 2
