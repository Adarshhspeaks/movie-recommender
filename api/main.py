import os
from contextlib import asynccontextmanager

import pandas as pd
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware

from api.posters import PosterCache
from api.settings import get_tmdb_api_key
from src.bootstrap import ensure_data_and_models
from src.collaborative import load_collaborative_model, recommend_similar_movies
from src.content import (
    load_content_model,
    lookup_movie,
    recommend_similar,
    search_titles,
)
from src.hybrid import recommend_hybrid
from src.tmdb import load_tmdb_links


@asynccontextmanager
async def lifespan(app: FastAPI):
    ensure_data_and_models()
    content_model = load_content_model(with_similarity=False)
    collab_model = load_collaborative_model()
    movies = content_model["movies"]

    app.state.content_model = content_model
    app.state.collab_model = collab_model
    app.state.movies = movies
    app.state.tmdb_links = load_tmdb_links()
    app.state.tmdb_api_key = get_tmdb_api_key()
    app.state.poster_cache = PosterCache()
    app.state.genres = sorted({g for gs in movies["genres_list"] for g in gs})
    yield


app = FastAPI(
    title="Movie Recommender API",
    version="1.0.0",
    description="Content-based, collaborative, and hybrid movie recommendations.",
    lifespan=lifespan,
)

DEFAULT_ORIGINS = "http://localhost:5173,http://127.0.0.1:5173"
allowed_origins = [
    origin.strip()
    for origin in os.environ.get("ALLOWED_ORIGINS", DEFAULT_ORIGINS).split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["GET"],
    allow_headers=["*"],
)


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/genres")
def list_genres(request: Request) -> dict[str, list[str]]:
    return {"genres": request.app.state.genres}


@app.get("/featured")
def list_featured(
    request: Request,
    limit: int = Query(12, ge=1, le=24),
) -> dict:
    """Return top-rated popular films from the collaborative weighted rating ranking."""
    collab_model: dict = request.app.state.collab_model
    tmdb_links: dict[int, int] = request.app.state.tmdb_links
    poster_cache: PosterCache = request.app.state.poster_cache
    tmdb_api_key: str | None = request.app.state.tmdb_api_key

    top = collab_model["weighted_ratings"].head(limit).copy()
    top["score"] = top["weighted_rating"]
    results = [
        _serialize_movie(row, tmdb_links, poster_cache, tmdb_api_key)
        for row in top.itertuples(index=False)
    ]
    return {"results": results}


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

    poster_cache: PosterCache = request.app.state.poster_cache
    tmdb_api_key: str | None = request.app.state.tmdb_api_key
    results = [
        _serialize_movie(row, tmdb_links, poster_cache, tmdb_api_key)
        for row in subset.itertuples(index=False)
    ]
    return {"query": query, "results": results}


def _build_reason(target_row, rec_row, model: str, used_fallback: bool = False) -> str:
    """Build a short, honest explanation grounded in real model data."""
    if used_fallback:
        return "Highly rated across MovieLens"
    target_genres = set(target_row["genres_list"])
    rec_genres = [g for g in rec_row.genres_list if g in target_genres]
    target_tags = set(str(target_row["tags"]).split()) if "tags" in target_row else set()
    rec_tags = [t for t in str(getattr(rec_row, "tags", "")).split() if t in target_tags]

    if model == "collaborative":
        return "Similar rating patterns"
    if model == "content":
        if rec_tags:
            return f"Shared tags: {', '.join(rec_tags[:2])}"
        if rec_genres:
            return f"Shares genres: {', '.join(rec_genres[:2])}"
        return "Similar theme & metadata"
    # Hybrid
    collab_score = float(getattr(rec_row, "collab_score", 0.0) or 0.0)
    content_score = float(getattr(rec_row, "content_score", 0.0) or 0.0)
    if collab_score > 0 and content_score > 0 and rec_genres:
        return f"Rating match · {', '.join(rec_genres[:2])}"
    if collab_score > content_score:
        return "Similar rating patterns"
    if rec_genres:
        return f"Shares genres: {', '.join(rec_genres[:2])}"
    return "Similar tags & ratings"


def _serialize_movie(
    row,
    tmdb_links: dict[int, int],
    poster_cache: PosterCache | None = None,
    tmdb_api_key: str | None = None,
    reason: str | None = None,
) -> dict:
    mid = int(row.movieId)
    tmdb_id = tmdb_links.get(mid)
    score = getattr(row, "score", None)
    images = (
        poster_cache.get_images(tmdb_id, tmdb_api_key)
        if poster_cache and tmdb_api_key
        else {"poster_url": None, "backdrop_url": None}
    )
    payload = {
        "movieId": mid,
        "title": row.title,
        "clean_title": row.clean_title,
        "year": int(row.year) if pd.notna(row.year) else None,
        "genres": list(row.genres_list),
        "tmdbId": tmdb_id,
        "poster_url": images["poster_url"],
        "backdrop_url": images["backdrop_url"],
        "score": round(float(score), 4) if score is not None and pd.notna(score) else None,
    }
    if reason is not None:
        payload["reason"] = reason
    return payload


@app.get("/recommendations")
def get_recommendations(
    request: Request,
    movie_id: int | None = Query(None, description="MovieLens movieId"),
    title: str | None = Query(None, description="Movie title (if movie_id omitted)"),
    model: str = Query("hybrid", description="hybrid | content | collaborative"),
    weight: float = Query(0.3, ge=0.0, le=1.0, description="Content weight for hybrid model"),
    genres: str | None = Query(None, description="Comma-separated genres filter"),
    limit: int = Query(10, ge=1, le=50),
) -> dict:
    movies: pd.DataFrame = request.app.state.movies
    content_model: dict = request.app.state.content_model
    collab_model: dict = request.app.state.collab_model
    tmdb_links: dict[int, int] = request.app.state.tmdb_links

    if movie_id is None and not (title and title.strip()):
        raise HTTPException(
            status_code=400,
            detail="Provide either 'movie_id' or 'title'.",
        )
    if model not in {"hybrid", "content", "collaborative"}:
        raise HTTPException(
            status_code=400,
            detail="Invalid model. Choose from: hybrid, content, collaborative.",
        )

    idx = lookup_movie(
        title or "",
        movies,
        title_index=content_model["title_index"],
        movie_id=movie_id,
    )
    if idx is None:
        suggestions = search_titles(title, movies, n=3) if title else []
        raise HTTPException(
            status_code=404,
            detail={
                "message": "Movie not found.",
                "suggestions": suggestions,
            },
        )

    target_row = movies.iloc[idx]
    resolved_id = int(target_row["movieId"])
    resolved_title = str(target_row["clean_title"])

    selected_genres = [g.strip() for g in (genres or "").split(",") if g.strip()]
    fetch_n = max(limit * 5, 100) if selected_genres else limit
    used_fallback = False

    if model == "content":
        recs = recommend_similar(
            resolved_title,
            movies,
            content_model.get("similarity_matrix"),
            top_n=fetch_n,
            title_index=content_model["title_index"],
            movie_id=resolved_id,
            tfidf_matrix=content_model.get("tfidf_matrix"),
        )
    elif model == "collaborative":
        recs = recommend_similar_movies(
            resolved_id,
            collab_model["knn"],
            collab_model["movie_ids"],
            movies,
            top_n=fetch_n,
        )
        if recs.empty:
            used_fallback = True
            recs = collab_model["weighted_ratings"].head(fetch_n).copy()
            recs["score"] = recs["weighted_rating"]
    else:
        recs = recommend_hybrid(
            resolved_title,
            movies,
            content_model,
            collab_model,
            content_weight=weight,
            top_n=fetch_n,
            movie_id=resolved_id,
        )

    if selected_genres and not recs.empty:
        wanted = {g.lower() for g in selected_genres}
        mask = recs["genres_list"].apply(lambda gs: bool(wanted.intersection(g.lower() for g in gs)))
        recs = recs[mask].reset_index(drop=True)

    recs = recs.head(limit)
    return {
        "movie": _serialize_movie(
            target_row,
            tmdb_links,
            request.app.state.poster_cache,
            request.app.state.tmdb_api_key,
        ),
        "model": model,
        "weight": weight if model == "hybrid" else None,
        "genres": selected_genres,
        "fallback": used_fallback,
        "results": [
            _serialize_movie(
                r,
                tmdb_links,
                request.app.state.poster_cache,
                request.app.state.tmdb_api_key,
                reason=_build_reason(target_row, r, model, used_fallback=used_fallback),
            )
            for r in recs.itertuples(index=False)
        ],
    }
