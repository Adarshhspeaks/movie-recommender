const API_BASE = (import.meta.env.VITE_API_URL || "http://localhost:8000").replace(/\/$/, "");

export async function searchMovies(query, limit = 8, signal) {
  const params = new URLSearchParams({ q: query, limit: String(limit) });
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

export async function fetchFeatured(limit = 12) {
  const params = new URLSearchParams({ limit: String(limit) });
  const res = await fetch(`${API_BASE}/featured?${params}`);
  if (!res.ok) {
    throw new Error("Could not load featured films.");
  }
  const data = await res.json();
  return data.results || [];
}

export async function fetchRecommendations({ movieId, model, weight, genres, limit = 10 }) {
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
