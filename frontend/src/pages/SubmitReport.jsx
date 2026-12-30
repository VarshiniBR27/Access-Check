import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api } from "../api";
import { ErrorAlert, Spinner, usePageTitle } from "../components/UI";

function AiAnalysisPanel({ analysis }) {
  if (!analysis) return null;
  return (
    <div className="ai-result">
      <div className="alert alert-warning" role="note">
        <strong>AI suggestion - requires human verification.</strong>
        <p className="mb-0 mt-1">{analysis.disclaimer}</p>
      </div>
      <dl className="meta-list">
        <div>
          <dt>Method</dt>
          <dd>{analysis.method}</dd>
        </div>
        <div>
          <dt>Model available</dt>
          <dd>{analysis.model_available ? "Custom model" : "No trained model configured"}</dd>
        </div>
      </dl>
      {analysis.predictions?.length > 0 ? (
        <div>
          <p className="mb-1">
            <strong>Possible facilities</strong>
          </p>
          <ul>
            {analysis.predictions.map((prediction, index) => (
              <li key={`${prediction.label}-${index}`}>
                {prediction.label} - {Math.round((prediction.confidence || 0) * 100)}% confidence (
                {prediction.source})
              </li>
            ))}
          </ul>
        </div>
      ) : (
        <p className="text-muted">No facility was confidently detected in this photo.</p>
      )}
      {analysis.notes?.length > 0 && (
        <div>
          <p className="mb-1">
            <strong>Notes</strong>
          </p>
          <ul>
            {analysis.notes.map((note) => (
              <li key={note}>{note}</li>
            ))}
          </ul>
        </div>
      )}
      {analysis.quality && (
        <p className="small text-muted mb-0">
          Image quality: {analysis.quality.width}x{analysis.quality.height}, brightness{" "}
          {analysis.quality.brightness}, contrast {analysis.quality.contrast}
          {analysis.quality.is_blurry ? ", possibly blurry" : ""}
          {analysis.quality.is_low_light ? ", low light" : ""}.
        </p>
      )}
    </div>
  );
}

export default function SubmitReport() {
  usePageTitle("Submit an accessibility report");
  const [searchParams] = useSearchParams();
  const preselected = searchParams.get("place") || "";
  const [places, setPlaces] = useState([]);
  const [features, setFeatures] = useState([]);
  const [placeId, setPlaceId] = useState(preselected);
  const [featureId, setFeatureId] = useState("");
  const [observedStatus, setObservedStatus] = useState("present");
  const [comment, setComment] = useState("");
  const [photo, setPhoto] = useState(null);
  const [analyze, setAnalyze] = useState(true);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [submitting, setSubmitting] = useState(false);
  const [result, setResult] = useState(null);

  useEffect(() => {
    let cancelled = false;
    api("/api/places?per_page=60&sort=name", { auth: false })
      .then((data) => {
        if (cancelled) return;
        const list = [...data.places];
        if (preselected && !list.some((place) => String(place.id) === String(preselected))) {
          return api(`/api/places/${preselected}`).then((detail) => {
            if (!cancelled) {
              setPlaces([detail.place, ...list]);
              setPlaceId(String(detail.place.id));
            }
          });
        }
        if (!cancelled) {
          setPlaces(list);
          if (!preselected && list.length > 0) setPlaceId(String(list[0].id));
        }
        return null;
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
  }, [preselected]);

  useEffect(() => {
    if (!placeId) {
      setFeatures([]);
      return undefined;
    }
    let cancelled = false;
    api(`/api/places/${placeId}`)
      .then((data) => {
        if (!cancelled) {
          setFeatures(data.place.features);
          setFeatureId("");
        }
      })
      .catch((err) => {
        if (!cancelled) setError(err);
      });
    return () => {
      cancelled = true;
    };
  }, [placeId]);

  const submit = async (event) => {
    event.preventDefault();
    setError(null);
    setResult(null);
    if (!placeId) {
      setError("Choose a public place first.");
      return;
    }
    if (!featureId && comment.trim().length < 5) {
      setError("Describe the accessibility issue in at least 5 characters, or select a facility.");
      return;
    }
    if (featureId && !observedStatus) {
      setError("Choose whether the facility is present or absent.");
      return;
    }
    if (analyze && !photo) {
      setError("Add a photo to run AI analysis, or turn the AI option off.");
      return;
    }
    setSubmitting(true);
    try {
      const form = new FormData();
      if (featureId) {
        form.append("feature_id", featureId);
        form.append("observed_status", observedStatus);
      }
      form.append("comment", comment.trim());
      if (photo) form.append("photo", photo);
      form.append("analyze_ai", analyze ? "true" : "false");
      const data = await api(`/api/places/${placeId}/reports`, {
        method: "POST",
        form,
      });
      setResult(data);
      setComment("");
      setPhoto(null);
      setFeatureId("");
      setObservedStatus("present");
      document.getElementById("report-photo").value = "";
    } catch (err) {
      setError(err);
    } finally {
      setSubmitting(false);
    }
  };

  const selectedPlace = places.find((place) => String(place.id) === String(placeId));

  return (
    <div className="container section">
      <div className="page-heading">
        <p className="eyebrow">Community reporting</p>
        <h1>Submit an accessibility report</h1>
        <p className="text-muted">
          Reports are queued for administrator verification. Nothing you submit changes a public
          score until a human verifies it.
        </p>
      </div>

      <div className="row g-4">
        <div className="col-lg-8">
          <div className="content-card">
            <ErrorAlert error={error} />
            {loading ? (
              <Spinner label="Loading places" />
            ) : (
              <form onSubmit={submit} noValidate>
                <div className="mb-3">
                  <label htmlFor="report-place" className="form-label">
                    Public place
                  </label>
                  <select
                    id="report-place"
                    className="form-select"
                    value={placeId}
                    onChange={(event) => setPlaceId(event.target.value)}
                    required
                  >
                    <option value="">Select a place</option>
                    {places.map((place) => (
                      <option key={place.id} value={place.id}>
                        {place.name} - {place.city}
                      </option>
                    ))}
                  </select>
                  {selectedPlace && (
                    <div className="form-text">
                      <Link to={`/places/${selectedPlace.id}`}>View place details</Link>
                    </div>
                  )}
                </div>

                <fieldset className="mb-3">
                  <legend className="form-label">What are you reporting?</legend>
                  <label htmlFor="report-feature" className="visually-hidden">
                    Accessibility facility
                  </label>
                  <select
                    id="report-feature"
                    className="form-select"
                    value={featureId}
                    onChange={(event) => setFeatureId(event.target.value)}
                  >
                    <option value="">General accessibility issue (no specific facility)</option>
                    {features.map((feature) => (
                      <option key={feature.id} value={feature.id}>
                        {feature.label}
                      </option>
                    ))}
                  </select>
                </fieldset>

                {featureId && (
                  <fieldset className="mb-3">
                    <legend className="form-label">Facility finding</legend>
                    <div className="d-flex gap-4">
                      <div className="form-check">
                        <input
                          className="form-check-input"
                          type="radio"
                          name="observed-status"
                          id="status-present"
                          value="present"
                          checked={observedStatus === "present"}
                          onChange={(event) => setObservedStatus(event.target.value)}
                        />
                        <label className="form-check-label" htmlFor="status-present">
                          Facility is present
                        </label>
                      </div>
                      <div className="form-check">
                        <input
                          className="form-check-input"
                          type="radio"
                          name="observed-status"
                          id="status-absent"
                          value="absent"
                          checked={observedStatus === "absent"}
                          onChange={(event) => setObservedStatus(event.target.value)}
                        />
                        <label className="form-check-label" htmlFor="status-absent">
                          Facility is absent or unusable
                        </label>
                      </div>
                    </div>
                  </fieldset>
                )}

                <div className="mb-3">
                  <label htmlFor="report-comment" className="form-label">
                    Details and location within the place
                  </label>
                  <textarea
                    id="report-comment"
                    className="form-control"
                    rows="4"
                    value={comment}
                    onChange={(event) => setComment(event.target.value)}
                    placeholder="Example: The ramp at the east gate has a broken handrail and a steep edge."
                  />
                  <div className="form-text">
                    {featureId
                      ? "Optional when a facility is selected, but specific details help verification."
                      : "Required for general issues. Include where the problem is."}
                  </div>
                </div>

                <div className="row g-3 align-items-end">
                  <div className="col-md-7">
                    <label htmlFor="report-photo" className="form-label">
                      Photo evidence (optional, max 5 MB)
                    </label>
                    <input
                      id="report-photo"
                      type="file"
                      className="form-control"
                      accept="image/jpeg,image/png,image/webp"
                      onChange={(event) => {
                        setPhoto(event.target.files?.[0] || null);
                        if (!event.target.files?.length) setAnalyze(false);
                      }}
                    />
                  </div>
                  <div className="col-md-5">
                    <div className="form-check">
                      <input
                        className="form-check-input"
                        type="checkbox"
                        id="analyze-ai"
                        checked={analyze}
                        onChange={(event) => setAnalyze(event.target.checked)}
                      />
                      <label className="form-check-label" htmlFor="analyze-ai">
                        Run AI image analysis (unverified hint)
                      </label>
                    </div>
                  </div>
                </div>

                <button type="submit" className="btn btn-primary mt-4" disabled={submitting}>
                  {submitting ? "Submitting report..." : "Submit for verification"}
                </button>
              </form>
            )}
          </div>

          {result && (
            <div className="content-card mt-4">
              <div className="alert alert-success" role="status">
                <strong>Report submitted.</strong> Reference #{result.report.id}. It is pending
                administrator verification and does not affect the public score yet.
              </div>
              {result.ai_analysis ? (
                <AiAnalysisPanel analysis={result.ai_analysis} />
              ) : (
                <p className="text-muted mb-0">No AI analysis was requested for this report.</p>
              )}
              <div className="d-flex gap-2 mt-3">
                <Link to={`/places/${placeId}`} className="btn btn-outline-primary">
                  View place
                </Link>
                <Link to="/dashboard" className="btn btn-outline-secondary">
                  Go to dashboard
                </Link>
              </div>
            </div>
          )}
        </div>

        <aside className="col-lg-4">
          <div className="content-card">
            <h2>How verification works</h2>
            <ol className="method-list">
              <li>You submit a facility finding, comment and optional photo.</li>
              <li>AI may suggest possible features, always marked unverified.</li>
              <li>An administrator reviews the evidence and approves or rejects it.</li>
              <li>
                Only approved reports update the place score. Rejected reports keep the reason on
                record.
              </li>
            </ol>
          </div>
          <div className="content-card">
            <h2>Photo tips</h2>
            <ul className="method-list">
              <li>Show the full ramp or entrance, not just a close-up.</li>
              <li>Include handrails, door widths and signage where possible.</li>
              <li>Take photos in daylight and keep the camera steady.</li>
              <li>Do not photograph people&apos;s faces without consent.</li>
            </ul>
          </div>
        </aside>
      </div>
    </div>
  );
}
