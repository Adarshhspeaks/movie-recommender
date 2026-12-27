from pathlib import Path

from src.collaborative import build_collaborative_model, save_collaborative_model
from src.config import MODEL_DIR, RAW_DIR
from src.content import build_content_model, save_content_model
from src.data import TMDB_CATALOG_PATH, load_ratings, prepare_catalog, prepare_movies
from src.download_data import download_data
from src.fetch_tmdb_catalog import fetch_tmdb_quick_catalog

CONTENT_MODEL_PATH = MODEL_DIR / "content_model.pkl"
COLLAB_MODEL_PATH = MODEL_DIR / "collaborative_model.pkl"


def ensure_data_and_models(
    raw_dir: Path = RAW_DIR,
    content_path: Path = CONTENT_MODEL_PATH,
    collab_path: Path = COLLAB_MODEL_PATH,
    tmdb_catalog_path: Path = TMDB_CATALOG_PATH,
    fetch_tmdb: bool = True,
) -> None:
    """Download MovieLens data, expand with TMDB if enabled, and build missing models."""
    if not raw_dir.exists():
        download_data()

    need_content = not Path(content_path).exists()
    need_collab = not Path(collab_path).exists()

    if fetch_tmdb and not Path(tmdb_catalog_path).exists():
        fetched = fetch_tmdb_quick_catalog(output_path=tmdb_catalog_path, max_films=3000)
        if not fetched.empty:
            need_content = True

    if not need_content and not need_collab:
        return

    movies_ml = prepare_movies()
    catalog = prepare_catalog(tmdb_path=tmdb_catalog_path)
    if need_content:
        content_model = build_content_model(catalog)
        save_content_model(content_model, path=content_path)

    if need_collab:
        ratings = load_ratings()
        collab_model = build_collaborative_model(ratings, movies_ml)
        save_collaborative_model(collab_model, path=collab_path)


if __name__ == "__main__":
    ensure_data_and_models()
    print("Dataset and models are ready.")
