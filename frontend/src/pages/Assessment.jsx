import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api, formatDateTime } from "../api";
import ScoreBadge from "../components/ScoreBadge";
import { BreakdownPanel } from "../components/AccessibilitySections";
import { ErrorAlert, Spinner, StatusBadge, usePageTitle } from "../components/UI";

function statusText(feature) {
  if (!feature.verified) return "Not verified";
  return feature.status === "present" ? "Present" : "Absent";
}

export default function Assessment() {
  const { id } = useParams();
  const [place, setPlace] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  usePageTitle("Accessibility assessment");

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    api(`/api/places/${id}`)
      .then((data) => {
        if (!cancelled) setPlace(data.place);
      })
      .catch((err) => {
        if (!cancelled) setError(err);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [id]);

  if (loading) {
    return (
      <div className="container section">
        <Spinner label="Loading assessment" />
      </div>
    );
  }
  if (error) {
    return (
      <div className="container section">
        <ErrorAlert error={error} />
      </div>
    );
  }
  if (!place) return null;

  const score = place.score || {};
  const verified = place.features.filter((feature) => feature.verified);
  const unknown = place.features.filter((feature) => !feature.verified);
  const present = verified.filter((feature) => feature.status === "present");
  const absent = verified.filter((feature) => feature.status === "absent");
  const percentage =
    score.total_weight > 0 ? Math.round((100 * (score.evaluated_weight || 0)) / score.total_weight) : 0;

  return (
    <div className="container section">
      <nav aria-label="Breadcrumb" className="breadcrumb-nav">
        <Link to={`/places/${place.id}`}>{place.name}</Link>
        <span aria-hidden="true">/</span>
        <span>Assessment</span>
      </nav>

      <div className="page-heading">
        <p className="eyebrow">Accessibility assessment</p>
        <h1>{place.name}</h1>
        <p className="text-muted">
          Weighted score calculated from administrator-verified facility reports only.
        </p>
      </div>

      <div className="assessment-summary">
        <div className="assessment-score">
          <span className="assessment-score-number">
            {score.score !== null && score.score !== undefined ? score.score : "--"}
          </span>
          <span className="assessment-score-max">/ 100</span>
          <ScoreBadge score={place.score} />
        </div>
        <div className="assessment-stats">
          <div>
            <span className="assessment-stat-value">{verified.length}</span>
            <span className="assessment-stat-label">Verified facilities</span>
          </div>
          <div>
            <span className="assessment-stat-value">{present.length}</span>
            <span className="assessment-stat-label">Present</span>
          </div>
          <div>
            <span className="assessment-stat-value">{absent.length}</span>
            <span className="assessment-stat-label">Absent</span>
          </div>
          <div>
            <span className="assessment-stat-value">{unknown.length}</span>
            <span className="assessment-stat-label">Not verified</span>
          </div>
        </div>
      </div>

      <section className="content-card mt-4" aria-labelledby="category-heading">
        <div className="content-card-head">
          <div>
            <h2 id="category-heading">Category accessibility breakdown</h2>
            <p className="text-muted mb-0">
              Mobility, visual, hearing and emergency scores are calculated separately so one
              category cannot hide a critical gap in another.
            </p>
          </div>
        </div>
        <div className="row g-4">
          <div className="col-lg-7">
            <BreakdownPanel breakdown={place.breakdown} />
          </div>
          <div className="col-lg-5">
            <ul className="method-list">
              <li>Mobility covers entrances, ramps, lifts, restrooms, parking and pathways.</li>
              <li>Visual covers tactile flooring, braille signage, audio lift announcements and visual indicators.</li>
              <li>Hearing covers visual fire alarms, visual lift indicators and emergency call buttons.</li>
              <li>Emergency covers accessible exits, evacuation routes, alarms, first aid and assistance staff.</li>
              <li>
                Classification is Fully Accessible, Partially Accessible, Not Accessible or
                Unverified. Critical flags highlight gaps such as blocked routes or a broken lift.
              </li>
            </ul>
          </div>
        </div>
      </section>

      <div className="row g-4 mt-1">
        <div className="col-lg-8">
          <section className="content-card" aria-labelledby="formula-heading">
            <h2 id="formula-heading">Scoring methodology</h2>
            <div className="formula-box">
              <p className="formula">
                score = 100 x (weight of verified facilities present)
                <span className="formula-divider">/</span>
                (weight of all verified facilities)
              </p>
            </div>
            <ul className="method-list">
              <li>
                Each of the ten facilities carries a weight between 8 and 12. The weights add up to
                100.
              </li>
              <li>
                Only verified findings are counted. Facilities with no verified report are excluded
                from both the numerator and the denominator.
              </li>
              <li>
                A verified missing facility (for example, no accessible restroom) lowers the score.
              </li>
              <li>
                Ratings: 80 and above is Highly Accessible, 50 to 79.9 is Partially Accessible, and
                below 50 is Not Accessible.
              </li>
              <li>
                If no facility has been verified, the place is shown as Unverified with no score.
              </li>
              <li>
                AI photo analysis never feeds into this score. It is a separate, clearly labelled
                suggestion for human reviewers.
              </li>
            </ul>
            <div className="calculation-table">
              <p className="mb-2">
                <strong>Current calculation</strong>
              </p>
              <p className="mb-1">
                Present weight: {score.present_weight || 0} of verified weight{" "}
                {score.evaluated_weight || 0} (catalogue total {score.total_weight || 100}).
              </p>
              <p className="mb-1">
                Verified coverage: {percentage}% of the catalogue weight.
              </p>
              <p className="mb-0 text-muted small">
                Last calculated {formatDateTime(score.computed_at)}. Verified facility reports:{" "}
                {place.verified_reports}.
              </p>
            </div>
          </section>
        </div>
        <div className="col-lg-4">
          <div className="content-card">
            <h2>Contribute evidence</h2>
            <p className="text-muted">
              Found a new ramp, a broken lift or an accessible restroom that is missing from this
              assessment? Submit a report with a photo. An administrator will verify it before the
              score changes.
            </p>
            <Link to={`/reports/new?place=${place.id}`} className="btn btn-primary w-100">
              Report a facility
            </Link>
            <Link to={`/places/${place.id}`} className="btn btn-outline-primary w-100 mt-2">
              Back to place details
            </Link>
          </div>
        </div>
      </div>

      <section className="content-card mt-4" aria-labelledby="matrix-heading">
        <div className="content-card-head">
          <div>
            <h2 id="matrix-heading">Facility-by-facility assessment</h2>
            <p className="text-muted mb-0">
              Weight, finding and verification state for every facility.
            </p>
          </div>
        </div>
        <div className="table-responsive">
          <table className="table feature-table align-middle">
            <thead>
              <tr>
                <th scope="col">Facility</th>
                <th scope="col">Weight</th>
                <th scope="col">Finding</th>
                <th scope="col">Verification</th>
              </tr>
            </thead>
            <tbody>
              {place.features.map((feature) => (
                <tr key={feature.code}>
                  <th scope="row">{feature.label}</th>
                  <td>{feature.weight}</td>
                  <td>
                    <StatusBadge status={feature.verified ? feature.status : "unknown"}>
                      {statusText(feature)}
                    </StatusBadge>
                  </td>
                  <td>
                    {feature.verified ? (
                      <span className="small text-muted">Verified by administrator</span>
                    ) : (
                      <span className="small text-muted">Excluded from score</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
