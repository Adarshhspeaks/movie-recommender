import { useEffect, useState } from "react";
import { MotionConfig, motion } from "framer-motion";
import { fetchFeatured } from "./api.js";
import SearchBar from "./components/SearchBar.jsx";

function PosterWallCard({ movie, index, onSelect }) {
  const [failed, setFailed] = useState(false);
  const showImage = movie.poster_url && !failed;

  return (
    <motion.button
      type="button"
      className="wall-card"
      onClick={() => onSelect(movie)}
      initial={{ opacity: 0, y: 14 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.38, delay: Math.min(index * 0.04, 0.4), ease: "easeOut" }}
    >
      <div className="wall-poster">
        {showImage ? (
          <img
            src={movie.poster_url}
            alt={`${movie.clean_title} poster`}
            loading="lazy"
            onError={() => setFailed(true)}
          />
        ) : (
          <div className="wall-fallback" aria-hidden="true">
            {movie.clean_title.slice(0, 1).toUpperCase()}
          </div>
        )}
      </div>
      <div>
        <p className="wall-title">{movie.clean_title}</p>
        <p className="wall-year">{movie.year || "—"}</p>
      </div>
    </motion.button>
  );
}

export default function App() {
  const [selectedMovie, setSelectedMovie] = useState(null);
  const [featured, setFeatured] = useState([]);
  const [loadingFeatured, setLoadingFeatured] = useState(true);
  const [querySeed, setQuerySeed] = useState("");

  useEffect(() => {
    let active = true;
    setLoadingFeatured(true);
    fetchFeatured(12)
      .then((items) => {
        if (active) setFeatured(items);
      })
      .catch(() => {
        if (active) setFeatured([]);
      })
      .finally(() => {
        if (active) setLoadingFeatured(false);
      });
    return () => {
      active = false;
    };
  }, []);

  return (
    <MotionConfig reducedMotion="user">
      <div className="app-shell">
        <header className="masthead">
          <button
            type="button"
            className="wordmark"
            onClick={() => {
              setSelectedMovie(null);
              setQuerySeed("");
            }}
          >
            <span className="wordmark-dot" aria-hidden="true" />
            Reel Index
          </button>
          <span className="masthead-meta">9,742 Films · MovieLens Archive</span>
        </header>

        <section className="hero-section">
          <motion.p
            className="hero-kicker"
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.35 }}
          >
            Editorial Film Recommender
          </motion.p>
          <motion.h1
            className="hero-title"
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.42, delay: 0.05 }}
          >
            Movies worth watching next.
          </motion.h1>
          <motion.p
            className="hero-subtitle"
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.4, delay: 0.1 }}
          >
            Pick a film you already love — we match themes, tags, and viewer taste
            using content, collaborative, and hybrid models.
          </motion.p>

          <SearchBar
            initialQuery={querySeed}
            onSelect={(movie) => {
              setSelectedMovie(movie);
              if (movie) setQuerySeed(movie.clean_title);
              else setQuerySeed("");
            }}
          />

          {selectedMovie && (
            <motion.div
              className="selection-preview"
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.25 }}
            >
              <div>
                <p className="selection-preview-title">
                  {selectedMovie.clean_title}
                  {selectedMovie.year ? ` (${selectedMovie.year})` : ""}
                </p>
                <p className="selection-preview-meta">
                  {(selectedMovie.genres || []).join(" · ")} — Ready to build the full
                  backdrop &amp; recommendations screen next once you approve this home page.
                </p>
              </div>
              <button
                type="button"
                className="text-action"
                onClick={() => {
                  setSelectedMovie(null);
                  setQuerySeed("");
                }}
              >
                Clear
              </button>
            </motion.div>
          )}
        </section>

        <section className="featured-section" aria-label="Essential picks from the archive">
          <div className="section-bar">
            <h2 className="section-title">From the archive</h2>
            <span className="section-label">Top Weighted Ratings</span>
          </div>

          <div className="poster-wall">
            {loadingFeatured
              ? Array.from({ length: 12 }).map((_, idx) => (
                  <div key={idx} className="wall-card" aria-hidden="true">
                    <div className="wall-poster shimmer" />
                    <div
                      className="shimmer"
                      style={{ height: 12, width: "78%", borderRadius: 3 }}
                    />
                    <div
                      className="shimmer"
                      style={{ height: 10, width: "36%", borderRadius: 3 }}
                    />
                  </div>
                ))
              : featured.map((movie, idx) => (
                  <PosterWallCard
                    key={movie.movieId}
                    movie={movie}
                    index={idx}
                    onSelect={(m) => {
                      setSelectedMovie(m);
                      setQuerySeed(m.clean_title);
                    }}
                  />
                ))}
          </div>
        </section>

        <footer className="app-footer">
          <p>MovieLens ml-latest-small · Content, Collaborative &amp; Hybrid</p>
          <p>
            Posters by{" "}
            <a href="https://www.themoviedb.org/" target="_blank" rel="noreferrer">
              TMDB
            </a>
            . Not endorsed or certified by TMDB.
          </p>
        </footer>
      </div>
    </MotionConfig>
  );
}
