const TMDB_IMG_BASE = "https://image.tmdb.org/t/p";

function extractPath(movie, pathKey, urlKey) {
  if (movie?.[pathKey]) return movie[pathKey];
  const url = movie?.[urlKey];
  if (!url) return null;
  const match = url.match(/image\.tmdb\.org\/t\/p\/[^/]+(\/.+)$/);
  return match ? match[1] : null;
}

export function getSearchThumbUrl(movie) {
  const path = extractPath(movie, "poster_path", "poster_url");
  return path ? `${TMDB_IMG_BASE}/w92${path}` : movie?.poster_url || null;
}

export function getCardPosterProps(movie) {
  const path = extractPath(movie, "poster_path", "poster_url");
  if (!path) {
    return movie?.poster_url ? { src: movie.poster_url } : null;
  }
  return {
    src: `${TMDB_IMG_BASE}/w342${path}`,
    srcSet: `${TMDB_IMG_BASE}/w342${path} 1x, ${TMDB_IMG_BASE}/w500${path} 2x`,
  };
}

export function getBackdropProps(movie) {
  const path = extractPath(movie, "backdrop_path", "backdrop_url");
  if (!path) {
    return getCardPosterProps(movie);
  }
  return {
    src: `${TMDB_IMG_BASE}/w1280${path}`,
    srcSet: `${TMDB_IMG_BASE}/w780${path} 780w, ${TMDB_IMG_BASE}/w1280${path} 1280w`,
    sizes: "(max-width: 768px) 780px, 1280px",
  };
}
