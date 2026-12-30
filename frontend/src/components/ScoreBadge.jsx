const CLASS_BY_RATING = {
  "Highly Accessible": "score-good",
  "Partially Accessible": "score-warn",
  "Not Accessible": "score-bad",
  Unverified: "score-neutral",
};

export default function ScoreBadge({ score, compact = false }) {
  const rating = score?.rating || "Unverified";
  const value = score?.score;
  const className = CLASS_BY_RATING[rating] || "score-neutral";
  const label =
    value !== null && value !== undefined ? `${value}/100 - ${rating}` : rating;

  return (
    <span
      className={`score-badge ${className} ${compact ? "score-compact" : ""}`}
      aria-label={`Accessibility rating: ${label}`}
    >
      <span className="score-dot" aria-hidden="true" />
      {label}
    </span>
  );
}
