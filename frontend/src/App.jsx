import { useState } from "react";
import { MotionConfig, motion } from "framer-motion";
import SearchBar from "./components/SearchBar.jsx";

const FEATURED_PICKS = [
  "The Matrix",
  "Pulp Fiction",
  "Toy Story",
  "The Godfather",
];

export default function App() {
  const [selectedMovie, setSelectedMovie] = useState(null);
  const [querySeed, setQuerySeed] = useState("");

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
            Kinoma
          </button>
          <span className="masthead-meta">Catalogue · 9,742 Films</span>
        </header>

        <main className="editorial-hero">
          <motion.p
            className="hero-kicker"
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.45, ease: "easeOut" }}
          >
            A curated film recommender
          </motion.p>

          <motion.h1
            className="hero-title"
            initial={{ opacity: 0, y: 16 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.55, delay: 0.06, ease: "easeOut" }}
          >
            Find the next film
            <br />
            worth <em>staying up</em> for.
          </motion.h1>

          <motion.p
            className="hero-subtitle"
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5, delay: 0.14, ease: "easeOut" }}
          >
            Start with one film you love. We match themes, tags, and viewer taste
            from the MovieLens archive.
          </motion.p>

          <motion.div
            initial={{ opacity: 0, y: 14 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5, delay: 0.22, ease: "easeOut" }}
          >
            <SearchBar
              initialQuery={querySeed}
              onSelect={(movie) => {
                setSelectedMovie(movie);
                if (!movie) setQuerySeed("");
              }}
            />
          </motion.div>

          <motion.div
            className="hero-picks"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            transition={{ duration: 0.5, delay: 0.34 }}
          >
            <span>Try:</span>
            {FEATURED_PICKS.map((title) => (
              <button
                key={title}
                type="button"
                className="pick-link"
                onClick={() => setQuerySeed(title)}
              >
                {title}
              </button>
            ))}
          </motion.div>

          {selectedMovie && (
            <motion.div
              className="selection-preview"
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.3 }}
            >
              <div>
                <p className="selection-preview-title">
                  {selectedMovie.clean_title}
                  {selectedMovie.year ? ` (${selectedMovie.year})` : ""}
                </p>
                <p className="selection-preview-meta">
                  {(selectedMovie.genres || []).join(" · ")} — Selected film screen &amp;
                  editorial recommendations grid coming right after your feedback.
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
        </main>

        <footer className="app-footer">
          <p>Built on MovieLens ml-latest-small · Content, Collaborative &amp; Hybrid</p>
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
