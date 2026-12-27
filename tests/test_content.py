import numpy as np
import pandas as pd
import pytest

from src.content import (
    MovieNotFoundError,
    build_content_model,
    build_text_features,
    build_title_index,
    compute_similarity_matrix,
    fit_tfidf,
    get_title_matches,
    load_content_model,
    lookup_movie,
    recommend_similar,
    save_content_model,
    search_titles,
)


@pytest.fixture
def sample_movies() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "movieId": 2571,
                "title": "Matrix, The (1999)",
                "clean_title": "The Matrix",
                "year": 1999,
                "genres": "Action|Sci-Fi|Thriller",
                "genres_list": ["Action", "Sci-Fi", "Thriller"],
                "tags": "cyberpunk virtual reality simulated reality",
            },
            {
                "movieId": 6365,
                "title": "Matrix Reloaded, The (2003)",
                "clean_title": "The Matrix Reloaded",
                "year": 2003,
                "genres": "Action|Adventure|Sci-Fi|Thriller",
                "genres_list": ["Action", "Adventure", "Sci-Fi", "Thriller"],
                "tags": "cyberpunk sequel virtual reality",
            },
            {
                "movieId": 1,
                "title": "Toy Story (1995)",
                "clean_title": "Toy Story",
                "year": 1995,
                "genres": "Adventure|Animation|Children|Comedy|Fantasy",
                "genres_list": ["Adventure", "Animation", "Children", "Comedy", "Fantasy"],
                "tags": "pixar fun toys",
            },
            {
                "movieId": 1203,
                "title": "12 Angry Men (1957)",
                "clean_title": "12 Angry Men",
                "year": 1957,
                "genres": "Drama",
                "genres_list": ["Drama"],
                "tags": "courtroom jury classic",
            },
            {
                "movieId": 77846,
                "title": "12 Angry Men (1997)",
                "clean_title": "12 Angry Men",
                "year": 1997,
                "genres": "Crime|Drama",
                "genres_list": ["Crime", "Drama"],
                "tags": "courtroom jury remake",
            },
            {
                "movieId": 838,
                "title": "Emma (1996)",
                "clean_title": "Emma",
                "year": 1996,
                "genres": "Comedy|Drama|Romance",
                "genres_list": ["Comedy", "Drama", "Romance"],
                "tags": "jane austen",
            },
            {
                "movieId": 26958,
                "title": "Emma (1996)",
                "clean_title": "Emma",
                "year": 1996,
                "genres": "Romance",
                "genres_list": ["Romance"],
                "tags": "period drama",
            },
        ]
    )


def test_build_text_features(sample_movies):
    features = build_text_features(sample_movies)
    assert len(features) == len(sample_movies)
    assert "action" in features.iloc[0]
    assert "scifi" in features.iloc[0]
    assert "cyberpunk" in features.iloc[0]


def test_tfidf_and_similarity_matrix(sample_movies):
    _, matrix = fit_tfidf(build_text_features(sample_movies))
    sim = compute_similarity_matrix(matrix)
    assert sim.shape == (len(sample_movies), len(sample_movies))
    assert np.isclose(np.diag(sim), 1.0).all()
    assert sim.min() >= 0.0
    assert sim.max() <= 1.0001


def test_duplicate_title_handling(sample_movies):
    idx = build_title_index(sample_movies)

    # Remake duplicates share clean_title across different years
    angry_matches = get_title_matches("12 Angry Men", sample_movies, idx)
    assert len(angry_matches) == 2
    assert sample_movies.iloc[lookup_movie("12 Angry Men", sample_movies, idx, year=1957)]["movieId"] == 1203
    assert sample_movies.iloc[lookup_movie("12 Angry Men", sample_movies, idx, year=1997)]["movieId"] == 77846

    # Identical raw title duplicates disambiguated by movieId
    emma_matches = get_title_matches("Emma (1996)", sample_movies, idx)
    assert len(emma_matches) == 2
    assert sample_movies.iloc[lookup_movie("Emma (1996)", sample_movies, idx, movie_id=838)]["movieId"] == 838
    assert sample_movies.iloc[lookup_movie("Emma (1996)", sample_movies, idx, movie_id=26958)]["movieId"] == 26958


def test_recommend_similar_top_n_and_excludes_input(sample_movies):
    model = build_content_model(sample_movies)
    sim = compute_similarity_matrix(model["tfidf_matrix"])
    recs = recommend_similar("The Matrix", model["movies"], sim, top_n=3, title_index=model["title_index"])
    assert len(recs) == 3
    assert 2571 not in recs["movieId"].values
    assert recs.iloc[0]["clean_title"] == "The Matrix Reloaded"
    assert recs["score"].is_monotonic_decreasing


def test_fuzzy_search_matrix_variants(sample_movies):
    lower_hits = search_titles("matrix", sample_movies, n=3)
    exact_hits = search_titles("The Matrix", sample_movies, n=3)
    typo_hits = search_titles("The Matrx", sample_movies, n=3)

    assert lower_hits[0] == "The Matrix"
    assert exact_hits[0] == "The Matrix"
    assert "The Matrix" in typo_hits


def test_unknown_title_handling(sample_movies):
    model = build_content_model(sample_movies)
    sim = compute_similarity_matrix(model["tfidf_matrix"])

    with pytest.raises(MovieNotFoundError) as exc_info:
        recommend_similar("The Matrx", model["movies"], sim, title_index=model["title_index"])
    assert "The Matrix" in exc_info.value.suggestions

    empty = recommend_similar(
        "Nonexistent Movie 99999",
        model["movies"],
        sim,
        title_index=model["title_index"],
        raise_on_missing=False,
    )
    assert empty.empty


def test_save_and_load_content_model(sample_movies, tmp_path):
    model = build_content_model(sample_movies)
    path = tmp_path / "content_model.pkl"
    saved = save_content_model(model, path=path)
    assert saved.exists()

    loaded = load_content_model(path=saved)
    assert "similarity_matrix" in loaded
    assert loaded["similarity_matrix"].shape == (len(sample_movies), len(sample_movies))
    recs = recommend_similar(
        "The Matrix",
        loaded["movies"],
        loaded["similarity_matrix"],
        top_n=2,
        title_index=loaded["title_index"],
    )
    assert recs.iloc[0]["clean_title"] == "The Matrix Reloaded"


def test_merge_tmdb_catalog_deduplicates_and_marks_unrated():
    from src.data import merge_tmdb_catalog

    ml_movies = pd.DataFrame(
        [
            {
                "movieId": 2571,
                "title": "Matrix, The (1999)",
                "clean_title": "The Matrix",
                "year": 1999,
                "genres": "Action|Sci-Fi",
                "genres_list": ["Action", "Sci-Fi"],
                "tags": "cyberpunk",
            }
        ]
    )
    links = pd.DataFrame([{"movieId": 2571, "tmdbId": 603}])
    tmdb = pd.DataFrame(
        [
            {
                "tmdbId": 603,
                "title": "The Matrix",
                "year": 1999,
                "genres": "Action|Science Fiction",
                "keywords": "simulated reality",
                "cast": "Keanu Reeves",
                "director": "Lana Wachowski",
                "overview": "A hacker discovers reality is a simulation.",
                "language": "en",
                "poster_path": "/m.jpg",
                "backdrop_path": "/mb.jpg",
                "release_date": "1999-03-31",
                "vote_average": 8.2,
                "vote_count": 25000,
            },
            {
                "tmdbId": 20453,
                "title": "3 Idiots",
                "year": 2009,
                "genres": "Drama|Comedy",
                "keywords": "college friendship",
                "cast": "Aamir Khan",
                "director": "Rajkumar Hirani",
                "overview": "Two friends search for their lost companion.",
                "language": "hi",
                "poster_path": "/3i.jpg",
                "backdrop_path": "/3ib.jpg",
                "release_date": "2009-12-23",
                "vote_average": 8.0,
                "vote_count": 2400,
            },
        ]
    )
    merged = merge_tmdb_catalog(ml_movies, tmdb, links=links)
    assert len(merged) == 2
    matrix_row = merged.loc[merged["tmdbId"] == 603].iloc[0]
    assert matrix_row["movieId"] == 2571
    assert bool(matrix_row["has_ratings"]) is True
    assert matrix_row["director"] == "Lana Wachowski"

    idiots_row = merged.loc[merged["tmdbId"] == 20453].iloc[0]
    assert bool(idiots_row["has_ratings"]) is False
    assert idiots_row["language"] == "hi"
    feats = build_text_features(merged)
    assert "aamir khan" in feats.iloc[1]
    assert "rajkumar hirani" in feats.iloc[1]
