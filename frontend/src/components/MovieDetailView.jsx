import { useCallback, useEffect, useState } from "react";
import { motion } from "framer-motion";
import { fetchGenres, fetchLanguages, fetchRecommendations } from "../api.js";
import { getBackdropProps, getCardPosterProps } from "../images.js";

const MODEL_OPTIONS = [
  { id: "content", label: "Content" },
  { id: "collaborative", label: "Collaborative" },
  { id: "hybrid", label: "Hybrid" },
];

function RecCard({ movie, index, onSelect }) {
  const [failed, setFailed] = useState(false);
  const [loaded, setLoaded] = useState(false);
  const posterProps = getCardPosterProps(movie);
  const showPoster = posterProps && !failed;
  const matchPct =
    typeof movie.score === "number" ? Math.round(Math.min(Math.max(movie.score, 0), 1) * 100) : null;

  return (
    <motion.button
      type="button"
      className="rec-card"
      onClick={() => onSelect(movie)}
      initial={{ opacity: 0, y: 18 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.42, delay: Math.min(index * 0.045, 0.45), ease: [0.22, 1, 0.36, 1] }}
    >
      <div className="rec-poster-wrap">
        {showPoster ? (
          <>
            {!loaded && <div className="poster-skeleton shimmer-light" aria-hidden="true" />}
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

        <div className="rec-hover-overlay">
          {matchPct !== null && (
            <span className="rec-match">{matchPct}% Match</span>
          )}
          {movie.reason && <p className="rec-reason">{movie.reason}</p>}
        </div>
      </div>

      <div className="rec-body">
        <p className="rec-title">{movie.clean_title}</p>
        <p className="rec-meta">
          {movie.year || "—"}
          {movie.language ? ` · ${movie.language.toUpperCase()}` : ""}
          {movie.genres?.length ? ` · ${movie.genres.slice(0, 2).join(", ")}` : ""}
        </p>
      </div>
    </motion.button>
  );
}

export default function MovieDetailView({ movie, onBack, onSelectMovie }) {
  const isContentOnlyInit = movie?.has_ratings === false;
  const [model, setModel] = useState(isContentOnlyInit ? "content" : "hybrid");
  const [weight, setWeight] = useState(0.3);
  const [genres, setGenres] = useState([]);
  const [languages, setLanguages] = useState([]);
  const [selectedGenres, setSelectedGenres] = useState([]);
  const [selectedLanguage, setSelectedLanguage] = useState("");
  const [minYear, setMinYear] = useState("");
  const [maxYear, setMaxYear] = useState("");
  const [results, setResults] = useState([]);
  const [movieMeta, setMovieMeta] = useState(movie);
  const [contentOnly, setContentOnly] = useState(isContentOnlyInit);
  const [notice, setNotice] = useState(null);
  const [fallbackUsed, setFallbackUsed] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    const unrated = movie?.has_ratings === false;
    setMovieMeta(movie);
    setContentOnly(unrated);
    if (unrated) setModel("content");
    window.scrollTo({ top: 0, behavior: "smooth" });
  }, [movie]);

  useEffect(() => {
    fetchGenres().then(setGenres).catch(() => setGenres([]));
    fetchLanguages()
      .then((data) => setLanguages(data.languages || []))
      .catch(() => setLanguages([]));
  }, []);

  const load = useCallback(async () => {
    if (!movie?.movieId) return;
    setLoading(true);
    setError(null);
    try {
      const data = await fetchRecommendations({
        movieId: movie.movieId,
        model: contentOnly ? "content" : model,
        weight,
        genres: selectedGenres,
        language: selectedLanguage || undefined,
        minYear: minYear ? Number(minYear) : undefined,
        maxYear: maxYear ? Number(maxYear) : undefined,
        limit: 12,
      });
      if (data.movie) setMovieMeta(data.movie);
      setResults(data.results || []);
      setFallbackUsed(Boolean(data.fallback));
      setContentOnly(Boolean(data.content_only));
      setNotice(data.notice || null);
      if (data.content_only && model !== "content") {
        setModel("content");
      }
    } catch (err) {
      setResults([]);
      setFallbackUsed(false);
      setError(err.message || "Could not load recommendations.");
    } finally {
      setLoading(false);
    }
  }, [movie?.movieId, model, weight, selectedGenres, selectedLanguage, minYear, maxYear, contentOnly]);

  useEffect(() => {
    load();
  }, [load]);

  function toggleGenre(genre) {
    setSelectedGenres((prev) =>
      prev.includes(genre) ? prev.filter((g) => g !== genre) : [...prev, genre]
    );
  }

  function clearAllFilters() {
    setSelectedGenres([]);
    setSelectedLanguage("");
    setMinYear("");
    setMaxYear("");
  }

  const hasFilters = Boolean(selectedGenres.length || selectedLanguage || minYear || maxYear);
  const backdropProps = getBackdropProps(movieMeta);

  return (
    <motion.div
      className="detail-shell"
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      transition={{ duration: 0.3 }}
    >
      {/* Full-width HD TMDB Backdrop Hero */}
      <section className="detail-hero">
        {backdropProps && (
          <motion.img
            layoutId={`movie-media-${movie.movieId}`}
            {...backdropProps}
            alt=""
            className="detail-backdrop-img"
            loading="eager"
            fetchPriority="high"
            decoding="async"
            transition={{ duration: 0.55, ease: [0.22, 1, 0.36, 1] }}
          />
        )}
        <div className="detail-backdrop-scrim" />

        <div className="detail-hero-inner">
          <button type="button" className="detail-back" onClick={onBack}>
            ← Back to archive
          </button>

          <div className="detail-hero-text">
            <p className="detail-kicker">
              {movieMeta?.year || "—"}
              {movieMeta?.language ? ` · ${movieMeta.language.toUpperCase()}` : ""}
              {movieMeta?.genres?.length ? ` · ${movieMeta.genres.join(" / ")}` : ""}
            </p>
            <h1 className="display-wide detail-title">{movieMeta?.clean_title}</h1>
          </div>
        </div>
      </section>

      {/* Cream Editorial Recommendations Band */}
      <section className="detail-cream-band">
        <div className="detail-controls-bar">
          <div className="detail-control-block">
            <span className="detail-label">Model</span>
            <div className="mono-segmented" role="group" aria-label="Recommendation model">
              {MODEL_OPTIONS.map((opt) => {
                const disabled = contentOnly && opt.id !== "content";
                const isActive = model === opt.id;
                return (
                  <button
                    key={opt.id}
                    type="button"
                    disabled={disabled}
                    title={
                      disabled
                        ? "Content-based only — this film has no MovieLens ratings yet."
                        : undefined
                    }
                    className={`mono-seg-btn ${isActive ? "active" : ""} ${disabled ? "disabled" : ""}`}
                    onClick={() => {
                      if (!disabled) setModel(opt.id);
                    }}
                  >
                    {isActive && (
                      <motion.span
                        layoutId="active-model-pill"
                        className="mono-seg-pill"
                        transition={{ duration: 0.28, ease: [0.22, 1, 0.36, 1] }}
                      />
                    )}
                    <span className="mono-seg-label">{opt.label}</span>
                  </button>
                );
              })}
            </div>
          </div>

          {!contentOnly && model === "hybrid" && (
            <div className="detail-control-block detail-slider-block">
              <div className="detail-slider-head">
                <label className="detail-label" htmlFor="detail-weight">
                  Blend
                </label>
                <span className="detail-blend-readout">
                  {Math.round(weight * 100)}% Content / {Math.round((1 - weight) * 100)}% Collaborative
                </span>
              </div>
              <input
                id="detail-weight"
                className="mono-slider"
                type="range"
                min="0"
                max="1"
                step="0.05"
                value={weight}
                onChange={(e) => setWeight(Number(e.target.value))}
              />
            </div>
          )}

          {/* Language & Release Year Filters */}
          <div className="detail-meta-filters">
            {languages.length > 0 && (
              <div className="detail-control-block">
                <label className="detail-label" htmlFor="filter-language">
                  Language
                </label>
                <select
                  id="filter-language"
                  className="mono-select"
                  value={selectedLanguage}
                  onChange={(e) => setSelectedLanguage(e.target.value)}
                >
                  <option value="">All languages</option>
                  {languages.map((lang) => (
                    <option key={lang.code} value={lang.code}>
                      {lang.label}
                    </option>
                  ))}
                </select>
              </div>
            )}

            <div className="detail-control-block">
              <label className="detail-label" htmlFor="filter-year-from">
                Year
              </label>
              <div className="year-range-inputs">
                <input
                  id="filter-year-from"
                  type="number"
                  className="mono-year-input"
                  placeholder="From"
                  min="1900"
                  max="2026"
                  value={minYear}
                  onChange={(e) => setMinYear(e.target.value)}
                />
                <span aria-hidden="true">–</span>
                <input
                  aria-label="To year"
                  type="number"
                  className="mono-year-input"
                  placeholder="To"
                  min="1900"
                  max="2026"
                  value={maxYear}
                  onChange={(e) => setMaxYear(e.target.value)}
                />
              </div>
            </div>
          </div>
        </div>

        {(contentOnly || notice) && (
          <p className="detail-notice" style={{ marginTop: "1.25rem" }}>
            {notice ||
              "Content-based only — this film has no MovieLens ratings yet. Collaborative and Hybrid are disabled."}
          </p>
        )}

        {genres.length > 0 && (
          <div className="detail-genres">
            {genres.map((genre) => {
              const active = selectedGenres.includes(genre);
              return (
                <button
                  key={genre}
                  type="button"
                  className={`mono-pill ${active ? "active" : ""}`}
                  onClick={() => toggleGenre(genre)}
                >
                  {genre}
                </button>
              );
            })}
            {hasFilters && (
              <button
                type="button"
                className="mono-clear-link"
                onClick={clearAllFilters}
              >
                Clear filters
              </button>
            )}
          </div>
        )}

        <div className="edge-row detail-section-head">
          <h2 className="display-wide detail-grid-title">Recommended</h2>
          <span className="detail-count">
            {loading ? "Loading..." : `${results.length} Films`}
          </span>
        </div>

        {fallbackUsed && !loading && (
          <p className="detail-notice">
            Not enough rating history for collaborative matches on this film — showing
            top weighted-rated selections instead.
          </p>
        )}

        {error && (
          <div className="detail-state" role="alert">
            <h3 className="display-wide">Unavailable</h3>
            <p>{error}</p>
            <button type="button" className="mono-btn" onClick={load}>
              Retry
            </button>
          </div>
        )}

        {!error && loading && (
          <div className="rec-grid">
            {Array.from({ length: 8 }).map((_, idx) => (
              <div key={idx} className="rec-card" aria-hidden="true">
                <div className="rec-poster-wrap shimmer-light" />
                <div className="shimmer-light" style={{ height: 14, width: "75%", marginTop: 10 }} />
                <div className="shimmer-light" style={{ height: 11, width: "45%", marginTop: 6 }} />
              </div>
            ))}
          </div>
        )}

        {!error && !loading && results.length === 0 && (
          <div className="detail-state">
            <h3 className="display-wide">No Matches</h3>
            <p>Try clearing a genre, language, or year filter, or switch models.</p>
            {hasFilters && (
              <button
                type="button"
                className="mono-btn"
                onClick={clearAllFilters}
              >
                Clear Filters
              </button>
            )}
          </div>
        )}

        {!error && !loading && results.length > 0 && (
          <div className="rec-grid">
            {results.map((rec, idx) => (
              <RecCard
                key={rec.movieId}
                movie={rec}
                index={idx}
                onSelect={onSelectMovie}
              />
            ))}
          </div>
        )}
      </section>
    </motion.div>
  );
}
