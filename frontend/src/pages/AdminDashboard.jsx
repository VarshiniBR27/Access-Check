import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, formatDate, statusLabel } from "../api";
import {
  EmptyState,
  ErrorAlert,
  Spinner,
  StatusBadge,
  usePageTitle,
} from "../components/UI";

export default function AdminDashboard() {
  usePageTitle("Admin dashboard");
  const [stats, setStats] = useState(null);
  const [pendingPlaces, setPendingPlaces] = useState([]);
  const [reports, setReports] = useState([]);
  const [users, setUsers] = useState([]);
  const [categories, setCategories] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null);
  const [busy, setBusy] = useState(null);
  const [reportNotes, setReportNotes] = useState({});
  const [placeReasons, setPlaceReasons] = useState({});
  const [rejectingPlace, setRejectingPlace] = useState(null);
  const [newCategory, setNewCategory] = useState({ name: "", description: "" });
  const [categoryError, setCategoryError] = useState(null);

  const loadAll = async () => {
    const [statsData, placeData, reportData, userData, categoryData] = await Promise.all([
      api("/api/admin/stats"),
      api("/api/admin/places?status=pending&per_page=20"),
      api("/api/reports?status=pending&per_page=20"),
      api("/api/admin/users?per_page=20"),
      api("/api/categories", { auth: false }),
    ]);
    setStats(statsData);
    setPendingPlaces(placeData.places);
    setReports(reportData.reports);
    setUsers(userData.users);
    setCategories(categoryData.categories);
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
  }, []);

  const refresh = async () => {
    try {
      await loadAll();
    } catch (err) {
      setError(err);
    }
  };

  const decidePlace = async (place, decision) => {
    setError(null);
    setNotice(null);
    const reason = (placeReasons[place.id] || "").trim();
    if (decision === "rejected" && !reason) {
      setError("Add a rejection reason before rejecting a place.");
      return;
    }
    setBusy(`place-${place.id}`);
    try {
      await api(`/api/places/${place.id}`, {
        method: "PATCH",
        body:
          decision === "rejected"
            ? { status: decision, rejection_reason: reason }
            : { status: decision },
      });
      setNotice(`Place "${place.name}" ${decision === "approved" ? "approved and published" : "rejected"}.`);
      setRejectingPlace(null);
      await refresh();
    } catch (err) {
      setError(err);
    } finally {
      setBusy(null);
    }
  };

  const verifyReport = async (report, decision) => {
    setError(null);
    setNotice(null);
    const notes = (reportNotes[report.id] || "").trim();
    if (decision === "rejected" && !notes) {
      setError("Add a note explaining the rejection.");
      return;
    }
    setBusy(`report-${report.id}`);
    try {
      const result = await api(`/api/reports/${report.id}/verify`, {
        method: "POST",
        body: { decision, notes },
      });
      const scoreText =
        result.score?.score !== null && result.score?.score !== undefined
          ? ` New score: ${result.score.score}/100 (${result.score.rating}).`
          : "";
      setNotice(`Report #${report.id} ${decision}.${scoreText}`);
      setReportNotes((current) => ({ ...current, [report.id]: "" }));
      await refresh();
    } catch (err) {
      setError(err);
    } finally {
      setBusy(null);
    }
  };

  const toggleUser = async (user) => {
    setError(null);
    setBusy(`user-${user.id}`);
    try {
      await api(`/api/admin/users/${user.id}`, {
        method: "PATCH",
        body: { is_active: !user.is_active },
      });
      setNotice(`${user.name} was ${user.is_active ? "deactivated" : "reactivated"}.`);
      await refresh();
    } catch (err) {
      setError(err);
    } finally {
      setBusy(null);
    }
  };

  const changeRole = async (user, role) => {
    setError(null);
    setBusy(`user-${user.id}`);
    try {
      await api(`/api/admin/users/${user.id}`, { method: "PATCH", body: { role } });
      setNotice(`${user.name} is now ${role === "admin" ? "an administrator" : "a community user"}.`);
      await refresh();
    } catch (err) {
      setError(err);
    } finally {
      setBusy(null);
    }
  };

  const createCategory = async (event) => {
    event.preventDefault();
    setCategoryError(null);
    setNotice(null);
    try {
      await api("/api/categories", {
        method: "POST",
        body: {
          name: newCategory.name.trim(),
          description: newCategory.description.trim(),
        },
      });
      setNewCategory({ name: "", description: "" });
      setNotice("Category added.");
      await refresh();
    } catch (err) {
      setCategoryError(err);
    }
  };

  if (loading) {
    return (
      <div className="container section">
        <Spinner label="Loading admin dashboard" />
      </div>
    );
  }

  const ratings = stats?.rating_distribution || {};

  return (
    <div className="container section">
      <div className="page-heading">
        <div className="d-flex justify-content-between align-items-start flex-wrap gap-3">
          <div>
            <p className="eyebrow">Administration</p>
            <h1>Admin dashboard</h1>
            <p className="text-muted">
              Verify reports, approve place suggestions and manage the community.
            </p>
          </div>
          <div className="d-flex gap-2 flex-wrap">
            <Link to="/admin/safety" className="btn btn-danger">
              Safety center
            </Link>
            <Link to="/admin/analytics" className="btn btn-outline-primary">
              Analytics and reports
            </Link>
          </div>
        </div>
      </div>

      <ErrorAlert error={error} />
      {notice && (
        <p className="alert alert-success" role="status">
          {notice}
        </p>
      )}

      <section className="admin-stats" aria-label="Key statistics">
        <div className="dash-stat">
          <span className="dash-stat-value">{stats?.total_users ?? 0}</span>
          <span className="dash-stat-label">Registered users</span>
        </div>
        <div className="dash-stat">
          <span className="dash-stat-value">{stats?.approved_places ?? 0}</span>
          <span className="dash-stat-label">Published places</span>
        </div>
        <div className="dash-stat">
          <span className="dash-stat-value">{stats?.pending_places ?? 0}</span>
          <span className="dash-stat-label">Places pending</span>
        </div>
        <div className="dash-stat">
          <span className="dash-stat-value">{stats?.pending_reports ?? 0}</span>
          <span className="dash-stat-label">Reports pending</span>
        </div>
        <div className="dash-stat">
          <span className="dash-stat-value">{stats?.pending_sos ?? 0}</span>
          <span className="dash-stat-label">SOS pending</span>
        </div>
        <div className="dash-stat">
          <span className="dash-stat-value">{stats?.pending_feedback ?? 0}</span>
          <span className="dash-stat-label">Feedback pending</span>
        </div>
        <div className="dash-stat">
          <span className="dash-stat-value">{stats?.temporary_facility_issues ?? 0}</span>
          <span className="dash-stat-label">Facility issues</span>
        </div>
        <div className="dash-stat">
          <span className="dash-stat-value">{ratings["Highly Accessible"] ?? 0}</span>
          <span className="dash-stat-label">Highly accessible</span>
        </div>
        <div className="dash-stat">
          <span className="dash-stat-value">{ratings["Partially Accessible"] ?? 0}</span>
          <span className="dash-stat-label">Partially accessible</span>
        </div>
        <div className="dash-stat">
          <span className="dash-stat-value">{ratings["Not Accessible"] ?? 0}</span>
          <span className="dash-stat-label">Not accessible</span>
        </div>
        <div className="dash-stat">
          <span className="dash-stat-value">{ratings.Unverified ?? 0}</span>
          <span className="dash-stat-label">Unverified</span>
        </div>
      </section>

      <section className="content-card mt-4" aria-labelledby="pending-places">
        <div className="content-card-head">
          <div>
            <h2 id="pending-places">Place suggestions awaiting approval</h2>
            <p className="text-muted mb-0">
              Approving publishes the place with an Unverified score until facilities are
              verified.
            </p>
          </div>
          <span className="badge text-bg-secondary">{pendingPlaces.length} pending</span>
        </div>
        {pendingPlaces.length === 0 ? (
          <EmptyState title="No place suggestions waiting">All submissions are processed.</EmptyState>
        ) : (
          <div className="table-responsive">
            <table className="table align-middle">
              <thead>
                <tr>
                  <th scope="col">Place</th>
                  <th scope="col">Category</th>
                  <th scope="col">Location</th>
                  <th scope="col">Submitted</th>
                  <th scope="col">Actions</th>
                </tr>
              </thead>
              <tbody>
                {pendingPlaces.map((place) => (
                  <tr key={place.id}>
                    <th scope="row">
                      {place.name}
                      <span className="d-block small text-muted">
                        by {place.creator?.name || "Unknown"}
                      </span>
                    </th>
                    <td>{place.category?.name}</td>
                    <td>
                      {place.address}, {place.city}
                      <span className="d-block small text-muted">
                        {place.latitude}, {place.longitude}
                      </span>
                    </td>
                    <td>{formatDate(place.created_at)}</td>
                    <td>
                      <div className="admin-actions">
                        <button
                          type="button"
                          className="btn btn-sm btn-success"
                          onClick={() => decidePlace(place, "approved")}
                          disabled={busy === `place-${place.id}`}
                        >
                          Approve
                        </button>
                        <button
                          type="button"
                          className="btn btn-sm btn-outline-danger"
                          onClick={() =>
                            setRejectingPlace(rejectingPlace === place.id ? null : place.id)
                          }
                        >
                          Reject
                        </button>
                        <Link
                          to={`/places/${place.id}`}
                          className="btn btn-sm btn-outline-secondary"
                        >
                          Preview
                        </Link>
                      </div>
                      {rejectingPlace === place.id && (
                        <div className="inline-review">
                          <label htmlFor={`reason-${place.id}`} className="form-label small">
                            Rejection reason
                          </label>
                          <input
                            id={`reason-${place.id}`}
                            className="form-control form-control-sm"
                            value={placeReasons[place.id] || ""}
                            onChange={(event) =>
                              setPlaceReasons((current) => ({
                                ...current,
                                [place.id]: event.target.value,
                              }))
                            }
                          />
                          <button
                            type="button"
                            className="btn btn-sm btn-danger mt-2"
                            onClick={() => decidePlace(place, "rejected")}
                            disabled={busy === `place-${place.id}`}
                          >
                            Confirm rejection
                          </button>
                        </div>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <section className="content-card mt-4" aria-labelledby="pending-reports">
        <div className="content-card-head">
          <div>
            <h2 id="pending-reports">Accessibility reports awaiting verification</h2>
            <p className="text-muted mb-0">
              Approving a facility report updates the score immediately. AI notes are suggestions
              only.
            </p>
          </div>
          <span className="badge text-bg-secondary">{reports.length} pending</span>
        </div>
        {reports.length === 0 ? (
          <EmptyState title="No reports waiting">The verification queue is clear.</EmptyState>
        ) : (
          <ul className="review-queue">
            {reports.map((report) => (
              <li key={report.id} className="review-queue-item">
                <div className="review-queue-head">
                  <div>
                    <Link to={`/places/${report.place?.id}`} className="fw-semibold">
                      {report.place?.name}
                    </Link>
                    <span className="text-muted small">
                      {" "}
                      - {report.feature?.label || "General accessibility issue"} | by{" "}
                      {report.user?.name} on {formatDate(report.created_at)}
                    </span>
                  </div>
                  <StatusBadge status={report.status} />
                </div>
                <p className="review-comment">{report.comment}</p>
                {report.feature && (
                  <p className="small mb-2">
                    Reported finding: <strong>{statusLabel(report.observed_status)}</strong>
                  </p>
                )}
                {report.ai_analyses?.length > 0 && (
                  <div className="ai-chip-note">
                    AI suggestion present and unverified. Do not approve based on AI alone.
                  </div>
                )}
                <div className="review-form">
                  <label htmlFor={`notes-${report.id}`} className="form-label small">
                    Verification notes (required for rejection)
                  </label>
                  <div className="review-form-row">
                    <input
                      id={`notes-${report.id}`}
                      className="form-control form-control-sm"
                      value={reportNotes[report.id] || ""}
                      onChange={(event) =>
                        setReportNotes((current) => ({
                          ...current,
                          [report.id]: event.target.value,
                        }))
                      }
                      placeholder="What evidence did you check?"
                    />
                    <button
                      type="button"
                      className="btn btn-sm btn-success"
                      onClick={() => verifyReport(report, "approved")}
                      disabled={busy === `report-${report.id}`}
                    >
                      Approve
                    </button>
                    <button
                      type="button"
                      className="btn btn-sm btn-outline-danger"
                      onClick={() => verifyReport(report, "rejected")}
                      disabled={busy === `report-${report.id}`}
                    >
                      Reject
                    </button>
                  </div>
                </div>
              </li>
            ))}
          </ul>
        )}
      </section>

      <section className="content-card mt-4" aria-labelledby="users-heading">
        <div className="content-card-head">
          <div>
            <h2 id="users-heading">Registered users</h2>
            <p className="text-muted mb-0">
              Deactivate abusive accounts or promote trusted contributors to administrators.
            </p>
          </div>
        </div>
        <div className="table-responsive">
          <table className="table align-middle">
            <thead>
              <tr>
                <th scope="col">User</th>
                <th scope="col">Role</th>
                <th scope="col">Active</th>
                <th scope="col">Reports</th>
                <th scope="col">Reviews</th>
                <th scope="col">Joined</th>
                <th scope="col">Actions</th>
              </tr>
            </thead>
            <tbody>
              {users.map((user) => (
                <tr key={user.id}>
                  <th scope="row">
                    {user.name}
                    <span className="d-block small text-muted">{user.email}</span>
                  </th>
                  <td>
                    <select
                      className="form-select form-select-sm"
                      value={user.role}
                      aria-label={`Role for ${user.name}`}
                      onChange={(event) => changeRole(user, event.target.value)}
                      disabled={busy === `user-${user.id}`}
                    >
                      <option value="user">User</option>
                      <option value="admin">Admin</option>
                    </select>
                  </td>
                  <td>
                    <StatusBadge status={user.is_active ? "approved" : "rejected"}>
                      {user.is_active ? "Active" : "Inactive"}
                    </StatusBadge>
                  </td>
                  <td>{user.reports_count}</td>
                  <td>{user.reviews_count}</td>
                  <td>{formatDate(user.created_at)}</td>
                  <td>
                    <button
                      type="button"
                      className="btn btn-sm btn-outline-secondary"
                      onClick={() => toggleUser(user)}
                      disabled={busy === `user-${user.id}`}
                    >
                      {user.is_active ? "Deactivate" : "Reactivate"}
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="content-card mt-4" aria-labelledby="categories-heading">
        <div className="content-card-head">
          <div>
            <h2 id="categories-heading">Place categories</h2>
            <p className="text-muted mb-0">Manage the categories available to contributors.</p>
          </div>
        </div>
        <div className="row g-4">
          <div className="col-lg-7">
            <ul className="category-admin-list">
              {categories.map((category) => (
                <li key={category.id}>
                  <span className="fw-semibold">{category.name}</span>
                  <span className="text-muted small">
                    {category.place_count} published | {category.slug}
                  </span>
                </li>
              ))}
            </ul>
          </div>
          <div className="col-lg-5">
            <form onSubmit={createCategory}>
              <h3 className="h5">Add category</h3>
              <ErrorAlert error={categoryError} />
              <div className="mb-2">
                <label htmlFor="category-name" className="form-label">
                  Name
                </label>
                <input
                  id="category-name"
                  className="form-control"
                  required
                  value={newCategory.name}
                  onChange={(event) =>
                    setNewCategory((current) => ({ ...current, name: event.target.value }))
                  }
                />
              </div>
              <div className="mb-3">
                <label htmlFor="category-description" className="form-label">
                  Description
                </label>
                <input
                  id="category-description"
                  className="form-control"
                  value={newCategory.description}
                  onChange={(event) =>
                    setNewCategory((current) => ({
                      ...current,
                      description: event.target.value,
                    }))
                  }
                />
              </div>
              <button type="submit" className="btn btn-primary">
                Add category
              </button>
            </form>
          </div>
        </div>
      </section>
    </div>
  );
}
