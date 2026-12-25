import pandas as pd
import streamlit as st

from src.bootstrap import ensure_data_and_models
from src.collaborative import load_collaborative_model, recommend_similar_movies
from src.content import MovieNotFoundError, load_content_model, recommend_similar
from src.hybrid import recommend_hybrid
from src.tmdb import fetch_poster_url, load_tmdb_links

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


def get_tmdb_api_key() -> str | None:
    """Safely read TMDB_API_KEY from Streamlit secrets without exposing it."""
    try:
        key = st.secrets["TMDB_API_KEY"]
        return str(key).strip() if key else None
    except Exception:
        return None


@st.cache_resource(show_spinner="Preparing dataset and loading recommendation models...")
def get_models() -> tuple[dict, dict, dict[int, int]]:
    """Download data/build models on first run, then load and cache artifacts."""
    ensure_data_and_models()
    return (
        load_content_model(),
        load_collaborative_model(),
        load_tmdb_links(),
    )


@st.cache_data(show_spinner=False, ttl=86400)
def get_cached_poster(tmdb_id: int | None, api_key: str | None) -> str | None:
    """Cache TMDB poster URL lookups for 24 hours."""
    return fetch_poster_url(tmdb_id, api_key)


def filter_by_genres(recs: pd.DataFrame, selected_genres: list[str]) -> pd.DataFrame:
    """Keep movies that contain at least one of the selected genres."""
    if not selected_genres or recs.empty:
        return recs
    wanted = set(selected_genres)
    mask = recs["genres_list"].apply(lambda gs: bool(wanted.intersection(gs)))
    return recs[mask].reset_index(drop=True)


def render_results(
    recs: pd.DataFrame,
    tmdb_links: dict[int, int] | None = None,
    tmdb_api_key: str | None = None,
    columns: int = 5,
) -> None:
    """Display recommended movies in a clean multi-column card grid."""
    if recs.empty:
        st.info("No matching recommendations found.")
        return
    rows = recs.reset_index(drop=True)
    for start in range(0, len(rows), columns):
        cols = st.columns(columns)
        chunk = rows.iloc[start : start + columns]
        for col, row in zip(cols, chunk.itertuples(index=False)):
            with col:
                if tmdb_links and tmdb_api_key:
                    poster_url = get_cached_poster(tmdb_links.get(int(row.movieId)), tmdb_api_key)
                    if poster_url:
                        st.image(poster_url, use_container_width=True)
                year = f" ({int(row.year)})" if pd.notna(row.year) else ""
                st.markdown(f"**{row.clean_title}{year}**")
                genres = ", ".join(row.genres_list[:3]) if row.genres_list else "Unknown"
                st.caption(genres)
                if hasattr(row, "score") and pd.notna(row.score):
                    st.caption(f"Score: `{row.score:.3f}`")


def render_attribution() -> None:
    """Show required TMDB API attribution in the app footer."""
    st.divider()
    st.caption(
        "Movie posters powered by TMDB. "
        "This product uses the TMDB API but is not endorsed or certified by TMDB."
    )


def main():
    st.title("Movie Recommender")
    st.write(
        "Discover similar movies using content-based, collaborative, and hybrid "
        "recommendations built on the MovieLens dataset."
    )
    try:
        content_model, collab_model, tmdb_links = get_models()
    except FileNotFoundError as exc:
        st.error(
            f"Required dataset or model file not found: {exc}. "
            "Run `python -m src.download_data` and rebuild the models first."
        )
        st.stop()
    except Exception as exc:
        st.error(f"Could not load recommendation models: {exc}")
        st.stop()

    movies = content_model["movies"]
    tmdb_api_key = get_tmdb_api_key()

    with st.sidebar:
        st.header("Settings")
        model_choice = st.radio(
            "Recommendation model",
            options=["Hybrid", "Content (TF-IDF)", "Collaborative (Item-KNN)"],
            index=0,
        )
        content_weight = 0.3
        if model_choice == "Hybrid":
            content_weight = st.slider(
                "Content weight",
                min_value=0.0,
                max_value=1.0,
                value=0.3,
                step=0.05,
                help="0.0 = pure collaborative, 1.0 = pure content-based (0.3 scored best in evaluation).",
            )

        all_genres = sorted(
            {g for gs in movies["genres_list"] for g in gs}
        )
        selected_genres = st.multiselect(
            "Filter by genre",
            options=all_genres,
            default=[],
            placeholder="All genres",
        )
        if not tmdb_api_key:
            st.caption(
                "Add `TMDB_API_KEY` to `.streamlit/secrets.toml` to enable movie posters."
            )

    options = build_movie_options(movies)
    selected_label = st.selectbox(
        "Choose a movie you like",
        options=sorted(options.keys()),
        index=None,
        placeholder="Search for a movie title...",
    )
    if selected_label:
        movie_id = options[selected_label]
        selected_title = movies.loc[movies["movieId"] == movie_id, "clean_title"].iloc[0]
        fetch_n = 100 if selected_genres else 10
        try:
            if model_choice == "Content (TF-IDF)":
                recs = recommend_similar(
                    selected_title,
                    movies,
                    content_model["similarity_matrix"],
                    top_n=fetch_n,
                    title_index=content_model["title_index"],
                    movie_id=movie_id,
                )
            elif model_choice == "Collaborative (Item-KNN)":
                recs = recommend_similar_movies(
                    movie_id,
                    collab_model["knn"],
                    collab_model["movie_ids"],
                    movies,
                    top_n=fetch_n,
                )
                if recs.empty:
                    st.warning(
                        f"'{selected_label}' does not have enough ratings for collaborative "
                        "filtering yet. Showing top-rated popular movies instead."
                    )
                    recs = collab_model["weighted_ratings"].head(fetch_n).copy()
                    recs["score"] = recs["weighted_rating"]
            else:
                recs = recommend_hybrid(
                    selected_title,
                    movies,
                    content_model,
                    collab_model,
                    content_weight=content_weight,
                    top_n=fetch_n,
                    movie_id=movie_id,
                )
        except MovieNotFoundError as exc:
            st.error(str(exc))
            render_attribution()
            return

        recs = filter_by_genres(recs, selected_genres).head(10)
        st.subheader(f"Recommendations for {selected_label}")
        if recs.empty and selected_genres:
            st.info(
                "No recommendations match the selected genre filter. "
                "Try removing a genre or switching models."
            )
        else:
            render_results(recs, tmdb_links=tmdb_links, tmdb_api_key=tmdb_api_key)
    else:
        st.info("Select a movie above to get personalized recommendations.")

    render_attribution()


if __name__ == "__main__":
    main()
