import pandas as pd

from src.fetch_tmdb_catalog import (
    cap_catalog_df,
    extract_movie_record,
    get_min_votes,
    load_cached_record,
    save_cached_record,
)


def test_get_min_votes_thresholds():
    # Lower thresholds for Indian languages and current year (2026)
    assert get_min_votes("hi", 2026, current_year=2026) < get_min_votes("en", 2026, current_year=2026)
    assert get_min_votes("hi", 2026, current_year=2026) < get_min_votes("hi", 2010, current_year=2026)
    assert get_min_votes("or", 2010, current_year=2026) < get_min_votes("hi", 2010, current_year=2026)
    assert get_min_votes("en", 2026, current_year=2026) < get_min_votes("en", 2020, current_year=2026)


def test_extract_movie_record_skips_unreleased():
    future = {
        "id": 999999,
        "title": "Future Film",
        "release_date": "2027-05-01",
    }
    assert extract_movie_record(future, today_iso="2026-12-27") is None


def test_extract_movie_record_fields():
    payload = {
        "id": 20453,
        "title": "3 Idiots",
        "release_date": "2009-12-23",
        "original_language": "hi",
        "genres": [{"name": "Drama"}, {"name": "Comedy"}],
        "keywords": {"keywords": [{"name": "college"}, {"name": "friendship"}]},
        "credits": {
            "cast": [{"name": "Aamir Khan"}, {"name": "R. Madhavan"}],
            "crew": [{"job": "Director", "name": "Rajkumar Hirani"}],
        },
        "overview": "Two friends search for their lost companion.",
        "poster_path": "/poster.jpg",
        "backdrop_path": "/backdrop.jpg",
        "vote_count": 2400,
        "vote_average": 8.0,
        "popularity": 42.5,
    }
    rec = extract_movie_record(payload, today_iso="2026-12-27")
    assert rec["tmdbId"] == 20453
    assert rec["year"] == 2009
    assert rec["language"] == "hi"
    assert rec["genres"] == "Drama|Comedy"
    assert "college" in rec["keywords"]
    assert "Aamir Khan" in rec["cast"]
    assert rec["director"] == "Rajkumar Hirani"
    assert rec["poster_path"] == "/poster.jpg"


def test_cap_catalog_balances_indian_and_english():
    rows = [
        {"tmdbId": i, "language": "hi", "vote_count": 100 - i, "popularity": 10}
        for i in range(6)
    ] + [
        {"tmdbId": 100 + i, "language": "en", "vote_count": 1000 - i, "popularity": 10}
        for i in range(6)
    ]
    capped = cap_catalog_df(pd.DataFrame(rows), max_films=6)
    assert len(capped) == 6
    assert (capped["language"] == "hi").sum() == 3
    assert (capped["language"] == "en").sum() == 3


def test_cache_roundtrip(tmp_path):
    rec = {"tmdbId": 20453, "title": "3 Idiots"}
    save_cached_record(rec, cache_dir=tmp_path)
    loaded = load_cached_record(20453, cache_dir=tmp_path)
    assert loaded == rec
