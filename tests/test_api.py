import pytest
from fastapi.testclient import TestClient

from api.main import app
from api.posters import PosterCache
from api.settings import get_tmdb_api_key


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def test_health_endpoint(client):
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok"}


def test_genres_endpoint(client):
    res = client.get("/genres")
    assert res.status_code == 200
    genres = res.json()["genres"]
    assert "Action" in genres
    assert "Sci-Fi" in genres


def test_featured_endpoint(client):
    res = client.get("/featured", params={"limit": 6})
    assert res.status_code == 200
    results = res.json()["results"]
    assert len(results) == 6
    assert results[0]["clean_title"] == "The Shawshank Redemption"


def test_search_movies_matrix_variants(client):
    for query in ("matrix", "The Matrix"):
        res = client.get("/movies", params={"q": query, "limit": 5})
        assert res.status_code == 200
        results = res.json()["results"]
        assert len(results) >= 1
        assert results[0]["clean_title"] == "The Matrix"
        assert results[0]["tmdbId"] == 603


def test_recommendations_all_models_and_genre_filter(client):
    for model in ("hybrid", "content", "collaborative"):
        res = client.get(
            "/recommendations",
            params={"movie_id": 2571, "model": model, "weight": 0.3, "limit": 5},
        )
        assert res.status_code == 200
        payload = res.json()
        assert payload["movie"]["movieId"] == 2571
        assert len(payload["results"]) == 5
        assert 2571 not in [m["movieId"] for m in payload["results"]]
        assert all(m.get("reason") for m in payload["results"])

    filtered = client.get(
        "/recommendations",
        params={"movie_id": 2571, "model": "hybrid", "genres": "Sci-Fi", "limit": 5},
    )
    assert filtered.status_code == 200
    for item in filtered.json()["results"]:
        assert "Sci-Fi" in item["genres"]


def test_recommendations_error_states(client):
    missing = client.get("/recommendations")
    assert missing.status_code == 400

    bad_model = client.get("/recommendations", params={"movie_id": 2571, "model": "unknown"})
    assert bad_model.status_code == 400

    not_found = client.get("/recommendations", params={"title": "The Matrx"})
    assert not_found.status_code == 404
    assert "The Matrix" in not_found.json()["detail"]["suggestions"]


def test_poster_cache_deduplicates_calls(monkeypatch, tmp_path):
    calls = []

    def fake_fetch(tmdb_id, api_key):
        calls.append(tmdb_id)
        return {
            "poster_url": f"https://image.tmdb.org/t/p/w500/{tmdb_id}.jpg",
            "backdrop_url": f"https://image.tmdb.org/t/p/w1280/{tmdb_id}_bg.jpg",
        }

    monkeypatch.setattr("api.posters.fetch_movie_images", fake_fetch)
    empty_index = tmp_path / "empty_tmdb_images.json"
    cache = PosterCache(ttl_seconds=60, static_index_path=empty_index)
    first = cache.get_images(603, "test-key")
    second = cache.get_poster_url(603, "test-key")
    assert first["poster_url"] == second == "https://image.tmdb.org/t/p/w500/603.jpg"
    assert first["backdrop_url"] == "https://image.tmdb.org/t/p/w1280/603_bg.jpg"
    assert len(calls) == 1


def test_poster_cache_reads_static_index_first(monkeypatch, tmp_path):
    import json

    calls = []

    def fake_fetch(tmdb_id, api_key):
        calls.append(tmdb_id)
        return {"poster_url": None, "backdrop_url": None}

    monkeypatch.setattr("api.posters.fetch_movie_images", fake_fetch)
    index_path = tmp_path / "tmdb_images.json"
    index_path.write_text(
        json.dumps({"278": {"p": "/shawshank.jpg", "b": "/shawshank_bg.jpg"}}),
        encoding="utf-8",
    )
    cache = PosterCache(ttl_seconds=60, static_index_path=index_path)
    img = cache.get_images(278, "test-key")
    assert img["poster_path"] == "/shawshank.jpg"
    assert img["backdrop_path"] == "/shawshank_bg.jpg"
    assert len(calls) == 0


def test_get_tmdb_api_key_prefers_env(monkeypatch, tmp_path):
    secrets = tmp_path / "secrets.toml"
    secrets.write_text('TMDB_API_KEY = "from-file"\n', encoding="utf-8")
    monkeypatch.delenv("TMDB_API_KEY", raising=False)
    assert get_tmdb_api_key(secrets_path=secrets) == "from-file"

    monkeypatch.setenv("TMDB_API_KEY", "from-env")
    assert get_tmdb_api_key(secrets_path=secrets) == "from-env"
