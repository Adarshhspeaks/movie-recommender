import { useEffect, useRef, useState } from "react";
import { AnimatePresence, MotionConfig, motion } from "framer-motion";
import { fetchFeatured, fetchIndianCinema, fetchNewReleases } from "./api.js";
import { getBackdropProps, getCardPosterProps } from "./images.js";
import MovieDetailView from "./components/MovieDetailView.jsx";
import Navbar from "./components/Navbar.jsx";
import SearchBar from "./components/SearchBar.jsx";

function ShelfCard({ movie, onSelect }) {
  const [failed, setFailed] = useState(false);
  const [loaded, setLoaded] = useState(false);
  const posterProps = getCardPosterProps(movie);
  const showPoster = posterProps && !failed;
  return (
    <button type="button" className="rec-card shelf-card" onClick={() => onSelect(movie)}>
      <div className="rec-poster-wrap">
        {showPoster ? (
          <>
            {!loaded && <div className="poster-skeleton shimmer-dark" aria-hidden="true" />}
            <img
              src={posterProps.src}
              srcSet={posterProps.srcSet}
              alt={`${movie.clean_title} poster`}
              className={`poster-img ${loaded ? "loaded" : ""}`}
              loading="lazy"
              decoding="async"
              onLoad={() => setLoaded(true)}
              onError={() => setFailed(true)}
            />
          </>
        ) : (
          <div className="rec-poster-fallback" aria-hidden="true">
            {movie.clean_title.slice(0, 1).toUpperCase()}
          </div>
        )}
      </div>
      <div className="rec-body">
        <p className="rec-title">{movie.clean_title}</p>
        <p className="rec-meta">
          {movie.year || "—"}
          {movie.language ? ` · ${movie.language.toUpperCase()}` : ""}
        </p>
      </div>
    </button>
  );
}

export default function App() {
  const [featured, setFeatured] = useState([]);
  const [indianFilms, setIndianFilms] = useState([]);
  const [newReleases, setNewReleases] = useState([]);
  const [activeAccordion, setActiveAccordion] = useState(0);
  const [selectedMovie, setSelectedMovie] = useState(null);
  const [querySeed, setQuerySeed] = useState("");

  const searchRef = useRef(null);
  const featuredRef = useRef(null);
  const showingRef = useRef(null);

  useEffect(() => {
    let active = true;
    fetchFeatured(12)
      .then((items) => {
        if (active) setFeatured(items);
      })
      .catch(() => {
        if (active) setFeatured([]);
      });
    fetchIndianCinema(8)
      .then((items) => {
        if (active) setIndianFilms(items);
      })
      .catch(() => {
        if (active) setIndianFilms([]);
      });
    fetchNewReleases(8)
      .then((items) => {
        if (active) setNewReleases(items);
      })
      .catch(() => {
        if (active) setNewReleases([]);
      });
    return () => {
      active = false;
    };
  }, []);

  const heroMovie = featured[0] || null;
  const spotlightMovie = featured[1] || featured[0] || null;
  const statementMovie = featured[2] || featured[0] || null;
  const showingMovies =
    featured.slice(3, 8).length === 5 ? featured.slice(3, 8) : featured.slice(0, 5);
  const footerMovie = featured[8] || featured[0] || null;

  function scrollToSection(target) {
    if (selectedMovie) {
      setSelectedMovie(null);
      setTimeout(() => scrollToSection(target), 120);
      return;
    }
    if (target === "top") {
      window.scrollTo({ top: 0, behavior: "smooth" });
    } else if (target === "search") {
      searchRef.current?.scrollIntoView({ behavior: "smooth", block: "center" });
      setTimeout(() => {
        document.getElementById("movie-search")?.focus();
      }, 450);
    } else if (target === "featured") {
      featuredRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
    } else if (target === "showing") {
      showingRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  }

  function handleSelectMovie(movie) {
    setSelectedMovie(movie);
    if (movie) setQuerySeed(movie.clean_title);
    else setQuerySeed("");
  }

  return (
    <MotionConfig reducedMotion="user">
      <Navbar onNavigate={scrollToSection} />

      <AnimatePresence mode="wait">
        {selectedMovie ? (
          <MovieDetailView
            key={`detail-${selectedMovie.movieId}`}
            movie={selectedMovie}
            onBack={() => setSelectedMovie(null)}
            onSelectMovie={handleSelectMovie}
          />
        ) : (
          <motion.main
            key="home"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.25 }}
          >
            {/* BAND 1: Pitch-black Hero with full-bleed expanding cinema still */}
            <section className="hero-band">
              <div className="hero-media-wrap">
                {getBackdropProps(heroMovie) && (
                  <motion.img
                    {...getBackdropProps(heroMovie)}
                    alt=""
                    className="hero-media-img"
                    loading="eager"
                    fetchPriority="high"
                    decoding="async"
                    initial={{ scale: 1.08, opacity: 0.45 }}
                    animate={{ scale: 1, opacity: 1 }}
                    transition={{ duration: 1.1, ease: [0.22, 1, 0.36, 1] }}
                  />
                )}
                <div className="hero-media-scrim" />
              </div>

              <motion.div
                className="hero-top"
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.7, ease: [0.22, 1, 0.36, 1] }}
              >
                <h1 className="display-wide">
                  Stories
                  <br />
                  Worth
                </h1>
              </motion.div>

              <motion.div
                className="hero-mid-note"
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                transition={{ duration: 0.6, delay: 0.35 }}
              >
                <p>
                  A home for thoughtful cinema, sharp matches, and films that stay
                  with you long after the first frame.
                </p>
              </motion.div>

              <div className="hero-bottom">
                <motion.div
                  className="edge-row"
                  initial={{ opacity: 0, y: 24 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ duration: 0.75, delay: 0.12, ease: [0.22, 1, 0.36, 1] }}
                >
                  <span className="display-wide hero-bottom-big">Staying</span>
                  <span className="display-wide hero-bottom-big">For.</span>
                </motion.div>

                <button
                  type="button"
                  className="hero-cta-row"
                  onClick={() => scrollToSection("search")}
                >
                  <span className="display-wide hero-cta-label">Explore Films</span>
                  <span className="hero-cta-arrow" aria-hidden="true">
                    →
                  </span>
                </button>
              </div>
            </section>

            {/* BAND 2: Cream — FEATURED FILMS + Poster Autocomplete Search */}
            <section className="cream-band" ref={featuredRef}>
              <div className="edge-row cream-header">
                <h2 className="display-wide">Featured</h2>
                <span className="display-wide">Films</span>
              </div>

              <div className="search-stage" ref={searchRef}>
                <SearchBar initialQuery={querySeed} onSelect={handleSelectMovie} />
              </div>

              <div className="spotlight-wrap">
                {spotlightMovie ? (
                  <>
                    <p className="spotlight-meta">
                      {spotlightMovie.year || "—"} ·{" "}
                      {(spotlightMovie.genres || []).slice(0, 2).join(", ")}
                    </p>
                    <button
                      type="button"
                      className="spotlight-card"
                      onClick={() => handleSelectMovie(spotlightMovie)}
                    >
                      <div className="spotlight-frame">
                        {getBackdropProps(spotlightMovie) ? (
                          <motion.img
                            layoutId={`movie-media-${spotlightMovie.movieId}`}
                            {...getBackdropProps(spotlightMovie)}
                            alt={`${spotlightMovie.clean_title} still`}
                            loading="lazy"
                            decoding="async"
                          />
                        ) : (
                          <div className="shimmer-dark" style={{ width: "100%", height: "100%" }} />
                        )}
                      </div>
                      <h3 className="display-wide spotlight-title">
                        {spotlightMovie.clean_title}
                      </h3>
                    </button>
                  </>
                ) : (
                  <div className="spotlight-frame shimmer-light" aria-hidden="true" />
                )}
              </div>
            </section>

            {/* BAND 3: Black Statement — FILMS THAT LEAVE A TRACE. */}
            <section className="statement-band">
              <div className="statement-still">
                {getBackdropProps(statementMovie) ? (
                  <motion.img
                    {...getBackdropProps(statementMovie)}
                    alt={statementMovie ? `${statementMovie.clean_title} still` : ""}
                    loading="lazy"
                    decoding="async"
                    initial={{ scale: 1.06 }}
                    whileInView={{ scale: 1 }}
                    viewport={{ once: true, amount: 0.4 }}
                    transition={{ duration: 0.9, ease: [0.22, 1, 0.36, 1] }}
                  />
                ) : (
                  <div className="shimmer-dark" style={{ width: "100%", height: "100%" }} />
                )}
              </div>
              <h2 className="display-wide statement-title">
                Films That
                <br />
                Leave A Trace.
              </h2>
            </section>

            {/* BAND 4: Cream — NOW SHOWING Interactive 5-Panel Accordion */}
            <section className="showing-band" ref={showingRef}>
              <div className="edge-row showing-header">
                <h2 className="display-wide">Now</h2>
                <span className="display-wide">Showing</span>
              </div>

              <div className="accordion-rail">
                {showingMovies.length > 0
                  ? showingMovies.map((movie, idx) => {
                      const isExpanded = activeAccordion === idx;
                      return (
                        <button
                          key={movie.movieId}
                          type="button"
                          className={`acc-panel ${isExpanded ? "expanded" : ""}`}
                          onMouseEnter={() => setActiveAccordion(idx)}
                          onFocus={() => setActiveAccordion(idx)}
                          onClick={() => {
                            if (isExpanded) {
                              handleSelectMovie(movie);
                            } else {
                              setActiveAccordion(idx);
                            }
                          }}
                        >
                          {getBackdropProps(movie) && (
                            <motion.img
                              layoutId={`movie-media-${movie.movieId}`}
                              {...getBackdropProps(movie)}
                              alt={`${movie.clean_title} still`}
                              loading="lazy"
                              decoding="async"
                            />
                          )}
                          <div className="acc-scrim" />
                          <span className="acc-num">{idx + 1}.</span>
                          <span className="acc-vertical-title">{movie.clean_title}</span>
                          <div className="acc-caption">
                            <p className="acc-title">{movie.clean_title}</p>
                            <p className="acc-meta">
                              {(movie.genres || []).slice(0, 2).join(", ")} ·{" "}
                              {movie.year || "—"}
                            </p>
                          </div>
                        </button>
                      );
                    })
                  : Array.from({ length: 5 }).map((_, idx) => (
                      <div
                        key={idx}
                        className={`acc-panel shimmer-light ${idx === 0 ? "expanded" : ""}`}
                        aria-hidden="true"
                      />
                    ))}
              </div>

              <button
                type="button"
                className="showing-footer-link"
                onClick={() => scrollToSection("search")}
              >
                Explore all films <span aria-hidden="true">→</span>
              </button>
            </section>

            {/* BAND 5: Black — INDIAN CINEMA */}
            {indianFilms.length > 0 && (
              <section className="shelf-band shelf-dark">
                <div className="edge-row shelf-header">
                  <h2 className="display-wide">Indian</h2>
                  <span className="display-wide">Cinema</span>
                </div>
                <div className="rec-grid">
                  {indianFilms.map((movie) => (
                    <ShelfCard key={movie.movieId} movie={movie} onSelect={handleSelectMovie} />
                  ))}
                </div>
              </section>
            )}

            {/* BAND 6: Cream — NEW RELEASES (2019-Present) */}
            {newReleases.length > 0 && (
              <section className="shelf-band shelf-cream">
                <div className="edge-row shelf-header">
                  <h2 className="display-wide">New</h2>
                  <span className="display-wide">Releases</span>
                </div>
                <div className="rec-grid">
                  {newReleases.map((movie) => (
                    <ShelfCard key={movie.movieId} movie={movie} onSelect={handleSelectMovie} />
                  ))}
                </div>
              </section>
            )}
          </motion.main>
        )}
      </AnimatePresence>

      {/* BAND 5: Black Footer */}
      <footer className="qh-footer">
        {getBackdropProps(footerMovie) && (
          <img
            {...getBackdropProps(footerMovie)}
            alt=""
            className="qh-footer-bg"
            loading="lazy"
            decoding="async"
          />
        )}

        <div className="qh-footer-content">
          <div>
            <p className="footer-block-label">(Models)</p>
            <p className="footer-block-links">
              Content TF-IDF · Collaborative Item-KNN · Tunable Hybrid
            </p>
          </div>
          <div>
            <p className="footer-block-label">(Attribution)</p>
            <p className="footer-block-links">
              MovieLens ml-latest-small · Posters &amp; stills by{" "}
              <a href="https://www.themoviedb.org/" target="_blank" rel="noreferrer">
                TMDB
              </a>
            </p>
          </div>
        </div>

        <div className="qh-footer-bottom">
          <span>Quiet Frame 2026</span>
          <span>
            This product uses the{" "}
            <a href="https://www.themoviedb.org/" target="_blank" rel="noreferrer">
              TMDB API
            </a>{" "}
            but is not endorsed or certified by TMDB.
          </span>
          <span>9,742 Films Indexed</span>
        </div>
      </footer>
    </MotionConfig>
  );
}
