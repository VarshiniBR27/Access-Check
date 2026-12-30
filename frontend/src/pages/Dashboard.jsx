import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { api, formatDate, formatDateTime, statusLabel } from "../api";
import { useAuth } from "../auth";
import { EmptyState, ErrorAlert, Spinner, StatusBadge, usePageTitle } from "../components/UI";
import { SosDialog } from "../components/Sos";

const FILTERS = ["all", "pending", "approved", "rejected"];

export default function Dashboard() {
  usePageTitle("Your dashboard");
  const { user } = useAuth();
  const [reports, setReports] = useState([]);
  const [sosRequests, setSosRequests] = useState([]);
  const [feedback, setFeedback] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [filter, setFilter] = useState("all");
  const [sosOpen, setSosOpen] = useState(false);

  useEffect(() => {
    let cancelled = false;
    Promise.all([
      api("/api/reports/mine?per_page=50"),
      api("/api/sos/mine?per_page=20"),
      api("/api/feedback/mine?per_page=20"),
    ])
      .then(([reportData, sosData, feedbackData]) => {
        if (cancelled) return;
        setReports(reportData.reports);
        setSosRequests(sosData.sos_requests || sosData.requests || []);
        setFeedback(feedbackData.feedback || []);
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
  }, []);

  const activeSos = sosRequests.filter((request) =>
    ["pending", "accepted", "assistance_provided"].includes(request.status)
  );

  const counts = useMemo(() => {
    const base = { all: reports.length, pending: 0, approved: 0, rejected: 0 };
    reports.forEach((report) => {
      base[report.status] = (base[report.status] || 0) + 1;
    });
    return base;
  }, [reports]);

  const visible = filter === "all" ? reports : reports.filter((report) => report.status === filter);

  return (
    <div className="container section">
      <div className="page-heading">
        <p className="eyebrow">Community dashboard</p>
        <h1>Welcome, {user.name}</h1>
        <p className="text-muted">
          Track your accessibility reports and keep contributing verified information.
          {user.admin && (
            <>
              {" "}
              You are an administrator - open the <Link to="/admin">admin dashboard</Link> or{" "}
              <Link to="/admin/analytics">analytics</Link>.
            </>
          )}
        </p>
      </div>

      {activeSos.length > 0 && (
        <div className="alert alert-danger" role="alert">
          <strong>You have {activeSos.length} open SOS request.</strong> Staff can see it in the
          safety queue. This platform does not contact emergency services - call your local
          emergency number if there is immediate danger.
        </div>
      )}

      <div className="dashboard-stats">
        <div className="dash-stat">
          <span className="dash-stat-value">{counts.all}</span>
          <span className="dash-stat-label">Total reports</span>
        </div>
        <div className="dash-stat">
          <span className="dash-stat-value">{counts.pending}</span>
          <span className="dash-stat-label">Awaiting verification</span>
        </div>
        <div className="dash-stat">
          <span className="dash-stat-value">{counts.approved}</span>
          <span className="dash-stat-label">Verified</span>
        </div>
        <div className="dash-stat">
          <span className="dash-stat-value">{counts.rejected}</span>
          <span className="dash-stat-label">Rejected</span>
        </div>
      </div>

      <div className="quick-actions">
        <button type="button" className="btn btn-danger" onClick={() => setSosOpen(true)}>
          Request emergency SOS
        </button>
        <Link to="/reports/new" className="btn btn-primary">
          Submit a new report
        </Link>
        <Link to="/search" className="btn btn-outline-primary">
          Explore places
        </Link>
        <Link to="/map" className="btn btn-outline-primary">
          Open map
        </Link>
        <Link to="/profile" className="btn btn-outline-secondary">
          Edit profile
        </Link>
      </div>

      <section className="content-card mt-4" aria-labelledby="my-reports">
        <div className="content-card-head">
          <div>
            <h2 id="my-reports">Your reports</h2>
            <p className="text-muted mb-0">
              Reports become part of the public score only after administrator verification.
            </p>
          </div>
          <div className="filter-tabs" role="tablist" aria-label="Filter your reports">
            {FILTERS.map((value) => (
              <button
                key={value}
                type="button"
                role="tab"
                aria-selected={filter === value}
                className={`filter-tab${filter === value ? " active" : ""}`}
                onClick={() => setFilter(value)}
              >
                {statusLabel(value)} ({counts[value] || 0})
              </button>
            ))}
          </div>
        </div>

        {error && <ErrorAlert error={error} />}
        {loading ? (
          <Spinner label="Loading your reports" />
        ) : visible.length === 0 ? (
          <EmptyState title="No reports in this view">
            {reports.length === 0
              ? "Submit your first accessibility report to help the community."
              : "Try another filter."}
          </EmptyState>
        ) : (
          <div className="table-responsive">
            <table className="table align-middle">
              <caption className="visually-hidden">Your submitted accessibility reports</caption>
              <thead>
                <tr>
                  <th scope="col">Place</th>
                  <th scope="col">Facility</th>
                  <th scope="col">Finding</th>
                  <th scope="col">Status</th>
                  <th scope="col">Submitted</th>
                  <th scope="col">Evidence</th>
                </tr>
              </thead>
              <tbody>
                {visible.map((report) => (
                  <tr key={report.id}>
                    <th scope="row">
                      <Link to={`/places/${report.place?.id}`}>{report.place?.name}</Link>
                    </th>
                    <td>{report.feature?.label || "General issue"}</td>
                    <td>{report.observed_status ? statusLabel(report.observed_status) : "-"}</td>
                    <td>
                      <StatusBadge status={report.status} />
                    </td>
                    <td>{formatDate(report.created_at)}</td>
                    <td>
                      {report.images?.length > 0 ? (
                        <span className="small text-muted">
                          {report.images.length} photo{report.images.length === 1 ? "" : "s"}
                        </span>
                      ) : (
                        "-"
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <section className="content-card mt-4" aria-labelledby="my-sos">
        <div className="content-card-head">
          <div>
            <h2 id="my-sos">Your SOS requests</h2>
            <p className="text-muted mb-0">
              Staff handle these requests inside AccessCheck. External emergency services are not
              contacted automatically.
            </p>
          </div>
        </div>
        {sosRequests.length === 0 ? (
          <EmptyState title="No SOS requests">
            Use the red SOS button if you need emergency assistance at a public place.
          </EmptyState>
        ) : (
          <div className="table-responsive">
            <table className="table align-middle">
              <caption className="visually-hidden">Your emergency SOS request history</caption>
              <thead>
                <tr>
                  <th scope="col">Place</th>
                  <th scope="col">Type</th>
                  <th scope="col">Status</th>
                  <th scope="col">Location note</th>
                  <th scope="col">Created</th>
                </tr>
              </thead>
              <tbody>
                {sosRequests.map((request) => (
                  <tr key={request.id}>
                    <th scope="row">
                      {request.place ? (
                        <Link to={`/places/${request.place.id}`}>{request.place.name}</Link>
                      ) : (
                        "-"
                      )}
                    </th>
                    <td>{statusLabel(request.emergency_type)}</td>
                    <td>
                      <StatusBadge status={request.status} />
                    </td>
                    <td className="small">{request.location_note || "-"}</td>
                    <td>{formatDateTime(request.created_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <section className="content-card mt-4" aria-labelledby="my-feedback">
        <div className="content-card-head">
          <div>
            <h2 id="my-feedback">Your facility feedback</h2>
            <p className="text-muted mb-0">
              Feedback is reviewed before it affects public information.
            </p>
          </div>
        </div>
        {feedback.length === 0 ? (
          <EmptyState title="No feedback yet">
            Report a broken lift, blocked ramp or incorrect information from a place page.
          </EmptyState>
        ) : (
          <div className="table-responsive">
            <table className="table align-middle">
              <caption className="visually-hidden">Your facility feedback</caption>
              <thead>
                <tr>
                  <th scope="col">Place</th>
                  <th scope="col">Issue</th>
                  <th scope="col">Status</th>
                  <th scope="col">Reviewer note</th>
                  <th scope="col">Submitted</th>
                </tr>
              </thead>
              <tbody>
                {feedback.map((item) => (
                  <tr key={item.id}>
                    <th scope="row">
                      {item.place ? (
                        <Link to={`/places/${item.place.id}`}>{item.place.name}</Link>
                      ) : (
                        "-"
                      )}
                    </th>
                    <td>{statusLabel(item.category)}</td>
                    <td>
                      <StatusBadge status={item.status} />
                    </td>
                    <td className="small">{item.verification_notes || "-"}</td>
                    <td>{formatDate(item.created_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <SosDialog open={sosOpen} onClose={() => setSosOpen(false)} />
    </div>
  );
}
