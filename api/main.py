import os
import threading
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager

import pandas as pd
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware

from api.posters import PosterCache
from api.settings import get_tmdb_api_key
from src.bootstrap import CONTENT_MODEL_PATH, ensure_data_and_models
from src.collaborative import load_collaborative_model, recommend_similar_movies
from src.content import (
    build_content_model,
    load_content_model,
    lookup_movie,
    recommend_similar,
    save_content_model,
    search_titles,
)
from src.data import TMDB_CATALOG_PATH, prepare_catalog
from src.fetch_tmdb_catalog import INDIAN_LANGUAGES, fetch_tmdb_quick_catalog
from src.hybrid import recommend_hybrid
from src.tmdb import TMDB_BACKDROP_BASE, TMDB_POSTER_BASE, load_tmdb_links

LANGUAGE_LABELS = {
    "en": "English",
    "hi": "Hindi",
    "te": "Telugu",
    "ta": "Tamil",
    "ml": "Malayalam",
    "kn": "Kannada",
    "bn": "Bengali",
    "or": "Odia",
}


def _apply_catalog_state(app: FastAPI, content_model: dict) -> None:
    movies = content_model["movies"]
    app.state.content_model = content_model
    app.state.movies = movies
    app.state.genres = sorted({g for gs in movies["genres_list"] for g in gs})
    if "language" in movies.columns:
        langs = sorted(
            {
                str(lang).strip().lower()
                for lang in movies["language"].dropna()
                if str(lang).strip()
            }
        )
    else:
        langs = []
    app.state.languages = langs
    valid_years = movies["year"].dropna().astype(int) if "year" in movies.columns else pd.Series(dtype=int)
    app.state.year_range = {
        "min": int(valid_years.min()) if not valid_years.empty else 1902,
        "max": int(valid_years.max()) if not valid_years.empty else 2026,
    }


def _expand_catalog_in_background(app: FastAPI) -> None:
    """Fetch expanded TMDB catalog after port bind so Render deploys never time out."""
    try:
        fetched = fetch_tmdb_quick_catalog(
            api_key=app.state.tmdb_api_key,
            output_path=TMDB_CATALOG_PATH,
            max_films=3000,
        )
        if fetched.empty:
            return
        catalog = prepare_catalog(tmdb_path=TMDB_CATALOG_PATH)
        content_model = build_content_model(catalog)
        save_content_model(content_model, path=CONTENT_MODEL_PATH)
        _apply_catalog_state(app, content_model)
    except Exception:
        # Keep serving MovieLens gracefully if TMDB expansion fails
        return


@asynccontextmanager
async def lifespan(app: FastAPI):
    ensure_data_and_models(fetch_tmdb=False)
    content_model = load_content_model(with_similarity=False)
    collab_model = load_collaborative_model()

    app.state.collab_model = collab_model
    app.state.tmdb_links = load_tmdb_links()
    app.state.tmdb_api_key = get_tmdb_api_key()
    app.state.poster_cache = PosterCache()
    _apply_catalog_state(app, content_model)

    if app.state.tmdb_api_key and not TMDB_CATALOG_PATH.exists():
        worker = threading.Thread(target=_expand_catalog_in_background, args=(app,), daemon=True)
        worker.start()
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


@app.get("/languages")
def list_languages(request: Request) -> dict:
    langs = [
        {"code": code, "label": LANGUAGE_LABELS.get(code, code.upper())}
        for code in request.app.state.languages
    ]
    return {"languages": langs, "year_range": request.app.state.year_range}


@app.get("/indian-cinema")
def list_indian_cinema(
    request: Request,
    limit: int = Query(12, ge=1, le=24),
) -> dict:
    """Return top Indian-language films from the expanded catalog."""
    movies: pd.DataFrame = request.app.state.movies
    tmdb_links: dict[int, int] = request.app.state.tmdb_links
    poster_cache: PosterCache = request.app.state.poster_cache
    tmdb_api_key: str | None = request.app.state.tmdb_api_key

    if "language" not in movies.columns:
        return {"results": []}
    indian = movies[movies["language"].astype(str).str.lower().isin(INDIAN_LANGUAGES)].copy()
    if indian.empty:
        return {"results": []}
    if "vote_count" in indian.columns:
        indian = indian.sort_values(["vote_count", "year"], ascending=[False, False])
    else:
        indian = indian.sort_values("year", ascending=False)
    results = [
        _serialize_movie(row, tmdb_links, poster_cache, tmdb_api_key)
        for row in indian.head(limit).itertuples(index=False)
    ]
    return {"results": results}


@app.get("/new-releases")
def list_new_releases(
    request: Request,
    limit: int = Query(12, ge=1, le=24),
) -> dict:
    """Return top recent films (2019-present), prioritizing newest releases."""
    movies: pd.DataFrame = request.app.state.movies
    tmdb_links: dict[int, int] = request.app.state.tmdb_links
    poster_cache: PosterCache = request.app.state.poster_cache
    tmdb_api_key: str | None = request.app.state.tmdb_api_key

    recent = movies[movies["year"].notna() & (movies["year"].astype("Int64") >= 2019)].copy()
    if recent.empty:
        return {"results": []}
    if "vote_count" in recent.columns:
        recent = recent.sort_values(["year", "vote_count"], ascending=[False, False])
    else:
        recent = recent.sort_values("year", ascending=False)
    results = [
        _serialize_movie(row, tmdb_links, poster_cache, tmdb_api_key)
        for row in recent.head(limit).itertuples(index=False)
    ]
    return {"results": results}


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
    results = _serialize_movies_parallel(
        list(top.itertuples(index=False)),
        tmdb_links,
        poster_cache,
        tmdb_api_key,
    )
    return {"results": results}


def _apply_metadata_filters(
    df: pd.DataFrame,
    language: str | None = None,
    min_year: int | None = None,
    max_year: int | None = None,
) -> pd.DataFrame:
    out = df
    if language and language.strip() and "language" in out.columns:
        wanted_langs = {l.strip().lower() for l in language.split(",") if l.strip()}
        if wanted_langs:
            out = out[out["language"].astype(str).str.lower().isin(wanted_langs)]
    if min_year is not None and "year" in out.columns:
        out = out[out["year"].notna() & (out["year"].astype("Int64") >= min_year)]
    if max_year is not None and "year" in out.columns:
        out = out[out["year"].notna() & (out["year"].astype("Int64") <= max_year)]
    return out


@app.get("/movies")
def search_movies(
    request: Request,
    q: str = Query("", min_length=0, description="Movie title search query"),
    language: str | None = Query(None, description="Comma-separated language codes (e.g. hi,en)"),
    min_year: int | None = Query(None, ge=1900, le=2030),
    max_year: int | None = Query(None, ge=1900, le=2030),
    limit: int = Query(10, ge=1, le=50),
) -> dict:
    movies: pd.DataFrame = _apply_metadata_filters(
        request.app.state.movies, language=language, min_year=min_year, max_year=max_year
    )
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
    results = _serialize_movies_parallel(
        list(subset.itertuples(index=False)),
        tmdb_links,
        poster_cache,
        tmdb_api_key,
    )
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
    row_tmdb_id = getattr(row, "tmdbId", None)
    tmdb_id = int(row_tmdb_id) if row_tmdb_id is not None and pd.notna(row_tmdb_id) else tmdb_links.get(mid)
    score = getattr(row, "score", None)

    poster_path = str(getattr(row, "poster_path", "") or "").strip()
    backdrop_path = str(getattr(row, "backdrop_path", "") or "").strip()
    if poster_path or backdrop_path:
        poster_url = f"{TMDB_POSTER_BASE}{poster_path}" if poster_path else None
        backdrop_url = f"{TMDB_BACKDROP_BASE}{backdrop_path}" if backdrop_path else None
    elif poster_cache and tmdb_id:
        images = poster_cache.get_images(tmdb_id, tmdb_api_key)
        poster_path = images.get("poster_path") or ""
        backdrop_path = images.get("backdrop_path") or ""
        poster_url = images["poster_url"]
        backdrop_url = images["backdrop_url"]
    else:
        poster_url = None
        backdrop_url = None

    raw_has_ratings = getattr(row, "has_ratings", True)
    has_ratings = bool(raw_has_ratings) if pd.notna(raw_has_ratings) else True
    language = str(getattr(row, "language", "") or "").strip().lower() or None

    payload = {
        "movieId": mid,
        "title": row.title,
        "clean_title": row.clean_title,
        "year": int(row.year) if pd.notna(row.year) else None,
        "genres": list(row.genres_list),
        "language": language,
        "has_ratings": has_ratings,
        "tmdbId": tmdb_id,
        "poster_path": poster_path or None,
        "backdrop_path": backdrop_path or None,
        "poster_url": poster_url,
        "backdrop_url": backdrop_url,
        "score": round(float(score), 4) if score is not None and pd.notna(score) else None,
    }
    if reason is not None:
        payload["reason"] = reason
    return payload


def _serialize_movies_parallel(
    rows: list,
    tmdb_links: dict[int, int],
    poster_cache: PosterCache | None = None,
    tmdb_api_key: str | None = None,
    reasons: list[str | None] | None = None,
    max_workers: int = 4,
) -> list[dict]:
    """Serialize movie rows in parallel so uncached TMDB lookups don't block serially."""
    if not rows:
        return []
    reason_list = reasons if reasons is not None else [None] * len(rows)
    if not poster_cache or not tmdb_api_key or len(rows) == 1:
        return [
            _serialize_movie(row, tmdb_links, poster_cache, tmdb_api_key, reason=rsn)
            for row, rsn in zip(rows, reason_list)
        ]
    with ThreadPoolExecutor(max_workers=min(max_workers, len(rows))) as pool:
        futures = [
            pool.submit(_serialize_movie, row, tmdb_links, poster_cache, tmdb_api_key, rsn)
            for row, rsn in zip(rows, reason_list)
        ]
        return [fut.result() for fut in futures]


@app.get("/recommendations")
def get_recommendations(
    request: Request,
    movie_id: int | None = Query(None, description="MovieLens movieId"),
    title: str | None = Query(None, description="Movie title (if movie_id omitted)"),
    model: str = Query("hybrid", description="hybrid | content | collaborative"),
    weight: float = Query(0.3, ge=0.0, le=1.0, description="Content weight for hybrid model"),
    genres: str | None = Query(None, description="Comma-separated genres filter"),
    language: str | None = Query(None, description="Comma-separated language codes filter"),
    min_year: int | None = Query(None, ge=1900, le=2030),
    max_year: int | None = Query(None, ge=1900, le=2030),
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
    has_ratings = bool(target_row["has_ratings"]) if "has_ratings" in target_row and pd.notna(target_row["has_ratings"]) else True

    content_only = not has_ratings
    effective_model = "content" if content_only else model
    notice = (
        "Content-based only — this film has no MovieLens ratings yet."
        if content_only
        else None
    )

    selected_genres = [g.strip() for g in (genres or "").split(",") if g.strip()]
    has_filters = bool(selected_genres or language or min_year is not None or max_year is not None)
    fetch_n = max(limit * 10, 200) if has_filters else limit
    used_fallback = False

    if effective_model == "content":
        recs = recommend_similar(
            resolved_title,
            movies,
            content_model.get("similarity_matrix"),
            top_n=fetch_n,
            title_index=content_model["title_index"],
            movie_id=resolved_id,
            tfidf_matrix=content_model.get("tfidf_matrix"),
        )
    elif effective_model == "collaborative":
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
    if not recs.empty:
        recs = _apply_metadata_filters(recs, language=language, min_year=min_year, max_year=max_year).reset_index(drop=True)

    recs = recs.head(limit)
    rec_rows = list(recs.itertuples(index=False))
    rec_reasons = [
        _build_reason(target_row, r, effective_model, used_fallback=used_fallback)
        for r in rec_rows
    ]
    return {
        "movie": _serialize_movie(
            target_row,
            tmdb_links,
            request.app.state.poster_cache,
            request.app.state.tmdb_api_key,
        ),
        "model": effective_model,
        "weight": weight if effective_model == "hybrid" else None,
        "genres": selected_genres,
        "language": language,
        "min_year": min_year,
        "max_year": max_year,
        "content_only": content_only,
        "notice": notice,
        "fallback": used_fallback,
        "results": _serialize_movies_parallel(
            rec_rows,
            tmdb_links,
            request.app.state.poster_cache,
            request.app.state.tmdb_api_key,
            reasons=rec_reasons,
        ),
    }
