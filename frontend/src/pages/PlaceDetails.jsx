import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api, assetUrl, formatDate, formatDateTime } from "../api";
import { useAuth } from "../auth";
import MapView, { MapLegend } from "../components/MapView";
import ScoreBadge from "../components/ScoreBadge";
import {
  BreakdownPanel,
  EmergencyPanel,
  FacilityStatusPanel,
  FeedbackForm,
  LiftPanel,
  RoutesPanel,
} from "../components/AccessibilitySections";
import { SosDialog } from "../components/Sos";
import {
  DemoBadge,
  EmptyState,
  ErrorAlert,
  Spinner,
  StatusBadge,
  usePageTitle,
} from "../components/UI";

function Stars({ value }) {
  return (
    <span className="rating-pill" aria-label={`Rated ${value} out of 5`}>
      {value} / 5
    </span>
  );
}

function statusText(feature) {
  if (!feature.verified) return "Not verified";
  return feature.status === "present" ? "Present" : "Absent";
}

export default function PlaceDetails() {
  const { id } = useParams();
  const { user } = useAuth();
  const [place, setPlace] = useState(null);
  const [reviews, setReviews] = useState([]);
  const [averageRating, setAverageRating] = useState(null);
  const [images, setImages] = useState([]);
  const [accessibility, setAccessibility] = useState(null);
  const [sosOpen, setSosOpen] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [reviewForm, setReviewForm] = useState({ rating: "5", comment: "" });
  const [reviewError, setReviewError] = useState(null);
  const [reviewSubmitting, setReviewSubmitting] = useState(false);
  const [reviewNotice, setReviewNotice] = useState(null);

  usePageTitle(place ? place.name : "Place details");

  const loadAll = async () => {
    const [placeData, reviewData, imageData, accessibilityData] = await Promise.all([
      api(`/api/places/${id}`),
      api(`/api/places/${id}/reviews`, { auth: false }),
      api(`/api/places/${id}/images`),
      api(`/api/places/${id}/accessibility`),
    ]);
    setPlace(placeData.place);
    setReviews(reviewData.reviews);
    setAverageRating(reviewData.average_experience_rating);
    setImages(imageData.images);
    setAccessibility(accessibilityData);
  };

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError(null);
    loadAll()
      .catch((err) => {
        if (!cancelled) setError(err);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id]);

  if (loading) {
    return (
      <div className="container section">
        <Spinner label="Loading place details" />
      </div>
    );
  }

  if (error) {
    return (
      <div className="container section">
        <ErrorAlert error={error} />
        <Link to="/search" className="btn btn-outline-primary mt-3">
          Back to search
        </Link>
      </div>
    );
  }

  if (!place) return null;

  const score = place.score || {};
  const isApproved = place.status === "approved";
  const mapPlace = [
    {
      id: place.id,
      name: place.name,
      latitude: place.latitude,
      longitude: place.longitude,
      score: place.score,
      category: place.category?.name,
    },
  ];

  const submitReview = async (event) => {
    event.preventDefault();
    setReviewError(null);
    setReviewNotice(null);
    setReviewSubmitting(true);
    try {
      await api(`/api/places/${place.id}/reviews`, {
        method: "POST",
        body: { rating: Number(reviewForm.rating), comment: reviewForm.comment.trim() },
      });
      setReviewForm({ rating: "5", comment: "" });
      setReviewNotice("Your review was published.");
      const data = await api(`/api/places/${place.id}/reviews`, { auth: false });
      setReviews(data.reviews);
      setAverageRating(data.average_experience_rating);
    } catch (err) {
      setReviewError(err);
    } finally {
      setReviewSubmitting(false);
    }
  };

  return (
    <div className="container section">
      <div className="place-hero">
        <div className="place-hero-main">
          <p className="eyebrow">{place.category?.name || "Public place"}</p>
          <div className="place-title-row">
            <h1>{place.name}</h1>
            {place.source === "seed" && <DemoBadge />}
          </div>
          <p className="place-address">
            {place.address}, {place.city}
          </p>
          <div className="place-badges">
            <ScoreBadge score={place.score} />
            {!isApproved && <StatusBadge status={place.status} />}
            <span className="text-muted small">
              {place.verified_reports} verified facility report
              {place.verified_reports === 1 ? "" : "s"}
            </span>
          </div>
          {place.description && <p className="place-description">{place.description}</p>}
          {!isApproved && (
            <div className="alert alert-warning mt-3" role="status">
              This place is not published yet. It is visible only to its contributor and
              administrators until an administrator approves it.
            </div>
          )}
        </div>
        <div className="place-hero-actions">
          <button type="button" className="btn btn-danger" onClick={() => setSosOpen(true)}>
            Emergency SOS assistance
          </button>
          <Link to={`/reports/new?place=${place.id}`} className="btn btn-primary">
            Report an accessibility issue
          </Link>
          <Link to={`/places/${place.id}/assessment`} className="btn btn-outline-primary">
            Open detailed assessment
          </Link>
        </div>
      </div>

      <div className="row g-4 mt-1">
        <div className="col-lg-8">
          <section className="content-card" aria-labelledby="lift-heading">
            <div className="content-card-head">
              <div>
                <h2 id="lift-heading">Lift and elevator information</h2>
                <p className="text-muted mb-0">
                  Check working status, accessibility controls and an alternative route before you
                  rely on a lift.
                </p>
              </div>
              {place.lift && <StatusBadge status={place.lift.status} />}
            </div>
            <LiftPanel lift={accessibility?.lift || place.lift} />
          </section>

          <section className="content-card" aria-labelledby="emergency-heading">
            <div className="content-card-head">
              <div>
                <h2 id="emergency-heading">Emergency accessibility</h2>
                <p className="text-muted mb-0">
                  Accessible exits, evacuation routes, alarms, assistance and contacts.
                </p>
              </div>
            </div>
            <EmergencyPanel
              emergency={accessibility?.emergency || place.emergency}
              contacts={accessibility?.emergency_contacts || place.emergency_contacts || []}
            />
          </section>

          <section className="content-card" aria-labelledby="status-heading">
            <div className="content-card-head">
              <div>
                <h2 id="status-heading">Live facility status</h2>
                <p className="text-muted mb-0">
                  Current status with the date and time it was last verified.
                </p>
              </div>
            </div>
            <FacilityStatusPanel
              statuses={accessibility?.facility_statuses || place.facility_statuses || []}
            />
          </section>

          <section className="content-card" aria-labelledby="routes-heading">
            <div className="content-card-head">
              <div>
                <h2 id="routes-heading">Accessible routes</h2>
                <p className="text-muted mb-0">
                  Step-free entrances, ramps, lift locations, toilets, parking and emergency exits.
                </p>
              </div>
            </div>
            <RoutesPanel routes={accessibility?.routes || place.accessible_routes || []} />
          </section>

          <section className="content-card" aria-labelledby="facilities-heading">
            <div className="content-card-head">
              <div>
                <h2 id="facilities-heading">Accessibility facilities</h2>
                <p className="text-muted mb-0">
                  Only verified findings count towards the score. Unknown facilities are excluded
                  from the calculation.
                </p>
              </div>
              <span className="score-weight-note">
                {score.evaluated_weight ?? 0} of {score.total_weight ?? 100} weight verified
              </span>
            </div>
            <div className="table-responsive">
              <table className="table feature-table align-middle">
                <caption className="visually-hidden">
                  Accessibility facilities with verification status
                </caption>
                <thead>
                  <tr>
                    <th scope="col">Facility</th>
                    <th scope="col">Weight</th>
                    <th scope="col">Finding</th>
                    <th scope="col">Evidence</th>
                  </tr>
                </thead>
                <tbody>
                  {place.features.map((feature) => (
                    <tr key={feature.code}>
                      <th scope="row">
                        <span className="feature-label">{feature.label}</span>
                        {feature.description && (
                          <span className="feature-desc">{feature.description}</span>
                        )}
                      </th>
                      <td>{feature.weight}</td>
                      <td>
                        <StatusBadge status={feature.verified ? feature.status : "unknown"}>
                          {statusText(feature)}
                        </StatusBadge>
                      </td>
                      <td>
                        {feature.verified ? (
                          <span className="small text-muted">Admin verified</span>
                        ) : (
                          <span className="small text-muted">Awaiting verification</span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>

          <section className="content-card" aria-labelledby="evidence-heading">
            <div className="content-card-head">
              <div>
                <h2 id="evidence-heading">Photo evidence</h2>
                <p className="text-muted mb-0">
                  Photos from approved reports are public. Pending photos are visible only to the
                  contributor and administrators.
                </p>
              </div>
            </div>
            {images.length === 0 ? (
              <EmptyState title="No public photos yet">
                Contribute a photo when you report an accessibility facility.
              </EmptyState>
            ) : (
              <div className="evidence-grid">
                {images.map((image) => (
                  <figure className="evidence-card" key={image.id}>
                    <img
                      src={assetUrl(image.url)}
                      alt={`Accessibility evidence submitted for ${place.name}`}
                      loading="lazy"
                    />
                    <figcaption>
                      <span className="small text-muted">
                        Uploaded {formatDate(image.created_at)}
                      </span>
                      {image.ai_analysis && (
                        <details className="ai-details">
                          <summary>AI suggestion (unverified)</summary>
                          <p className="mb-1">
                            {image.ai_analysis.disclaimer ||
                              "AI output requires human verification."}
                          </p>
                          {image.ai_analysis.predictions?.length > 0 ? (
                            <ul className="mb-1">
                              {image.ai_analysis.predictions.map((prediction, index) => (
                                <li key={`${prediction.label}-${index}`}>
                                  {prediction.label} -{" "}
                                  {Math.round((prediction.confidence || 0) * 100)}% confidence
                                </li>
                              ))}
                            </ul>
                          ) : (
                            <p className="mb-1">No facility confidently detected.</p>
                          )}
                          <span className="small text-muted">
                            Method: {image.ai_analysis.method}
                          </span>
                        </details>
                      )}
                    </figcaption>
                  </figure>
                ))}
              </div>
            )}
          </section>

          <section className="content-card" aria-labelledby="feedback-heading">
            <div className="content-card-head">
              <div>
                <h2 id="feedback-heading">Report a broken facility</h2>
                <p className="text-muted mb-0">
                  Send feedback about a broken lift, blocked ramp, inaccessible exit or incorrect
                  information. Photos are reviewed by an administrator.
                </p>
              </div>
              <span className="small text-muted">
                {place.verified_feedback || 0} verified feedback
              </span>
            </div>
            <FeedbackForm placeId={place.id} />
          </section>

          <section className="content-card" aria-labelledby="reviews-heading">
            <div className="content-card-head">
              <div>
                <h2 id="reviews-heading">Visitor reviews</h2>
                <p className="text-muted mb-0">
                  Reviews describe visitor experiences. They do not change the accessibility score.
                </p>
              </div>
              {averageRating !== null && (
                <span className="average-rating">
                  <Stars value={Math.round(averageRating)} /> {averageRating} / 5
                </span>
              )}
            </div>

            {reviews.length === 0 ? (
              <p className="text-muted">No reviews yet. Be the first to share your experience.</p>
            ) : (
              <ul className="review-list">
                {reviews.map((review) => (
                  <li key={review.id} className="review-item">
                    <div className="review-head">
                      <strong>{review.user.name}</strong>
                      <Stars value={review.rating} />
                      <span className="text-muted small">{formatDate(review.created_at)}</span>
                    </div>
                    <p className="mb-0">{review.comment}</p>
                  </li>
                ))}
              </ul>
            )}

            <div className="review-form-wrap">
              {user ? (
                <form onSubmit={submitReview} noValidate>
                  <h3>Write a review</h3>
                  <ErrorAlert error={reviewError} />
                  {reviewNotice && (
                    <p className="alert alert-success" role="status">
                      {reviewNotice}
                    </p>
                  )}
                  <div className="row g-3">
                    <div className="col-sm-3">
                      <label htmlFor="review-rating" className="form-label">
                        Rating
                      </label>
                      <select
                        id="review-rating"
                        className="form-select"
                        value={reviewForm.rating}
                        onChange={(event) =>
                          setReviewForm((current) => ({ ...current, rating: event.target.value }))
                        }
                      >
                        {[5, 4, 3, 2, 1].map((value) => (
                          <option key={value} value={value}>
                            {value} star{value === 1 ? "" : "s"}
                          </option>
                        ))}
                      </select>
                    </div>
                    <div className="col-sm-9">
                      <label htmlFor="review-comment" className="form-label">
                        Your experience
                      </label>
                      <textarea
                        id="review-comment"
                        className="form-control"
                        rows="3"
                        required
                        value={reviewForm.comment}
                        onChange={(event) =>
                          setReviewForm((current) => ({ ...current, comment: event.target.value }))
                        }
                        placeholder="Describe your visit, not facility verification claims."
                      />
                    </div>
                  </div>
                  <button type="submit" className="btn btn-primary mt-3" disabled={reviewSubmitting}>
                    {reviewSubmitting ? "Publishing..." : "Publish review"}
                  </button>
                </form>
              ) : (
                <p className="mb-0">
                  <Link to="/login">Log in</Link> to write a review or report a facility.
                </p>
              )}
            </div>
          </section>
        </div>

        <aside className="col-lg-4">
          <div className="content-card">
            <h2>Score breakdown</h2>
            <div className="score-display">
              <span className="score-number">
                {score.score !== null && score.score !== undefined ? score.score : "--"}
              </span>
              <span className="score-outof">out of 100</span>
            </div>
            <p className="mb-2">
              <strong>{score.rating || "Unverified"}</strong>
            </p>
            <p className="small text-muted">
              {score.verified_feature_count || 0} of {score.feature_count || 10} facilities verified
              by an administrator. Weighted score uses only verified findings.
            </p>
            <div className="weight-meter" aria-hidden="true">
              <span
                style={{
                  width: `${score.total_weight ? (100 * (score.evaluated_weight || 0)) / score.total_weight : 0}%`,
                }}
              />
            </div>
            <hr />
            <BreakdownPanel breakdown={place.breakdown || accessibility?.breakdown} />
            <Link to={`/places/${place.id}/assessment`} className="btn btn-outline-primary w-100 mt-3">
              See full methodology
            </Link>
          </div>

          {accessibility?.my_sos_requests?.length > 0 && (
            <div className="content-card">
              <h2>Your SOS requests here</h2>
              <ul className="sos-history">
                {accessibility.my_sos_requests.map((request) => (
                  <li key={request.id}>
                    <span>
                      #{request.id} {request.emergency_type}
                    </span>
                    <StatusBadge status={request.status} />
                    <span className="small text-muted">{formatDateTime(request.created_at)}</span>
                  </li>
                ))}
              </ul>
            </div>
          )}

          <div className="content-card">
            <h2>Location</h2>
            <MapView places={mapPlace} zoom={16} height={260} />
            <MapLegend />
            <a
              className="btn btn-outline-primary w-100 mt-3"
              href={`https://www.openstreetmap.org/?mlat=${place.latitude}&mlon=${place.longitude}#map=17/${place.latitude}/${place.longitude}`}
              target="_blank"
              rel="noreferrer"
            >
              Open in OpenStreetMap
            </a>
          </div>

          <div className="content-card">
            <h2>Place information</h2>
            <dl className="meta-list">
              <div>
                <dt>Category</dt>
                <dd>{place.category?.name || "Not set"}</dd>
              </div>
              <div>
                <dt>City</dt>
                <dd>{place.city}</dd>
              </div>
              <div>
                <dt>Published</dt>
                <dd>{formatDate(place.approved_at || place.created_at)}</dd>
              </div>
              <div>
                <dt>Last score update</dt>
                <dd>{formatDateTime(score.computed_at)}</dd>
              </div>
              <div>
                <dt>Data source</dt>
                <dd>{place.source === "seed" ? "Sample dataset" : "Community contribution"}</dd>
              </div>
            </dl>
          </div>
        </aside>
      </div>
      <SosDialog open={sosOpen} onClose={() => setSosOpen(false)} place={place} />
    </div>
  );
}
