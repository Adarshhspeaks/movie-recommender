const API_BASE = (import.meta.env.VITE_API_URL || "http://localhost:8000").replace(/\/$/, "");

export async function searchMovies(query, limit = 8, signal, filters = {}) {
  const params = new URLSearchParams({ q: query, limit: String(limit) });
  if (filters.language) params.set("language", filters.language);
  if (filters.minYear) params.set("min_year", String(filters.minYear));
  if (filters.maxYear) params.set("max_year", String(filters.maxYear));
  const res = await fetch(`${API_BASE}/movies?${params}`, { signal });
  if (!res.ok) {
    throw new Error("Could not search movies right now.");
  }
  const data = await res.json();
  return data.results || [];
}

export async function fetchGenres() {
  const res = await fetch(`${API_BASE}/genres`);
  if (!res.ok) {
    throw new Error("Could not load genres.");
  }
  const data = await res.json();
  return data.genres || [];
}

export async function fetchLanguages() {
  const res = await fetch(`${API_BASE}/languages`);
  if (!res.ok) {
    return { languages: [], year_range: { min: 1902, max: 2026 } };
  }
  return res.json();
}

export async function fetchFeatured(limit = 12) {
  const params = new URLSearchParams({ limit: String(limit) });
  const res = await fetch(`${API_BASE}/featured?${params}`);
  if (!res.ok) {
    throw new Error("Could not load featured films.");
  }
  const data = await res.json();
  return data.results || [];
}

export async function fetchIndianCinema(limit = 12) {
  const params = new URLSearchParams({ limit: String(limit) });
  const res = await fetch(`${API_BASE}/indian-cinema?${params}`);
  if (!res.ok) return [];
  const data = await res.json();
  return data.results || [];
}

export async function fetchNewReleases(limit = 12) {
  const params = new URLSearchParams({ limit: String(limit) });
  const res = await fetch(`${API_BASE}/new-releases?${params}`);
  if (!res.ok) return [];
  const data = await res.json();
  return data.results || [];
}

export async function fetchRecommendations({
  movieId,
  model,
  weight,
  genres,
  language,
  minYear,
  maxYear,
  limit = 12,
}) {
  const params = new URLSearchParams({
    movie_id: String(movieId),
    model,
    limit: String(limit),
  });
  if (model === "hybrid") {
    params.set("weight", String(weight));
  }
  if (genres && genres.length > 0) {
    params.set("genres", genres.join(","));
  }
  if (language) params.set("language", language);
  if (minYear) params.set("min_year", String(minYear));
  if (maxYear) params.set("max_year", String(maxYear));

  const res = await fetch(`${API_BASE}/recommendations?${params}`);
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const detail = data?.detail;
    const message =
      typeof detail === "string"
        ? detail
        : detail?.message || "Could not load recommendations.";
    const err = new Error(message);
    err.suggestions = Array.isArray(detail?.suggestions) ? detail.suggestions : [];
    throw err;
  }
  return data;
}
