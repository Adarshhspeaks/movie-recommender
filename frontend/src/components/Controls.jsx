const MODELS = [
  { id: "hybrid", label: "Hybrid" },
  { id: "content", label: "Content (TF-IDF)" },
  { id: "collaborative", label: "Collaborative (Item-KNN)" },
];

export default function Controls({ model, onModelChange, weight, onWeightChange }) {
  return (
    <div className="controls-row">
      <div className="control-group">
        <span className="control-label">Recommendation model</span>
        <div className="segmented" role="group" aria-label="Recommendation model">
          {MODELS.map((item) => (
            <button
              key={item.id}
              type="button"
              className={`seg-btn ${model === item.id ? "active" : ""}`}
              onClick={() => onModelChange(item.id)}
            >
              {item.label}
            </button>
          ))}
        </div>
      </div>

      {model === "hybrid" && (
        <div className="control-group slider-group">
          <div className="slider-header">
            <label className="control-label" htmlFor="weight-slider" style={{ margin: 0 }}>
              Content weight
            </label>
            <span className="subtle">
              {Math.round(weight * 100)}% content · {Math.round((1 - weight) * 100)}% collab
            </span>
          </div>
          <input
            id="weight-slider"
            type="range"
            min="0"
            max="1"
            step="0.05"
            value={weight}
            onChange={(e) => onWeightChange(Number(e.target.value))}
          />
        </div>
      )}
    </div>
  );
}
