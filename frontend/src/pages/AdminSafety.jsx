import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, assetUrl, formatDateTime, statusLabel } from "../api";
import { EmptyState, ErrorAlert, Spinner, StatusBadge, usePageTitle } from "../components/UI";

const SOS_FILTERS = ["", "pending", "accepted", "assistance_provided", "resolved", "cancelled"];
const FACILITY_TYPES = [
  "lift",
  "ramp",
  "restroom",
  "entrance",
  "emergency_exit",
  "pathway",
  "parking",
  "other",
];
const FACILITY_STATUSES = [
  "available",
  "unavailable",
  "under_maintenance",
  "blocked",
  "out_of_service",
  "unknown",
];

export default function AdminSafety() {
  usePageTitle("Safety and facility administration");
  const [stats, setStats] = useState(null);
  const [sosRequests, setSosRequests] = useState([]);
  const [feedback, setFeedback] = useState([]);
  const [facilityStatuses, setFacilityStatuses] = useState([]);
  const [ml, setMl] = useState(null);
  const [places, setPlaces] = useState([]);
  const [sosFilter, setSosFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null);
  const [busy, setBusy] = useState(null);
  const [sosNotes, setSosNotes] = useState({});
  const [feedbackNotes, setFeedbackNotes] = useState({});
  const [statusForm, setStatusForm] = useState({
    place_id: "",
    facility_type: "lift",
    status: "available",
    notes: "",
  });

  const loadAll = async () => {
    const [statsData, sosData, feedbackData, statusData, mlData, placeData] = await Promise.all([
      api("/api/admin/stats"),
      api(`/api/admin/sos?per_page=50${sosFilter ? `&status=${sosFilter}` : ""}`),
      api("/api/admin/feedback?per_page=50"),
      api("/api/admin/facility-statuses"),
      api("/api/admin/ml/summary"),
      api("/api/admin/places?status=approved&per_page=60"),
    ]);
    setStats(statsData);
    setSosRequests(sosData.sos_requests);
    setFeedback(feedbackData.feedback);
    setFacilityStatuses(statusData.facility_statuses);
    setMl(mlData);
    setPlaces(placeData.places);
  };

  useEffect(() => {
    let cancelled = false;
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
  }, [sosFilter]);

  const refresh = async () => {
    try {
      await loadAll();
    } catch (err) {
      setError(err);
    }
  };

  const updateSos = async (request, status) => {
    setError(null);
    setNotice(null);
    setBusy(`sos-${request.id}`);
    try {
      await api(`/api/sos/${request.id}`, {
        method: "PATCH",
        body: { status, response_note: (sosNotes[request.id] || "").trim() },
      });
      setNotice(`SOS #${request.id} is now ${statusLabel(status).toLowerCase()}.`);
      setSosNotes((current) => ({ ...current, [request.id]: "" }));
      await refresh();
    } catch (err) {
      setError(err);
    } finally {
      setBusy(null);
    }
  };

  const reviewFeedback = async (item, status) => {
    setError(null);
    setNotice(null);
    const notes = (feedbackNotes[item.id] || "").trim();
    if (status === "rejected" && !notes) {
      setError("Add a note explaining why this feedback was rejected.");
      return;
    }
    setBusy(`feedback-${item.id}`);
    try {
      await api(`/api/feedback/${item.id}`, {
        method: "PATCH",
        body: { status, verification_notes: notes },
      });
      setNotice(`Feedback #${item.id} marked ${status}.`);
      await refresh();
    } catch (err) {
      setError(err);
    } finally {
      setBusy(null);
    }
  };

  const submitFacilityStatus = async (event) => {
    event.preventDefault();
    setError(null);
    setNotice(null);
    if (!statusForm.place_id) {
      setError("Select a published place.");
      return;
    }
    setBusy("facility");
    try {
      await api(`/api/places/${statusForm.place_id}/facility-status`, {
        method: "PATCH",
        body: {
          facility_type: statusForm.facility_type,
          status: statusForm.status,
          notes: statusForm.notes.trim(),
        },
      });
      setNotice(
        `${statusLabel(statusForm.facility_type)} status recorded as ${statusLabel(
          statusForm.status
        ).toLowerCase()}.`
      );
      setStatusForm((current) => ({ ...current, notes: "" }));
      await refresh();
    } catch (err) {
      setError(err);
    } finally {
      setBusy(null);
    }
  };

  const selectForStatus = (row) => {
    setStatusForm({
      place_id: String(row.place.id),
      facility_type: row.facility_type,
      status: row.status,
      notes: row.notes || "",
    });
    window.scrollTo({ top: 0, behavior: "smooth" });
  };

  if (loading) {
    return (
      <div className="container section">
        <Spinner label="Loading safety administration" />
      </div>
    );
  }

  return (
    <div className="container section">
      <nav aria-label="Breadcrumb" className="breadcrumb-nav">
        <Link to="/admin">Admin dashboard</Link>
        <span aria-hidden="true">/</span>
        <span>Safety center</span>
      </nav>

      <div className="page-heading">
        <p className="eyebrow">Safety operations</p>
        <h1>Emergency and facility safety center</h1>
        <p className="text-muted">
          Triage SOS requests, verify facility feedback and record live facility status. AccessCheck
          does not contact external emergency services; these queues are handled by platform staff.
        </p>
      </div>

      <ErrorAlert error={error} />
      {notice && (
        <p className="alert alert-success" role="status">
          {notice}
        </p>
      )}

      <section className="admin-stats" aria-label="Safety statistics">
        <div className="dash-stat">
          <span className="dash-stat-value">{stats?.pending_sos ?? 0}</span>
          <span className="dash-stat-label">SOS pending</span>
        </div>
        <div className="dash-stat">
          <span className="dash-stat-value">{stats?.sos_by_status?.assistance_provided ?? 0}</span>
          <span className="dash-stat-label">Assistance in progress</span>
        </div>
        <div className="dash-stat">
          <span className="dash-stat-value">{stats?.resolved_sos ?? 0}</span>
          <span className="dash-stat-label">SOS resolved</span>
        </div>
        <div className="dash-stat">
          <span className="dash-stat-value">{stats?.pending_feedback ?? 0}</span>
          <span className="dash-stat-label">Feedback pending</span>
        </div>
        <div className="dash-stat">
          <span className="dash-stat-value">{stats?.temporary_facility_issues ?? 0}</span>
          <span className="dash-stat-label">Active facility issues</span>
        </div>
        <div className="dash-stat">
          <span className="dash-stat-value">{stats?.lifts?.out_of_service ?? 0}</span>
          <span className="dash-stat-label">Lifts out of service</span>
        </div>
        <div className="dash-stat">
          <span className="dash-stat-value">
            {stats?.emergency?.accessible_exits ?? 0}
          </span>
          <span className="dash-stat-label">Places with accessible exits</span>
        </div>
      </section>

      <section className="content-card mt-4" aria-labelledby="sos-queue">
        <div className="content-card-head">
          <div>
            <h2 id="sos-queue">SOS request queue</h2>
            <p className="text-muted mb-0">
              Open requests appear first. Record a response note so the requester can see what
              happened.
            </p>
          </div>
          <div>
            <label htmlFor="sos-filter" className="form-label small">
              Filter by status
            </label>
            <select
              id="sos-filter"
              className="form-select form-select-sm"
              value={sosFilter}
              onChange={(event) => setSosFilter(event.target.value)}
            >
              {SOS_FILTERS.map((value) => (
                <option key={value || "all"} value={value}>
                  {value ? statusLabel(value) : "All requests"}
                </option>
              ))}
            </select>
          </div>
        </div>
        {sosRequests.length === 0 ? (
          <EmptyState title="No SOS requests in this view">
            When a user requests emergency assistance, it appears here immediately.
          </EmptyState>
        ) : (
          <ul className="review-queue">
            {sosRequests.map((request) => (
              <li key={request.id} className="review-queue-item">
                <div className="review-queue-head">
                  <div>
                    <strong>#{request.id}</strong>{" "}
                    <Link to={request.place ? `/places/${request.place.id}` : "#"} className="fw-semibold">
                      {request.place?.name || "Unknown place"}
                    </Link>
                    <span className="text-muted small">
                      {" "}
                      - {statusLabel(request.emergency_type)} by {request.user?.name || "Unknown"} on{" "}
                      {formatDateTime(request.created_at)}
                    </span>
                  </div>
                  <StatusBadge status={request.status} />
                </div>
                {request.message && <p className="review-comment">{request.message}</p>}
                <p className="small mb-1">
                  Location: {request.location_note || "Not provided"} | Contact:{" "}
                  {request.contact_number || "Not provided"}
                </p>
                {request.response_note && (
                  <p className="small mb-1 text-muted">Response note: {request.response_note}</p>
                )}
                {request.handled_by && (
                  <p className="small mb-1 text-muted">
                    Handled by {request.handled_by}
                    {request.resolved_at ? `, resolved ${formatDateTime(request.resolved_at)}` : ""}
                  </p>
                )}
                {!["resolved", "cancelled"].includes(request.status) && (
                  <div className="review-form">
                    <label htmlFor={`sos-note-${request.id}`} className="form-label small">
                      Response note
                    </label>
                    <div className="review-form-row">
                      <input
                        id={`sos-note-${request.id}`}
                        className="form-control form-control-sm"
                        value={sosNotes[request.id] || ""}
                        onChange={(event) =>
                          setSosNotes((current) => ({
                            ...current,
                            [request.id]: event.target.value,
                          }))
                        }
                        placeholder="What action did staff take?"
                      />
                      {request.status === "pending" && (
                        <button
                          type="button"
                          className="btn btn-sm btn-primary"
                          onClick={() => updateSos(request, "accepted")}
                          disabled={busy === `sos-${request.id}`}
                        >
                          Accept
                        </button>
                      )}
                      {request.status === "accepted" && (
                        <button
                          type="button"
                          className="btn btn-sm btn-primary"
                          onClick={() => updateSos(request, "assistance_provided")}
                          disabled={busy === `sos-${request.id}`}
                        >
                          Assistance provided
                        </button>
                      )}
                      <button
                        type="button"
                        className="btn btn-sm btn-success"
                        onClick={() => updateSos(request, "resolved")}
                        disabled={busy === `sos-${request.id}`}
                      >
                        Resolve
                      </button>
                      <button
                        type="button"
                        className="btn btn-sm btn-outline-danger"
                        onClick={() => updateSos(request, "cancelled")}
                        disabled={busy === `sos-${request.id}`}
                      >
                        Cancel
                      </button>
                    </div>
                  </div>
                )}
              </li>
            ))}
          </ul>
        )}
      </section>

      <section className="content-card mt-4" aria-labelledby="feedback-queue">
        <div className="content-card-head">
          <div>
            <h2 id="feedback-queue">Facility feedback queue</h2>
            <p className="text-muted mb-0">
              Verify feedback before using it. Rejected feedback must include a reason.
            </p>
          </div>
          <span className="badge text-bg-secondary">
            {stats?.feedback_by_status?.pending ?? 0} pending
          </span>
        </div>
        {feedback.length === 0 ? (
          <EmptyState title="No feedback submitted">Feedback from place pages will appear here.</EmptyState>
        ) : (
          <ul className="review-queue">
            {feedback.map((item) => (
              <li key={item.id} className="review-queue-item">
                <div className="review-queue-head">
                  <div>
                    <Link to={item.place ? `/places/${item.place.id}` : "#"} className="fw-semibold">
                      {item.place?.name || "Unknown place"}
                    </Link>
                    <span className="text-muted small">
                      {" "}
                      - {statusLabel(item.category)} by {item.user?.name || "Unknown"} on{" "}
                      {formatDateTime(item.created_at)}
                    </span>
                  </div>
                  <StatusBadge status={item.status} />
                </div>
                <p className="review-comment">{item.comment}</p>
                {item.photo && (
                  <p className="small mb-2">
                    <a href={assetUrl(item.photo.url)} target="_blank" rel="noreferrer">
                      Open attached photo
                    </a>
                  </p>
                )}
                {item.verification_notes && (
                  <p className="small text-muted mb-1">
                    Previous note: {item.verification_notes}
                  </p>
                )}
                {item.status === "pending" && (
                  <div className="review-form">
                    <label htmlFor={`feedback-note-${item.id}`} className="form-label small">
                      Verification notes (required for rejection)
                    </label>
                    <div className="review-form-row">
                      <input
                        id={`feedback-note-${item.id}`}
                        className="form-control form-control-sm"
                        value={feedbackNotes[item.id] || ""}
                        onChange={(event) =>
                          setFeedbackNotes((current) => ({
                            ...current,
                            [item.id]: event.target.value,
                          }))
                        }
                        placeholder="What did you check?"
                      />
                      <button
                        type="button"
                        className="btn btn-sm btn-success"
                        onClick={() => reviewFeedback(item, "verified")}
                        disabled={busy === `feedback-${item.id}`}
                      >
                        Verify
                      </button>
                      <button
                        type="button"
                        className="btn btn-sm btn-outline-danger"
                        onClick={() => reviewFeedback(item, "rejected")}
                        disabled={busy === `feedback-${item.id}`}
                      >
                        Reject
                      </button>
                    </div>
                  </div>
                )}
              </li>
            ))}
          </ul>
        )}
      </section>

      <section className="content-card mt-4" aria-labelledby="facility-editor">
        <div className="content-card-head">
          <div>
            <h2 id="facility-editor">Facility status editor</h2>
            <p className="text-muted mb-0">
              Record a lift, ramp, restroom, exit, pathway or parking status change. Lift status also
              updates the place lift record.
            </p>
          </div>
        </div>
        <form className="row g-3" onSubmit={submitFacilityStatus}>
          <div className="col-md-4">
            <label htmlFor="status-place" className="form-label">
              Published place
            </label>
            <select
              id="status-place"
              className="form-select"
              value={statusForm.place_id}
              onChange={(event) =>
                setStatusForm((current) => ({ ...current, place_id: event.target.value }))
              }
            >
              <option value="">Select a place</option>
              {places.map((place) => (
                <option key={place.id} value={place.id}>
                  {place.name}
                </option>
              ))}
            </select>
          </div>
          <div className="col-md-3">
            <label htmlFor="status-facility" className="form-label">
              Facility
            </label>
            <select
              id="status-facility"
              className="form-select"
              value={statusForm.facility_type}
              onChange={(event) =>
                setStatusForm((current) => ({ ...current, facility_type: event.target.value }))
              }
            >
              {FACILITY_TYPES.map((value) => (
                <option key={value} value={value}>
                  {statusLabel(value)}
                </option>
              ))}
            </select>
          </div>
          <div className="col-md-3">
            <label htmlFor="status-status" className="form-label">
              Status
            </label>
            <select
              id="status-status"
              className="form-select"
              value={statusForm.status}
              onChange={(event) =>
                setStatusForm((current) => ({ ...current, status: event.target.value }))
              }
            >
              {FACILITY_STATUSES.map((value) => (
                <option key={value} value={value}>
                  {statusLabel(value)}
                </option>
              ))}
            </select>
          </div>
          <div className="col-md-2 d-flex align-items-end">
            <button type="submit" className="btn btn-primary w-100" disabled={busy === "facility"}>
              Save status
            </button>
          </div>
          <div className="col-12">
            <label htmlFor="status-notes" className="form-label">
              Notes
            </label>
            <input
              id="status-notes"
              className="form-control"
              value={statusForm.notes}
              onChange={(event) =>
                setStatusForm((current) => ({ ...current, notes: event.target.value }))
              }
              placeholder="For example: lift 2 out of service, parts ordered."
            />
          </div>
        </form>

        <div className="table-responsive mt-4">
          <table className="table align-middle">
            <caption className="visually-hidden">Current facility statuses</caption>
            <thead>
              <tr>
                <th scope="col">Place</th>
                <th scope="col">Facility</th>
                <th scope="col">Status</th>
                <th scope="col">Updated</th>
                <th scope="col">Notes</th>
                <th scope="col">Actions</th>
              </tr>
            </thead>
            <tbody>
              {facilityStatuses.length === 0 ? (
                <tr>
                  <td colSpan="6">
                    <span className="text-muted">No facility status records yet.</span>
                  </td>
                </tr>
              ) : (
                facilityStatuses.map((row) => (
                  <tr key={row.id}>
                    <th scope="row">
                      <Link to={`/places/${row.place.id}`}>{row.place.name}</Link>
                    </th>
                    <td>{statusLabel(row.facility_type)}</td>
                    <td>
                      <StatusBadge status={row.status} />
                      {row.temporary && <span className="badge text-bg-warning ms-2">Temporary</span>}
                    </td>
                    <td>{formatDateTime(row.updated_at)}</td>
                    <td className="small">{row.notes || "-"}</td>
                    <td>
                      <button
                        type="button"
                        className="btn btn-sm btn-outline-primary"
                        onClick={() => selectForStatus(row)}
                      >
                        Update
                      </button>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </section>

      <section className="content-card mt-4" aria-labelledby="ml-heading">
        <div className="content-card-head">
          <div>
            <h2 id="ml-heading">Machine learning summary</h2>
            <p className="text-muted mb-0">
              Optional scikit-learn models trained on the current verified dataset. Metrics describe
              this dataset only and are not real-world accuracy claims.
            </p>
          </div>
          <span className={`badge ${ml?.available ? "text-bg-success" : "text-bg-secondary"}`}>
            {ml?.available ? "Model trained" : "Not available"}
          </span>
        </div>
        {!ml?.available ? (
          <div>
            <p className="mb-2">{ml?.reason || "No machine learning summary is available."}</p>
            <p className="small text-muted mb-0">
              Sample count: {ml?.sample_count ?? 0}. Install{" "}
              <code>backend/requirements-ml.txt</code> to enable optional model evaluation once at
              least 12 verified places with two or more labels exist.
            </p>
          </div>
        ) : (
          <>
            <p className="mb-2">
              {ml.sample_count} labelled samples: {ml.train_count} training and {ml.test_count} test.
            </p>
            <div className="table-responsive">
              <table className="table align-middle">
                <caption className="visually-hidden">Model evaluation metrics</caption>
                <thead>
                  <tr>
                    <th scope="col">Model</th>
                    <th scope="col">Accuracy</th>
                    <th scope="col">Precision (macro)</th>
                    <th scope="col">Recall (macro)</th>
                    <th scope="col">F1 (macro)</th>
                  </tr>
                </thead>
                <tbody>
                  {Object.entries(ml.models).map(([name, values]) => (
                    <tr key={name}>
                      <th scope="row">{statusLabel(name)}</th>
                      <td>{values.accuracy}</td>
                      <td>{values.precision_macro}</td>
                      <td>{values.recall_macro}</td>
                      <td>{values.f1_macro}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <p className="small text-muted mb-0">{ml.caveat}</p>
          </>
        )}
      </section>
    </div>
  );
}
