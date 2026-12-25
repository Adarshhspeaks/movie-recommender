import { useEffect, useState } from "react";
import { fetchRecommendations } from "./api.js";
import MovieCard from "./components/MovieCard.jsx";
import SearchBar from "./components/SearchBar.jsx";

export default function App() {
  const [selectedMovie, setSelectedMovie] = useState(null);
  const [results, setResults] = useState([]);

  useEffect(() => {
    if (!selectedMovie) {
      setResults([]);
      return;
    }
    fetchRecommendations({
      movieId: selectedMovie.movieId,
      model: "hybrid",
      weight: 0.3,
      genres: [],
      limit: 10,
    })
      .then((data) => setResults(data.results || []))
      .catch(() => setResults([]));
  }, [selectedMovie]);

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
      </section>
      {results.length > 0 && (
        <section>
          <div className="section-heading">
            <h2>Recommended for {selectedMovie?.clean_title}</h2>
          </div>
          <div className="movie-grid">
            {results.map((movie) => (
              <MovieCard key={movie.movieId} movie={movie} />
            ))}
          </div>
        </section>
      )}
    </div>
  );
}
