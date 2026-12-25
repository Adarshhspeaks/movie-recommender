import { useState } from "react";

export default function MovieCard({ movie }) {
  const [imgFailed, setImgFailed] = useState(false);
  const showPoster = movie.poster_url && !imgFailed;

  return (
    <article className="movie-card">
      <div className="poster-wrap">
        {showPoster ? (
          <img
            src={movie.poster_url}
            alt={`${movie.clean_title} poster`}
            loading="lazy"
            onError={() => setImgFailed(true)}
          />
        ) : (
          <div className="poster-fallback" aria-hidden="true">
            <span>{movie.clean_title.slice(0, 1).toUpperCase()}</span>
          </div>
        )}
        {typeof movie.score === "number" && (
          <span className="score-badge">{movie.score.toFixed(2)}</span>
        )}
      </div>

      <div className="card-body">
        <h3 className="card-title">
          {movie.clean_title}
          {movie.year ? <span className="card-year"> ({movie.year})</span> : null}
        </h3>
        <div className="genre-chips">
          {(movie.genres || []).slice(0, 3).map((genre) => (
            <span key={genre} className="chip">
              {genre}
            </span>
          ))}
        </div>
      </div>
    </article>
  );
}
