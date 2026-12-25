import os
import tomllib
from pathlib import Path

from src.config import ROOT

SECRETS_PATH = ROOT / ".streamlit" / "secrets.toml"


def get_tmdb_api_key(secrets_path: Path = SECRETS_PATH) -> str | None:
    """Read TMDB_API_KEY from environment variable or local secrets.toml."""
    env_key = os.environ.get("TMDB_API_KEY")
    if env_key and env_key.strip():
        return env_key.strip()
    if secrets_path.exists():
        try:
            with open(secrets_path, "rb") as f:
                data = tomllib.load(f)
            key = data.get("TMDB_API_KEY")
            if key and str(key).strip():
                return str(key).strip()
        except Exception:
            return None
    return None
