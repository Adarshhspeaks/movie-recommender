import { useEffect, useRef, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { searchMovies } from "../api.js";
import { getSearchThumbUrl } from "../images.js";

function PosterThumb({ movie }) {
  const [failed, setFailed] = useState(false);
  const [loaded, setLoaded] = useState(false);
  const thumbUrl = getSearchThumbUrl(movie);
  const showImage = thumbUrl && !failed;
  return (
    <div className="suggestion-thumb">
      {showImage ? (
        <img
          src={thumbUrl}
          alt=""
          className={`poster-img ${loaded ? "loaded" : ""}`}
          loading="lazy"
          decoding="async"
          onLoad={() => setLoaded(true)}
          onError={() => setFailed(true)}
        />
      ) : (
        <span className="thumb-fallback" aria-hidden="true">
          {movie.clean_title.slice(0, 1).toUpperCase()}
        </span>
      )}
    </div>
  );
}

export default function SearchBar({ onSelect, initialQuery = "" }) {
  const [query, setQuery] = useState(initialQuery);
  const [suggestions, setSuggestions] = useState([]);
  const [open, setOpen] = useState(false);
  const [activeIndex, setActiveIndex] = useState(-1);
  const [loading, setLoading] = useState(false);
  const [hasSearched, setHasSearched] = useState(false);
  const [searchError, setSearchError] = useState(null);
  const containerRef = useRef(null);

  useEffect(() => {
    setQuery(initialQuery);
  }, [initialQuery]);

  useEffect(() => {
    const trimmed = query.trim();
    if (!trimmed) {
      setSuggestions([]);
      setSearchError(null);
      setLoading(false);
      setHasSearched(false);
      setOpen(false);
      return;
    }

    const controller = new AbortController();
    setLoading(true);
    setSearchError(null);
    setHasSearched(false);

    const timer = setTimeout(async () => {
      try {
        const results = await searchMovies(trimmed, 7, controller.signal);
        if (controller.signal.aborted) return;
        setSuggestions(results);
        setActiveIndex(-1);
        setHasSearched(true);
        setOpen(true);
      } catch (err) {
        if (err?.name === "AbortError" || controller.signal.aborted) return;
        setSuggestions([]);
        setHasSearched(true);
        setSearchError("Unable to reach the film catalogue right now.");
        setOpen(true);
      } finally {
        if (!controller.signal.aborted) {
          setLoading(false);
        }
      }
    }, 150);

    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [query]);

  useEffect(() => {
    function handleOutside(event) {
      if (containerRef.current && !containerRef.current.contains(event.target)) {
        setOpen(false);
      }
    }
    document.addEventListener("mousedown", handleOutside);
    return () => document.removeEventListener("mousedown", handleOutside);
  }, []);

  function choose(movie) {
    setQuery(movie.clean_title);
    setOpen(false);
    setSuggestions([]);
    onSelect(movie);
  }

  function handleKeyDown(event) {
    if (!open || suggestions.length === 0) return;
    if (event.key === "ArrowDown") {
      event.preventDefault();
      setActiveIndex((prev) => (prev + 1) % suggestions.length);
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      setActiveIndex((prev) => (prev <= 0 ? suggestions.length - 1 : prev - 1));
    } else if (event.key === "Enter" && activeIndex >= 0) {
      event.preventDefault();
      choose(suggestions[activeIndex]);
    } else if (event.key === "Escape") {
      setOpen(false);
    }
  }

  const showDropdown =
    open && (loading || searchError || suggestions.length > 0 || query.trim().length > 0);

  return (
    <div className="search-wrap" ref={containerRef}>
      <label className="sr-only" htmlFor="movie-search">
        Search for a film
      </label>
      <div className="search-input-box">
        <svg
          className="search-icon"
          width="20"
          height="20"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.6"
          aria-hidden="true"
        >
          <circle cx="11" cy="11" r="7" />
          <path d="m20 20-3.5-3.5" />
        </svg>
        <input
          id="movie-search"
          type="text"
          value={query}
          onChange={(e) => {
            setQuery(e.target.value);
            setOpen(true);
          }}
          onFocus={() => {
            if (suggestions.length > 0) setOpen(true);
          }}
          onKeyDown={handleKeyDown}
          placeholder="Search a film title..."
          autoComplete="off"
          role="combobox"
          aria-expanded={showDropdown}
          aria-controls="movie-suggestions"
          aria-autocomplete="list"
        />
        {query && (
          <button
            type="button"
            className="clear-btn"
            aria-label="Clear search"
            onClick={() => {
              setQuery("");
              setSuggestions([]);
              setSearchError(null);
              setOpen(false);
              onSelect(null);
            }}
          >
            ×
          </button>
        )}
      </div>

      <AnimatePresence>
        {showDropdown && (
          <motion.ul
            id="movie-suggestions"
            className="suggestions-list"
            role="listbox"
            initial={{ opacity: 0, y: 6 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: 4 }}
            transition={{ duration: 0.16, ease: "easeOut" }}
          >
            {loading &&
              Array.from({ length: 3 }).map((_, idx) => (
                <li key={idx} className="suggestion-item" aria-hidden="true">
                  <div className="skeleton-thumb shimmer-light" />
                  <div className="suggestion-meta">
                    <div
                      className="shimmer-light"
                      style={{ height: 14, width: "60%", borderRadius: 2 }}
                    />
                    <div
                      className="shimmer-light"
                      style={{ height: 10, width: "38%", borderRadius: 2, marginTop: 4 }}
                    />
                  </div>
                </li>
              ))}

            {!loading && searchError && (
              <li className="suggestion-empty">{searchError}</li>
            )}

            {!loading && hasSearched && !searchError && suggestions.length === 0 && (
              <li className="suggestion-empty">
                No films found for &ldquo;{query.trim()}&rdquo;.
              </li>
            )}

            {!loading &&
              !searchError &&
              suggestions.map((movie, idx) => (
                <li
                  key={movie.movieId}
                  role="option"
                  aria-selected={idx === activeIndex}
                  className={`suggestion-item ${idx === activeIndex ? "active" : ""}`}
                  onMouseDown={() => choose(movie)}
                >
                  <PosterThumb movie={movie} />
                  <div className="suggestion-meta">
                    <span className="suggestion-title">
                      {movie.clean_title}
                      {movie.year ? (
                        <span className="suggestion-year">{movie.year}</span>
                      ) : null}
                    </span>
                    <span className="suggestion-genres">
                      {(movie.genres || []).slice(0, 3).join(" · ")}
                    </span>
                  </div>
                  <span className="suggestion-arrow" aria-hidden="true">
                    →
                  </span>
                </li>
              ))}
          </motion.ul>
        )}
      </AnimatePresence>
    </div>
  );
}
