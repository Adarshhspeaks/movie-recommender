import { useEffect, useState } from "react";

function formatClock(date) {
  return date.toLocaleTimeString("en-US", {
    hour: "2-digit",
    minute: "2-digit",
    hour12: true,
  });
}

export default function Navbar({ onNavigate }) {
  const [time, setTime] = useState(() => formatClock(new Date()));
  const [menuOpen, setMenuOpen] = useState(false);

  useEffect(() => {
    const id = setInterval(() => setTime(formatClock(new Date())), 30000);
    return () => clearInterval(id);
  }, []);

  function go(target) {
    setMenuOpen(false);
    onNavigate(target);
  }

  return (
    <header className="qh-nav">
      <button type="button" className="qh-brand" onClick={() => go("top")}>
        <svg
          width="18"
          height="18"
          viewBox="0 0 64 64"
          fill="none"
          aria-hidden="true"
        >
          <rect x="8" y="12" width="48" height="40" rx="4" stroke="currentColor" strokeWidth="5" />
          <line x1="19" y1="12" x2="19" y2="52" stroke="currentColor" strokeWidth="3.5" />
          <line x1="45" y1="12" x2="45" y2="52" stroke="currentColor" strokeWidth="3.5" />
          <rect x="25" y="25" width="14" height="14" rx="1.5" fill="currentColor" />
        </svg>
        Quiet Frame
      </button>

      {menuOpen && (
        <nav className="qh-nav-links" aria-label="Primary navigation">
          <button type="button" className="qh-nav-link" onClick={() => go("top")}>
            <sup>1.</sup>Home
          </button>
          <button type="button" className="qh-nav-link" onClick={() => go("featured")}>
            <sup>2.</sup>Featured
          </button>
          <button type="button" className="qh-nav-link" onClick={() => go("showing")}>
            <sup>3.</sup>Showing
          </button>
          <button type="button" className="qh-nav-link" onClick={() => go("search")}>
            <sup>4.</sup>Search
          </button>
        </nav>
      )}

      <div className="qh-nav-right">
        <button
          type="button"
          className="qh-nav-link"
          aria-expanded={menuOpen}
          onClick={() => setMenuOpen((prev) => !prev)}
        >
          <sup>0.</sup>
          {menuOpen ? "Close" : "Menu"}
        </button>
        <span className="qh-clock" aria-label={`Current time ${time}`}>
          <span className="qh-clock-dot" aria-hidden="true" />
          {time}
        </span>
      </div>
    </header>
  );
}
