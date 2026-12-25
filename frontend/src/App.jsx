import { useCallback, useEffect, useState } from "react";
import { fetchGenres, fetchRecommendations } from "./api.js";
import Controls from "./components/Controls.jsx";
import MovieCard from "./components/MovieCard.jsx";
import SearchBar from "./components/SearchBar.jsx";

export default function App() {
  const [selectedMovie, setSelectedMovie] = useState(null);
  const [model, setModel] = useState("hybrid");
  const [weight, setWeight] = useState(0.3);
  const [genres, setGenres] = useState([]);
  const [selectedGenres, setSelectedGenres] = useState([]);
  const [results, setResults] = useState([]);
  const [fallbackUsed, setFallbackUsed] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    fetchGenres()
      .then(setGenres)
      .catch(() => setGenres([]));
  }, []);

  const loadRecommendations = useCallback(async () => {
    if (!selectedMovie) {
      setResults([]);
      setError(null);
      setFallbackUsed(false);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const data = await fetchRecommendations({
        movieId: selectedMovie.movieId,
        model,
        weight,
        genres: selectedGenres,
        limit: 10,
      });
      setResults(data.results || []);
      setFallbackUsed(Boolean(data.fallback));
    } catch (err) {
      setResults([]);
      setFallbackUsed(false);
      setError(err.message || "Something went wrong while fetching recommendations.");
    } finally {
      setLoading(false);
    }
  }, [selectedMovie, model, weight, selectedGenres]);

  useEffect(() => {
    loadRecommendations();
  }, [loadRecommendations]);

  function toggleGenre(genre) {
    setSelectedGenres((prev) =>
      prev.includes(genre) ? prev.filter((g) => g !== genre) : [...prev, genre]
    );
  }

  return (
    <div className="app-shell">
      <header className="hero">
        <span className="eyebrow">MovieLens · TF-IDF · Item-KNN</span>
        <h1>Movie Recommender</h1>
        <p>
          Pick a movie you love and explore similar picks powered by content-based,
          collaborative, and hybrid recommendation models.
        </p>
      </header>

      <section className="panel">
        <SearchBar selectedMovie={selectedMovie} onSelect={setSelectedMovie} />
        <Controls
          model={model}
          onModelChange={setModel}
          weight={weight}
          onWeightChange={setWeight}
          genres={genres}
          selectedGenres={selectedGenres}
          onToggleGenre={toggleGenre}
          onClearGenres={() => setSelectedGenres([])}
        />
      </section>

      <main className="results-area">
        {!selectedMovie && !loading && (
          <div className="state-box">
            <h2>Start by searching for a movie</h2>
            <p className="subtle">
              Type a title like &ldquo;The Matrix&rdquo;, &ldquo;Toy Story&rdquo;, or
              &ldquo;Inception&rdquo; to discover similar recommendations.
            </p>
          </div>
        )}

        {error && (
          <div className="state-box error-box" role="alert">
            <h2>Could not load recommendations</h2>
            <p className="subtle">{error}</p>
            <button type="button" className="retry-btn" onClick={loadRecommendations}>
              Try again
            </button>
          </div>
        )}

        {selectedMovie && loading && (
          <section>
            <div className="section-heading">
              <h2>Finding picks like {selectedMovie.clean_title}...</h2>
            </div>
            <div className="movie-grid">
              {Array.from({ length: 10 }).map((_, idx) => (
                <div key={idx} className="skeleton-card" aria-hidden="true">
                  <div className="skeleton-poster shimmer" />
                  <div className="skeleton-line shimmer" />
                  <div className="skeleton-line short shimmer" />
                </div>
              ))}
            </div>
          </section>
        )}

        {selectedMovie && !loading && !error && results.length === 0 && (
          <div className="state-box">
            <h2>No matching movies found</h2>
            <p className="subtle">
              Try removing a genre filter or switching to a different recommendation model.
            </p>
            {selectedGenres.length > 0 && (
              <button
                type="button"
                className="retry-btn"
                onClick={() => setSelectedGenres([])}
              >
                Clear genre filters
              </button>
            )}
          </div>
        )}

        {selectedMovie && !loading && !error && results.length > 0 && (
          <section>
            <div className="section-heading">
              <h2>
                Recommended for {selectedMovie.clean_title}
                {selectedMovie.year ? ` (${selectedMovie.year})` : ""}
              </h2>
              <span className="subtle">{results.length} results</span>
            </div>
            {fallbackUsed && (
              <p className="notice-bar">
                Not enough rating history for collaborative neighbors on this movie — showing
                top-rated popular picks instead.
              </p>
            )}
            <div className="movie-grid">
              {results.map((movie) => (
                <MovieCard key={movie.movieId} movie={movie} />
              ))}
            </div>
          </section>
        )}
      </main>

      <footer className="app-footer">
        <p>
          Movie posters powered by{" "}
          <a href="https://www.themoviedb.org/" target="_blank" rel="noreferrer">
            TMDB
          </a>
          . This product uses the TMDB API but is not endorsed or certified by TMDB.
        </p>
      </footer>
    </div>
  );
}
