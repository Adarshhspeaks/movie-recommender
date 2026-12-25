import streamlit as st

st.set_page_config(
    page_title="Movie Recommender",
    page_icon="🎬",
    layout="wide",
)


def main():
    st.title("Movie Recommender")
    st.write(
        "Discover similar movies using content-based, collaborative, and hybrid "
        "recommendations built on the MovieLens dataset."
    )


if __name__ == "__main__":
    main()
