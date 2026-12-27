from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
RAW_DIR = DATA_DIR / "ml-latest-small"
MODEL_DIR = ROOT / "models"
DATA_URL = "https://files.grouplens.org/datasets/movielens/ml-latest-small.zip"
DATA_FALLBACK_URL = (
    "https://github.com/Adarshhspeaks/movie-recommender/releases/download/"
    "data-v1/ml-latest-small.zip"
)
