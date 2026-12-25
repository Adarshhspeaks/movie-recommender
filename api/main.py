from contextlib import asynccontextmanager

from fastapi import FastAPI

from api.settings import get_tmdb_api_key
from src.bootstrap import ensure_data_and_models
from src.collaborative import load_collaborative_model
from src.content import load_content_model
from src.tmdb import load_tmdb_links


@asynccontextmanager
async def lifespan(app: FastAPI):
    ensure_data_and_models()
    content_model = load_content_model()
    collab_model = load_collaborative_model()
    movies = content_model["movies"]

    app.state.content_model = content_model
    app.state.collab_model = collab_model
    app.state.movies = movies
    app.state.tmdb_links = load_tmdb_links()
    app.state.tmdb_api_key = get_tmdb_api_key()
    app.state.genres = sorted({g for gs in movies["genres_list"] for g in gs})
    yield


app = FastAPI(
    title="Movie Recommender API",
    version="1.0.0",
    description="Content-based, collaborative, and hybrid movie recommendations.",
    lifespan=lifespan,
)


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}
