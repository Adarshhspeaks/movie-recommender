import pandas as pd
import streamlit as st

from src.data import prepare_movies

st.set_page_config(
    page_title="Movie Recommender",
    page_icon="🎬",
    layout="wide",
)


def build_movie_options(movies: pd.DataFrame) -> dict[str, int]:
    """Build unique display labels mapped to movieId (handles duplicate titles)."""
    options: dict[str, int] = {}
    counts: dict[str, int] = {}
    for row in movies.itertuples(index=False):
        year = f" ({int(row.year)})" if pd.notna(row.year) else ""
        base = f"{row.clean_title}{year}"
        counts[base] = counts.get(base, 0) + 1
        label = base if counts[base] == 1 else f"{base} [#{row.movieId}]"
        options[label] = int(row.movieId)
    return options


def main():
    st.title("Movie Recommender")
    st.write(
        "Discover similar movies using content-based, collaborative, and hybrid "
        "recommendations built on the MovieLens dataset."
    )
    movies = prepare_movies()
    options = build_movie_options(movies)
    selected_label = st.selectbox(
        "Choose a movie you like",
        options=sorted(options.keys()),
        index=None,
        placeholder="Search for a movie title...",
    )
    if selected_label:
        st.caption(f"Selected: {selected_label} (movieId: {options[selected_label]})")


if __name__ == "__main__":
    main()
