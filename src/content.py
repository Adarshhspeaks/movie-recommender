import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


def build_text_features(movies: pd.DataFrame) -> pd.Series:
    """Combine movie genres and tags into a single lowercase text feature."""
    genres_text = movies["genres_list"].apply(
        lambda gs: " ".join(g.lower().replace("-", "") for g in gs)
    )
    tags_text = movies["tags"].fillna("").astype(str).str.strip().str.lower()
    return (genres_text + " " + tags_text).str.strip()


def fit_tfidf(texts: pd.Series):
    """Fit a TF-IDF vectorizer on movie text features."""
    vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 2))
    matrix = vectorizer.fit_transform(texts.fillna(""))
    return vectorizer, matrix


def compute_similarity_matrix(tfidf_matrix) -> np.ndarray:
    """Compute pairwise cosine similarity matrix from a TF-IDF matrix."""
    return cosine_similarity(tfidf_matrix).astype(np.float32)
