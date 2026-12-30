import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, formatDate } from "../api";
import { EmptyState, ErrorAlert, Spinner, usePageTitle } from "../components/UI";

const RATING_ROWS = [
  ["Highly Accessible", "highly"],
  ["Partially Accessible", "partially"],
  ["Not Accessible", "not"],
  ["Unverified", "unverified"],
];

const CLASSIFICATION_ROWS = [
  ["Fully Accessible", "highly"],
  ["Partially Accessible", "partially"],
  ["Not Accessible", "not"],
  ["Unverified", "unverified"],
];

function Bar({ value, total, variant }) {
  const width = total > 0 ? Math.round((100 * value) / total) : 0;
  return (
    <div className="bar-track" aria-hidden="true">
      <span className={`bar-fill bar-${variant}`} style={{ width: `${width}%` }} />
    </div>
  );
}

export default function Analytics() {
  usePageTitle("Analytics and reports");
  const [analytics, setAnalytics] = useState(null);
  const [stats, setStats] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    let cancelled = false;
    Promise.all([api("/api/admin/analytics"), api("/api/admin/stats")])
      .then(([analyticsData, statsData]) => {
        if (cancelled) return;
        setAnalytics(analyticsData);
        setStats(statsData);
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

  if (loading) {
    return (
      <div className="container section">
        <Spinner label="Loading analytics" />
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

  if (!analytics || !stats) return null;

  const ratingTotal = Object.values(analytics.rating_distribution).reduce((a, b) => a + b, 0);
  const reviewTotal = Object.values(analytics.reviews_by_rating).reduce((a, b) => a + b, 0);
  const classification = analytics.classification_distribution || {};
  const classificationTotal = Object.values(classification).reduce((a, b) => a + b, 0);

  const exportCsv = () => {
    const lines = [
      ["AccessCheck accessibility analytics", new Date().toLocaleString()],
      [],
      ["Summary"],
      ["Total users", stats.total_users],
      ["Published places", stats.approved_places],
      ["Pending places", stats.pending_places],
      ["Verified reports", stats.verified_reports],
      ["Pending reports", stats.pending_reports],
      ["Rejected reports", stats.rejected_reports],
      ["Total reviews", stats.total_reviews],
      [],
      ["Rating", "Places"],
      ...Object.entries(analytics.rating_distribution),
      [],
      ["Classification", "Places"],
      ...Object.entries(classification),
      [],
      ["SOS pending", stats.pending_sos],
      ["SOS resolved", stats.resolved_sos],
      ["Feedback pending", stats.pending_feedback],
      ["Temporary facility issues", stats.temporary_facility_issues],
      [],
      ["Category", "Places", "Average score"],
      ...analytics.by_category.map((row) => [
        row.category,
        row.places,
        row.average_score ?? "No verified score",
      ]),
      [],
      ["Top places", "Score", "Rating"],
      ...analytics.top_places.map((place) => [
        place.name,
        place.score?.score ?? "",
        place.score?.rating ?? "Unverified",
      ]),
    ];
    const csv = lines
      .map((line) =>
        line
          .map((cell) => `"${String(cell ?? "").replace(/"/g, '""')}"`)
          .join(",")
      )
      .join("\r\n");
    const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `accesscheck-analytics-${new Date().toISOString().slice(0, 10)}.csv`;
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="container section">
      <div className="page-heading">
        <div className="d-flex justify-content-between align-items-start flex-wrap gap-3">
          <div>
            <p className="eyebrow">Administration</p>
            <h1>Analytics and reports</h1>
            <p className="text-muted">
              Publication quality, rating distribution and community activity.
            </p>
          </div>
          <div className="d-flex gap-2 no-print">
            <Link to="/admin" className="btn btn-outline-secondary">
              Back to admin
            </Link>
            <button type="button" className="btn btn-outline-primary" onClick={exportCsv}>
              Export CSV
            </button>
            <button type="button" className="btn btn-primary" onClick={() => window.print()}>
              Print report
            </button>
          </div>
        </div>
      </div>

      <section className="admin-stats" aria-label="Publication statistics">
        <div className="dash-stat">
          <span className="dash-stat-value">{stats.approved_places}</span>
          <span className="dash-stat-label">Published places</span>
        </div>
        <div className="dash-stat">
          <span className="dash-stat-value">{stats.verified_reports}</span>
          <span className="dash-stat-label">Verified reports</span>
        </div>
        <div className="dash-stat">
          <span className="dash-stat-value">{stats.pending_reports}</span>
          <span className="dash-stat-label">Pending reports</span>
        </div>
        <div className="dash-stat">
          <span className="dash-stat-value">{stats.total_reviews}</span>
          <span className="dash-stat-label">Visitor reviews</span>
        </div>
      </section>

      <div className="row g-4 mt-1">
        <div className="col-lg-6">
          <section className="content-card" aria-labelledby="classification-dist">
            <h2 id="classification-dist">Classification distribution</h2>
            <p className="text-muted">
              Category breakdown classification for published places.
            </p>
            <ul className="bar-list">
              {CLASSIFICATION_ROWS.map(([label, variant]) => (
                <li key={label}>
                  <div className="bar-label">
                    <span>{label}</span>
                    <strong>{classification[label] ?? 0}</strong>
                  </div>
                  <Bar
                    value={classification[label] ?? 0}
                    total={classificationTotal}
                    variant={variant}
                  />
                </li>
              ))}
            </ul>
          </section>
        </div>
        <div className="col-lg-6">
          <section className="content-card" aria-labelledby="safety-ops">
            <div className="content-card-head">
              <div>
                <h2 id="safety-ops">Safety operations</h2>
                <p className="text-muted mb-0">
                  Lift, emergency and live queue indicators.
                </p>
              </div>
              <Link to="/admin/safety" className="btn btn-sm btn-danger">
                Safety center
              </Link>
            </div>
            <ul className="safety-field-list">
              <li>
                <span>Working lifts</span>
                <strong>{stats.lifts?.working_lifts ?? 0}</strong>
              </li>
              <li>
                <span>Lifts under maintenance</span>
                <strong>{stats.lifts?.under_maintenance ?? 0}</strong>
              </li>
              <li>
                <span>Lifts out of service</span>
                <strong>{stats.lifts?.out_of_service ?? 0}</strong>
              </li>
              <li>
                <span>Places with accessible exits</span>
                <strong>{stats.emergency?.accessible_exits ?? 0}</strong>
              </li>
              <li>
                <span>Places with staff assistance</span>
                <strong>{stats.emergency?.assistance_staff ?? 0}</strong>
              </li>
              <li>
                <span>Pending SOS requests</span>
                <strong>{stats.pending_sos ?? 0}</strong>
              </li>
              <li>
                <span>Pending facility feedback</span>
                <strong>{stats.pending_feedback ?? 0}</strong>
              </li>
            </ul>
          </section>
        </div>
      </div>

      <div className="row g-4 mt-1">
        <div className="col-lg-6">
          <section className="content-card" aria-labelledby="rating-dist">
            <h2 id="rating-dist">Rating distribution</h2>
            <p className="text-muted">Published places by verified accessibility rating.</p>
            <ul className="bar-list">
              {RATING_ROWS.map(([label, variant]) => (
                <li key={label}>
                  <div className="bar-label">
                    <span>{label}</span>
                    <strong>{analytics.rating_distribution[label] ?? 0}</strong>
                  </div>
                  <Bar
                    value={analytics.rating_distribution[label] ?? 0}
                    total={ratingTotal}
                    variant={variant}
                  />
                </li>
              ))}
            </ul>
          </section>
        </div>

        <div className="col-lg-6">
          <section className="content-card" aria-labelledby="report-status">
            <h2 id="report-status">Report verification pipeline</h2>
            <p className="text-muted">Community reports by current verification state.</p>
            <ul className="bar-list">
              {Object.entries(analytics.reports_by_status).map(([status, count]) => (
                <li key={status}>
                  <div className="bar-label">
                    <span className="text-capitalize">{status}</span>
                    <strong>{count}</strong>
                  </div>
                  <Bar
                    value={count}
                    total={Object.values(analytics.reports_by_status).reduce((a, b) => a + b, 0)}
                    variant={status === "approved" ? "highly" : status === "rejected" ? "not" : "partially"}
                  />
                </li>
              ))}
            </ul>
          </section>
        </div>

        <div className="col-lg-7">
          <section className="content-card" aria-labelledby="category-table">
            <h2 id="category-table">Accessibility by category</h2>
            <div className="table-responsive">
              <table className="table align-middle">
                <thead>
                  <tr>
                    <th scope="col">Category</th>
                    <th scope="col">Published places</th>
                    <th scope="col">Average score</th>
                  </tr>
                </thead>
                <tbody>
                  {analytics.by_category.map((row) => (
                    <tr key={row.category}>
                      <th scope="row">{row.category}</th>
                      <td>{row.places}</td>
                      <td>
                        {row.average_score !== null
                          ? `${row.average_score} / 100`
                          : "No verified score"}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </div>

        <div className="col-lg-5">
          <section className="content-card" aria-labelledby="reviews-dist">
            <h2 id="reviews-dist">Visitor review ratings</h2>
            <p className="text-muted">Experience ratings are separate from accessibility scores.</p>
            <ul className="bar-list">
              {[5, 4, 3, 2, 1].map((star) => (
                <li key={star}>
                  <div className="bar-label">
                    <span>{star} star</span>
                    <strong>{analytics.reviews_by_rating[String(star)] ?? 0}</strong>
                  </div>
                  <Bar
                    value={analytics.reviews_by_rating[String(star)] ?? 0}
                    total={reviewTotal}
                    variant={star >= 4 ? "highly" : star === 3 ? "partially" : "not"}
                  />
                </li>
              ))}
            </ul>
          </section>
        </div>
      </div>

      <section className="content-card mt-4" aria-labelledby="top-places">
        <h2 id="top-places">Top scoring places</h2>
        {analytics.top_places.length === 0 ? (
          <EmptyState title="No verified places yet">
            Scores appear after administrators verify facility reports.
          </EmptyState>
        ) : (
          <div className="table-responsive">
            <table className="table align-middle">
              <thead>
                <tr>
                  <th scope="col">Place</th>
                  <th scope="col">Category</th>
                  <th scope="col">Score</th>
                  <th scope="col">Rating</th>
                </tr>
              </thead>
              <tbody>
                {analytics.top_places.map((place) => (
                  <tr key={place.id}>
                    <th scope="row">
                      <Link to={`/places/${place.id}`}>{place.name}</Link>
                    </th>
                    <td>{place.category?.name}</td>
                    <td>{place.score?.score} / 100</td>
                    <td>{place.score?.rating}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <section className="content-card mt-4" aria-labelledby="recent-reports">
        <h2 id="recent-reports">Recent reports</h2>
        <div className="table-responsive">
          <table className="table align-middle">
            <thead>
              <tr>
                <th scope="col">Report</th>
                <th scope="col">Place</th>
                <th scope="col">Facility</th>
                <th scope="col">Status</th>
                <th scope="col">Submitted</th>
              </tr>
            </thead>
            <tbody>
              {analytics.recent_reports.map((report) => (
                <tr key={report.id}>
                  <th scope="row">#{report.id}</th>
                  <td>{report.place?.name}</td>
                  <td>{report.feature?.label || "General issue"}</td>
                  <td className="text-capitalize">{report.status}</td>
                  <td>{formatDate(report.created_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
