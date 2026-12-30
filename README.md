# Movie Recommender

[![CI](https://github.com/Adarshhspeaks/movie-recommender/actions/workflows/ci.yml/badge.svg)](https://github.com/Adarshhspeaks/movie-recommender/actions/workflows/ci.yml)

A full-stack movie recommendation system built on the **MovieLens `ml-latest-small`** dataset, featuring content-based (TF-IDF + cosine similarity), collaborative (sparse item-KNN), and tunable hybrid models served by **FastAPI** and a **React (Vite)** frontend.

## Live Demo

- **Frontend (Vercel)**: https://movie-recommender-beige.vercel.app
- **Backend API (Render)**: https://movie-recommender-api-9w6x.onrender.com (`GET /health`, `GET /movies`, `GET /recommendations`)

> Note: Render Free tier spins down when idle, so the very first request may take ~30–50 seconds to wake up.

## Preview

![Quiet Frame Hero](reports/figures/app_hero.jpg)
![Featured Films & Search](reports/figures/app_featured.jpg)
![Recommendations Grid](reports/figures/app_recommendations.jpg)

## Architecture

- **`src/`** — Data loading & cleaning, EDA plots, TF-IDF content model, sparse cosine item-KNN collaborative model, hybrid scoring, held-out evaluation, TMDB poster lookup, and first-run bootstrap (`ensure_data_and_models()`).
- **`api/`** — FastAPI backend loading models at startup, exposing `/health`, `/genres`, `/movies`, and `/recommendations`, with server-side TMDB poster TTL caching and configurable CORS.
- **`frontend/`** — Responsive React + Vite UI with debounced autocomplete search, poster cards, model toggle, hybrid weight slider, genre filter pills, skeleton loading/empty/error states, and TMDB attribution.

## Evaluation Results

> **Note**: Evaluation is performed **strictly on MovieLens `ml-latest-small` only** (TMDB expansion films have no MovieLens user ratings, so they use content-based recommendations only and no ratings are ever invented).

Evaluated strictly on held-out ratings (per-user 80/20 split, `random_state=42`, **0 overlap**) across **604** users. For each user, top-10 unseen recommendations are generated from their highest-rated training movie and scored against held-out test movies rated `>= 4.0`.

| Model | Precision@10 | Recall@10 | Users Evaluated |
|---|---:|---:|---:|
| Popularity | 0.1126 | 0.0952 | 604 |
| Content (TF-IDF) | 0.0073 | 0.0058 | 604 |
| Collaborative (Item-KNN) | 0.0530 | 0.0635 | 604 |
| **Hybrid (`w=0.3`)** | **0.0541** | **0.0649** | **604** |
| Hybrid (`w=0.5`) | 0.0354 | 0.0444 | 604 |
| Hybrid (`w=0.7`) | 0.0177 | 0.0198 | 604 |

- `Hybrid (w=0.3)` (30% content, 70% collaborative) outperforms both standalone personalized models (`Content` and `Collaborative`) on both Precision@10 and Recall@10.
- Reproduce anytime with `python -m src.evaluate`.

## Exploratory Data Analysis

![Rating Distribution](reports/figures/rating_distribution.png)
![Ratings per Movie](reports/figures/ratings_per_movie.png)
![Top Genres](reports/figures/top_genres.png)

## Local Setup

### 1. Backend (FastAPI)

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\uvicorn.exe api.main:app --reload
```

On first run, the API automatically downloads MovieLens `ml-latest-small` into `data/` and builds both models in `models/` (both gitignored).

To enable TMDB movie posters, set `TMDB_API_KEY` as an environment variable (or place `TMDB_API_KEY = "..."` in `.streamlit/secrets.toml` locally, which is gitignored). The key stays strictly server-side and is never sent to the frontend.

To expand the catalogue beyond MovieLens with Indian films (`hi`, `te`, `ta`, `ml`, `kn`, `bn`, `or`) and recent releases (`2019–2026`), run:

```powershell
.\.venv\Scripts\python.exe -m src.fetch_tmdb_catalog --max-films 5000
.\.venv\Scripts\python.exe -m src.bootstrap
```

The script caches per-movie metadata in `data/tmdb_cache/` (gitignored), skips unreleased films, deduplicates on `tmdbId` when merging with MovieLens, and is safely re-runnable for future releases. The 5,000-film cap keeps total sparse TF-IDF memory well under Render's 512 MiB free tier.

### 2. Frontend (React + Vite)

```powershell
npm --prefix frontend install
npm --prefix frontend run dev
```

Copy `frontend/.env.example` to `frontend/.env` if your API runs on a custom URL (`VITE_API_URL=http://localhost:8000`).

### 3. Tests

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

## Deployment

### Backend on Render (`render.yaml`)
1. Connect this repository in Render and create a Web Service from `render.yaml`.
2. Set environment variables in the Render dashboard:
   - `TMDB_API_KEY` — your TMDB v3 API key (optional, enables server-side poster URLs).
   - `ALLOWED_ORIGINS` — your deployed Vercel frontend URL (e.g. `https://your-app.vercel.app`).
3. Render automatically installs dependencies, runs `uvicorn api.main:app --host 0.0.0.0 --port $PORT`, and bootstraps data/models on first startup.

### Frontend on Vercel (`frontend/vercel.json`)
1. Import this repository in Vercel with **Root Directory** set to `frontend`.
2. Set the environment variable:
   - `VITE_API_URL` — your deployed Render backend URL (e.g. `https://movie-recommender-api.onrender.com`).
3. Deploy — Vercel builds the Vite production bundle automatically.

## Attribution & License

- Dataset: [MovieLens `ml-latest-small`](https://grouplens.org/datasets/movielens/latest/) (GroupLens Research).
- Movie posters powered by [TMDB](https://www.themoviedb.org/). This product uses the TMDB API but is not endorsed or certified by TMDB.
- Licensed under the [MIT License](LICENSE).
