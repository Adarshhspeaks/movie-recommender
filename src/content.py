import difflib
import pickle
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from src.config import MODEL_DIR


class MovieNotFoundError(ValueError):
    """Raised when a requested movie title cannot be found."""

    def __init__(self, title: str, suggestions: list[str] | None = None):
        self.title = title
        self.suggestions = suggestions or []
        msg = f"Movie not found: {title!r}"
        if self.suggestions:
            msg += f". Did you mean: {', '.join(self.suggestions)}?"
        super().__init__(msg)


def build_text_features(movies: pd.DataFrame) -> pd.Series:
    """Combine genres, tags, and TMDB metadata into a single lowercase text feature."""
    genres_text = movies["genres_list"].apply(
        lambda gs: " ".join(g.lower().replace("-", "") for g in gs)
    )
    parts = [genres_text]
    for col in ("tags", "keywords", "director", "cast", "overview", "language"):
        if col in movies.columns:
            parts.append(
                movies[col]
                .fillna("")
                .astype(str)
                .str.replace(",", " ", regex=False)
                .str.strip()
                .str.lower()
            )
    combined = parts[0]
    for part in parts[1:]:
        combined = combined + " " + part
    return combined.str.strip()


def fit_tfidf(texts: pd.Series):
    """Fit a TF-IDF vectorizer on movie text features."""
    vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 2))
    matrix = vectorizer.fit_transform(texts.fillna(""))
    return vectorizer, matrix


def compute_similarity_matrix(tfidf_matrix) -> np.ndarray:
    """Compute pairwise cosine similarity matrix from a TF-IDF matrix."""
    return cosine_similarity(tfidf_matrix).astype(np.float32)


def compute_row_similarity(tfidf_matrix, idx: int) -> np.ndarray:
    """Compute cosine similarity for a single movie row (low memory)."""
    return cosine_similarity(tfidf_matrix[idx], tfidf_matrix).ravel().astype(np.float32)


def build_title_index(movies: pd.DataFrame) -> dict[str, list[int]]:
    """Map normalized movie titles to all matching row indices (handles duplicates)."""
    index: dict[str, list[int]] = {}
    for pos, row in enumerate(movies.itertuples(index=False)):
        keys = {str(row.title).strip().lower()}
        if hasattr(row, "clean_title") and pd.notna(row.clean_title):
            keys.add(str(row.clean_title).strip().lower())
        for key in keys:
            index.setdefault(key, []).append(pos)
    return index


def get_title_matches(
    title: str,
    movies: pd.DataFrame,
    title_index: dict[str, list[int]] | None = None,
) -> list[int]:
    """Return all row indices matching a movie title (case-insensitive)."""
    if title_index is None:
        title_index = build_title_index(movies)
    key = str(title).strip().lower()
    return list(title_index.get(key, []))


def lookup_movie(
    title: str,
    movies: pd.DataFrame,
    title_index: dict[str, list[int]] | None = None,
    year: int | None = None,
    movie_id: int | None = None,
) -> int | None:
    """Look up a single movie row index, disambiguating duplicate titles by year or movieId."""
    if movie_id is not None:
        matches = movies.index[movies["movieId"] == movie_id].tolist()
        if matches:
            return movies.index.get_loc(matches[0])
        return None
    candidates = get_title_matches(title, movies, title_index)
    if not candidates:
        return None
    if year is not None and len(candidates) > 1 and "year" in movies.columns:
        filtered = [i for i in candidates if movies.iloc[i]["year"] == year]
        if filtered:
            return filtered[0]
    return candidates[0]


def recommend_similar(
    title: str,
    movies: pd.DataFrame,
    similarity_matrix: np.ndarray | None = None,
    top_n: int = 10,
    title_index: dict[str, list[int]] | None = None,
    year: int | None = None,
    movie_id: int | None = None,
    raise_on_missing: bool = True,
    tfidf_matrix=None,
) -> pd.DataFrame:
    """Return top-N movies most similar to the given title by cosine similarity."""
    idx = lookup_movie(title, movies, title_index=title_index, year=year, movie_id=movie_id)
    if idx is None:
        if raise_on_missing:
            raise MovieNotFoundError(title, suggestions=search_titles(title, movies, n=3))
        return movies.iloc[0:0].assign(score=pd.Series(dtype=float))
    if similarity_matrix is not None:
        scores = similarity_matrix[idx].copy()
    elif tfidf_matrix is not None:
        scores = compute_row_similarity(tfidf_matrix, idx)
    else:
        raise ValueError("Provide either similarity_matrix or tfidf_matrix.")
    scores[idx] = -1.0
    input_movie_id = movies.iloc[idx]["movieId"]
    dup_mask = (movies["movieId"] == input_movie_id).to_numpy()
    scores[dup_mask] = -1.0
    top_indices = np.argsort(scores)[::-1][:top_n]
    results = movies.iloc[top_indices].copy()
    results["score"] = scores[top_indices].astype(float)
    return results.reset_index(drop=True)


def _normalize_search_text(text: str) -> str:
    """Fold Unicode diacritics (e.g. Bāhubali -> bahubali) and doubled 'aa' transliteration."""
    decomposed = unicodedata.normalize("NFKD", str(text))
    ascii_text = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return ascii_text.strip().lower().replace("aa", "a")


def search_titles(
    query: str,
    movies: pd.DataFrame,
    n: int = 5,
    cutoff: float = 0.6,
) -> list[str]:
    """Return closest movie title suggestions using exact, substring, and fuzzy matching."""
    q = _normalize_search_text(query)
    if not q:
        return []
    col = "clean_title" if "clean_title" in movies.columns else "title"
    seen: dict[str, str] = {}
    for val in movies[col].dropna().astype(str):
        key = _normalize_search_text(val)
        seen.setdefault(key, val.strip())

    results: list[str] = []
    if q in seen:
        results.append(seen[q])

    substring_hits = sorted(
        (key for key in seen if q in key and seen[key] not in results),
        key=lambda k: (len(k), k),
    )
    for key in substring_hits:
        if len(results) >= n:
            break
        results.append(seen[key])

    if len(results) < n:
        fuzzy_hits = difflib.get_close_matches(q, list(seen.keys()), n=n, cutoff=cutoff)
        for key in fuzzy_hits:
            title = seen[key]
            if title not in results:
                results.append(title)
            if len(results) >= n:
                break

    return results[:n]


def build_content_model(movies: pd.DataFrame) -> dict:
    """Build all artifacts for the content-based recommender."""
    texts = build_text_features(movies)
    vectorizer, tfidf_matrix = fit_tfidf(texts)
    title_index = build_title_index(movies)
    return {
        "movies": movies.reset_index(drop=True),
        "vectorizer": vectorizer,
        "tfidf_matrix": tfidf_matrix,
        "title_index": title_index,
    }


def save_content_model(model: dict, path: Path = MODEL_DIR / "content_model.pkl") -> Path:
    """Persist the content model artifacts to disk."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "wb") as f:
        pickle.dump(model, f)
    return path


def load_content_model(
    path: Path = MODEL_DIR / "content_model.pkl",
    with_similarity: bool = True,
) -> dict:
    """Load the content model artifacts from disk."""
    with open(path, "rb") as f:
        model = pickle.load(f)
    if with_similarity and "similarity_matrix" not in model:
        model["similarity_matrix"] = compute_similarity_matrix(model["tfidf_matrix"])
    return model
