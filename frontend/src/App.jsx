import { useState } from "react";
import SearchBar from "./components/SearchBar.jsx";

export default function App() {
  const [selectedMovie, setSelectedMovie] = useState(null);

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
        {selectedMovie && (
          <p className="subtle" style={{ marginTop: "0.75rem", marginBottom: 0 }}>
            Selected: <strong>{selectedMovie.clean_title}</strong>
            {selectedMovie.year ? ` (${selectedMovie.year})` : ""}
          </p>
        )}
      </section>
    </div>
  );
}
