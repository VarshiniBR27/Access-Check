import { Link } from "react-router-dom";
import ScoreBadge from "./ScoreBadge";
import { DemoBadge } from "./UI";

export default function PlaceCard({ place }) {
  return (
    <article className="place-card">
      <div className="place-card-top">
        <span className="eyebrow">{place.category?.name || "Public place"}</span>
        <ScoreBadge score={place.score} compact />
      </div>
      <h3 className="place-card-title">
        <Link to={`/places/${place.id}`}>{place.name}</Link>
      </h3>
      <p className="place-card-location">
        {place.address}, {place.city}
      </p>
      {place.description && <p className="place-card-desc">{place.description}</p>}
      <div className="place-card-footer">
        <span className="small text-muted">
          {place.score?.verified_feature_count ?? 0} of {place.score?.feature_count ?? 10} facilities verified
        </span>
        <Link to={`/places/${place.id}`} className="btn btn-sm btn-outline-primary">
          View details
        </Link>
      </div>
      {place.source === "seed" && <DemoBadge />}
    </article>
  );
}
