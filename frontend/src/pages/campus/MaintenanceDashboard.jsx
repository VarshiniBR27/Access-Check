import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, formatDateTime } from "../../api";
import { ErrorAlert, Spinner, StatusBadge, usePageTitle } from "../../components/UI";

const EMPTY_FORM = { title: "", facility_id: "", priority: "medium", description: "" };

export default function MaintenanceDashboard() {
  usePageTitle("Maintenance");
  const [requests, setRequests] = useState([]);
  const [facilities, setFacilities] = useState([]);
  const [stats, setStats] = useState(null);
  const [form, setForm] = useState(EMPTY_FORM);
  const [filters, setFilters] = useState({ q: "", status: "", priority: "", overdue: false });
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState(null);

  const load = useCallback((currentFilters) => {
    const params = new URLSearchParams({ per_page: "60" });
    Object.entries(currentFilters).forEach(([key, value]) => {
      if (value) params.set(key, String(value));
    });
    setLoading(true);
    Promise.all([
      api("/api/maintenance/stats"),
      api(`/api/maintenance/requests?${params}`),
      api("/api/facilities?per_page=60"),
    ])
      .then(([statsData, requestData, facilityData]) => {
        setStats(statsData);
        setRequests(requestData.requests);
        setFacilities(facilityData.facilities);
        if (!form.facility_id && facilityData.facilities[0]) {
          setForm((current) => ({ ...current, facility_id: facilityData.facilities[0].id }));
        }
        setError(null);
      })
      .catch(setError)
      .finally(() => setLoading(false));
  }, [form.facility_id]);

  useEffect(() => {
    load(filters);
  }, [load, filters]);

  const submitFilter = (event) => {
    event.preventDefault();
    load(filters);
  };

  const createRequest = async (event) => {
    event.preventDefault();
    setSaving(true);
    try {
      await api("/api/maintenance/requests", {
        method: "POST",
        body: { ...form, facility_id: Number(form.facility_id) },
      });
      setForm({ ...EMPTY_FORM, facility_id: form.facility_id });
      load(filters);
    } catch (err) {
      setError(err);
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="container section">
      <div className="page-heading">
        <p className="eyebrow">Operations and repairs</p>
        <h1>Maintenance requests</h1>
        <p className="text-muted">
          Work orders link findings to repairs. Closure requires a resolution note and independent
          verification before a facility can be marked available again.
        </p>
      </div>

      {error && <ErrorAlert error={error} onRetry={() => load(filters)} />}

      {stats && (
        <div className="dashboard-stats">
          <div className="dash-stat"><span className="dash-stat-value">{stats.total}</span><span className="dash-stat-label">Total requests</span></div>
          <div className="dash-stat"><span className="dash-stat-value">{stats.by_status.open + stats.by_status.assigned}</span><span className="dash-stat-label">Awaiting work</span></div>
          <div className="dash-stat"><span className="dash-stat-value">{stats.by_status.in_progress}</span><span className="dash-stat-label">In progress</span></div>
          <div className="dash-stat"><span className="dash-stat-value">{stats.by_status.resolved}</span><span className="dash-stat-label">Awaiting verification</span></div>
          <div className="dash-stat"><span className="dash-stat-value">{stats.by_status.verified}</span><span className="dash-stat-label">Verified</span></div>
          <div className="dash-stat"><span className="dash-stat-value">{stats.overdue}</span><span className="dash-stat-label">Overdue</span></div>
        </div>
      )}

      <div className="row g-4 mt-4">
        <div className="col-lg-4">
          <section className="content-card" aria-labelledby="new-maintenance">
            <h2 id="new-maintenance">Raise a request</h2>
            <form onSubmit={createRequest}>
              <div className="mb-3">
                <label className="form-label" htmlFor="maintenance-title">Title</label>
                <input
                  id="maintenance-title"
                  className="form-control"
                  value={form.title}
                  onChange={(event) => setForm({ ...form, title: event.target.value })}
                  required
                />
              </div>
              <div className="mb-3">
                <label className="form-label" htmlFor="maintenance-facility">Facility</label>
                <select
                  id="maintenance-facility"
                  className="form-select"
                  value={form.facility_id}
                  onChange={(event) => setForm({ ...form, facility_id: event.target.value })}
                  required
                >
                  <option value="">Select a facility</option>
                  {facilities.map((facility) => (
                    <option key={facility.id} value={facility.id}>{facility.name}</option>
                  ))}
                </select>
              </div>
              <div className="mb-3">
                <label className="form-label" htmlFor="maintenance-priority">Priority</label>
                <select
                  id="maintenance-priority"
                  className="form-select"
                  value={form.priority}
                  onChange={(event) => setForm({ ...form, priority: event.target.value })}
                >
                  {["low", "medium", "high", "critical"].map((value) => (
                    <option key={value} value={value}>{value}</option>
                  ))}
                </select>
              </div>
              <div className="mb-3">
                <label className="form-label" htmlFor="maintenance-description">Description</label>
                <textarea
                  id="maintenance-description"
                  className="form-control"
                  rows="3"
                  value={form.description}
                  onChange={(event) => setForm({ ...form, description: event.target.value })}
                />
              </div>
              <button type="submit" className="btn btn-primary" disabled={saving || facilities.length === 0}>
                {saving ? "Creating..." : "Raise request"}
              </button>
            </form>
          </section>
        </div>

        <div className="col-lg-8">
          <form className="filter-bar" onSubmit={submitFilter} aria-label="Filter maintenance requests">
            <label>
              Search
              <input
                className="form-control"
                value={filters.q}
                onChange={(event) => setFilters({ ...filters, q: event.target.value })}
                placeholder="Title or request code"
              />
            </label>
            <label>
              Status
              <select
                className="form-select"
                value={filters.status}
                onChange={(event) => setFilters({ ...filters, status: event.target.value })}
              >
                <option value="">All statuses</option>
                {["open", "assigned", "in_progress", "on_hold", "resolved", "verified", "rejected", "cancelled"].map((value) => (
                  <option key={value} value={value}>{value.replaceAll("_", " ")}</option>
                ))}
              </select>
            </label>
            <label>
              Priority
              <select
                className="form-select"
                value={filters.priority}
                onChange={(event) => setFilters({ ...filters, priority: event.target.value })}
              >
                <option value="">All priorities</option>
                {["low", "medium", "high", "critical"].map((value) => (
                  <option key={value} value={value}>{value}</option>
                ))}
              </select>
            </label>
            <div className="form-check align-self-end mb-2">
              <input
                id="maintenance-overdue-filter"
                className="form-check-input"
                type="checkbox"
                checked={filters.overdue}
                onChange={(event) => setFilters({ ...filters, overdue: event.target.checked })}
              />
              <label className="form-check-label" htmlFor="maintenance-overdue-filter">Overdue only</label>
            </div>
            <button type="submit" className="btn btn-primary align-self-end">Apply filters</button>
          </form>

          <section className="content-card mt-4" aria-labelledby="maintenance-list">
            <h2 id="maintenance-list">Work queue</h2>
            {loading ? (
              <Spinner label="Loading maintenance requests" />
            ) : requests.length === 0 ? (
              <p className="text-muted">No maintenance requests match the current filters.</p>
            ) : (
              <div className="table-responsive">
                <table className="table align-middle">
                  <thead>
                    <tr>
                      <th scope="col">Request</th>
                      <th scope="col">Facility</th>
                      <th scope="col">Priority</th>
                      <th scope="col">Status</th>
                      <th scope="col">Due</th>
                    </tr>
                  </thead>
                  <tbody>
                    {requests.map((item) => (
                      <tr key={item.id}>
                        <th scope="row">
                          <Link to={`/maintenance/${item.id}`}>{item.title}</Link>
                          <div className="small text-muted">{item.code}</div>
                        </th>
                        <td>{item.facility_name}</td>
                        <td><StatusBadge status={item.priority} /></td>
                        <td><StatusBadge status={item.status}>{item.overdue ? "Overdue" : undefined}</StatusBadge></td>
                        <td>{formatDateTime(item.due_at)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        </div>
      </div>
    </div>
  );
}
