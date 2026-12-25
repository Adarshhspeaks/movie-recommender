import { useEffect, useRef, useState } from "react";
import { searchMovies } from "../api.js";

export default function SearchBar({ onSelect, selectedMovie }) {
  const [query, setQuery] = useState(selectedMovie ? selectedMovie.clean_title : "");
  const [suggestions, setSuggestions] = useState([]);
  const [open, setOpen] = useState(false);
  const [activeIndex, setActiveIndex] = useState(-1);
  const [loading, setLoading] = useState(false);
  const containerRef = useRef(null);

  useEffect(() => {
    const trimmed = query.trim();
    if (!trimmed) {
      setSuggestions([]);
      setOpen(false);
      return;
    }
    if (selectedMovie && trimmed === selectedMovie.clean_title && !open) {
      return;
    }

    const timer = setTimeout(async () => {
      setLoading(true);
      try {
        const results = await searchMovies(trimmed, 8);
        setSuggestions(results);
        setActiveIndex(-1);
        setOpen(true);
      } catch {
        setSuggestions([]);
      } finally {
        setLoading(false);
      }
    }, 220);

    return () => clearTimeout(timer);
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

  return (
    <div className="search-wrap" ref={containerRef}>
      <label className="control-label" htmlFor="movie-search">
        Search for a movie
      </label>
      <div className="search-input-box">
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
          placeholder='Try "matrix", "Toy Story", or "Inception"...'
          autoComplete="off"
        />
        {query && (
          <button
            type="button"
            className="clear-btn"
            aria-label="Clear search"
            onClick={() => {
              setQuery("");
              setSuggestions([]);
              setOpen(false);
              onSelect(null);
            }}
          >
            ×
          </button>
        )}
      </div>

      {open && (loading || suggestions.length > 0) && (
        <ul className="suggestions-list" role="listbox">
          {loading && suggestions.length === 0 && (
            <li className="suggestion-empty">Searching...</li>
          )}
          {suggestions.map((movie, idx) => (
            <li
              key={movie.movieId}
              role="option"
              aria-selected={idx === activeIndex}
              className={`suggestion-item ${idx === activeIndex ? "active" : ""}`}
              onMouseDown={() => choose(movie)}
            >
              <span className="suggestion-title">
                {movie.clean_title}
                {movie.year ? ` (${movie.year})` : ""}
              </span>
              <span className="suggestion-genres">
                {movie.genres.slice(0, 3).join(", ")}
              </span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
