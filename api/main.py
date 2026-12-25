from contextlib import asynccontextmanager

import pandas as pd
from fastapi import FastAPI, Query, Request

from api.settings import get_tmdb_api_key
from src.bootstrap import ensure_data_and_models
from src.collaborative import load_collaborative_model
from src.content import load_content_model, search_titles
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


@app.get("/genres")
def list_genres(request: Request) -> dict[str, list[str]]:
    return {"genres": request.app.state.genres}


@app.get("/movies")
def search_movies(
    request: Request,
    q: str = Query("", min_length=0, description="Movie title search query"),
    limit: int = Query(10, ge=1, le=50),
) -> dict:
    movies: pd.DataFrame = request.app.state.movies
    tmdb_links: dict[int, int] = request.app.state.tmdb_links
    query = q.strip()
    if not query:
        subset = movies.head(limit)
    else:
        matched_titles = search_titles(query, movies, n=limit)
        if not matched_titles:
            return {"query": query, "results": []}
        lower_order = {t.lower(): idx for idx, t in enumerate(matched_titles)}
        mask = movies["clean_title"].str.lower().isin(lower_order)
        subset = movies[mask].copy()
        subset["_rank"] = subset["clean_title"].str.lower().map(lower_order)
        subset = subset.sort_values(["_rank", "year"], ascending=[True, False]).head(limit)

    results = []
    for row in subset.itertuples(index=False):
        mid = int(row.movieId)
        results.append(
            {
                "movieId": mid,
                "title": row.title,
                "clean_title": row.clean_title,
                "year": int(row.year) if pd.notna(row.year) else None,
                "genres": list(row.genres_list),
                "tmdbId": tmdb_links.get(mid),
            }
        )
    return {"query": query, "results": results}
