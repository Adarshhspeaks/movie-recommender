from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from src.config import ROOT
from src.data import load_ratings, prepare_movies

FIGURES_DIR = ROOT / "reports" / "figures"


def plot_rating_distribution(ratings, output_dir: Path = FIGURES_DIR) -> Path:
    """Plot distribution of rating values."""
    output_dir.mkdir(parents=True, exist_ok=True)
    counts = ratings["rating"].value_counts().sort_index()
    fig, ax = plt.subplots(figsize=(8, 5))
    ax.bar(counts.index.astype(str), counts.values, color="#4C78A8", edgecolor="white")
    ax.set_title("Rating Distribution (MovieLens ml-latest-small)")
    ax.set_xlabel("Rating")
    ax.set_ylabel("Count")
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    out_path = output_dir / "rating_distribution.png"
    fig.savefig(out_path, dpi=150)
    plt.close(fig)
    return out_path


def plot_ratings_per_movie(ratings, output_dir: Path = FIGURES_DIR) -> Path:
    """Plot histogram of ratings count per movie (long-tail view)."""
    output_dir.mkdir(parents=True, exist_ok=True)
    counts = ratings.groupby("movieId")["rating"].count()
    fig, ax = plt.subplots(figsize=(8, 5))
    ax.hist(counts.values, bins=50, color="#F58518", edgecolor="white", log=True)
    ax.set_title("Ratings per Movie (Log Scale)")
    ax.set_xlabel("Number of Ratings")
    ax.set_ylabel("Number of Movies (log)")
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    out_path = output_dir / "ratings_per_movie.png"
    fig.savefig(out_path, dpi=150)
    plt.close(fig)
    return out_path


def plot_top_genres(movies, output_dir: Path = FIGURES_DIR, top_n: int = 15) -> Path:
    """Plot horizontal bar chart of the most common genres."""
    output_dir.mkdir(parents=True, exist_ok=True)
    counts = movies["genres_list"].explode().value_counts().head(top_n).sort_values()
    fig, ax = plt.subplots(figsize=(8, 6))
    ax.barh(counts.index, counts.values, color="#54A24B", edgecolor="white")
    ax.set_title(f"Top {top_n} Movie Genres")
    ax.set_xlabel("Number of Movies")
    ax.grid(axis="x", alpha=0.3)
    fig.tight_layout()
    out_path = output_dir / "top_genres.png"
    fig.savefig(out_path, dpi=150)
    plt.close(fig)
    return out_path


def generate_all_plots(output_dir: Path = FIGURES_DIR) -> list[Path]:
    """Generate and save all EDA plots."""
    ratings = load_ratings()
    movies = prepare_movies()
    return [
        plot_rating_distribution(ratings, output_dir),
        plot_ratings_per_movie(ratings, output_dir),
        plot_top_genres(movies, output_dir),
    ]


if __name__ == "__main__":
    for path in generate_all_plots():
        print(f"Saved {path}")
