import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, formatDateTime } from "../../api";
import { useAuth } from "../../auth";
import { ErrorAlert, Spinner, StatusBadge, usePageTitle } from "../../components/UI";

export default function FacilityDashboard() {
  usePageTitle("Facility availability");
  const { user } = useAuth();
  const [stats, setStats] = useState(null);
  const [facilities, setFacilities] = useState([]);
  const [filters, setFilters] = useState({ q: "", availability: "", category: "" });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const load = useCallback((currentFilters) => {
    const params = new URLSearchParams({ per_page: "60" });
    Object.entries(currentFilters).forEach(([key, value]) => {
      if (value) params.set(key, value);
    });
    setLoading(true);
    Promise.all([api("/api/facilities/stats"), api(`/api/facilities?${params}`)])
      .then(([statsData, facilityData]) => {
        setStats(statsData);
        setFacilities(facilityData.facilities);
        setError(null);
      })
      .catch(setError)
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    load(filters);
  }, [load, filters]);

  const submitFilter = (event) => {
    event.preventDefault();
    load(filters);
  };

  return (
    <div className="container section">
      <div className="page-heading">
        <p className="eyebrow">Infrastructure operations</p>
        <h1>Facility availability</h1>
        <p className="text-muted">
          New facilities remain <strong>Not Verified</strong> until an authorized inspector confirms
          their status. Colour, text and icons are used together.
        </p>
      </div>

      {error && <ErrorAlert error={error} onRetry={() => load(filters)} />}

      {stats && (
        <div className="dashboard-stats">
          <div className="dash-stat"><span className="dash-stat-value">{stats.total}</span><span className="dash-stat-label">Total facilities</span></div>
          <div className="dash-stat"><span className="dash-stat-value">{stats.by_status.available}</span><span className="dash-stat-label">Available</span></div>
          <div className="dash-stat"><span className="dash-stat-value">{stats.by_status.under_maintenance}</span><span className="dash-stat-label">Under maintenance</span></div>
          <div className="dash-stat"><span className="dash-stat-value">{stats.by_status.out_of_service}</span><span className="dash-stat-label">Out of service</span></div>
          <div className="dash-stat"><span className="dash-stat-value">{stats.by_status.not_verified}</span><span className="dash-stat-label">Not verified</span></div>
          <div className="dash-stat"><span className="dash-stat-value">{stats.by_status.temporarily_closed}</span><span className="dash-stat-label">Temporarily closed</span></div>
        </div>
      )}

      <form className="filter-bar mt-4" onSubmit={submitFilter} aria-label="Filter facilities">
        <label>
          Search
          <input
            className="form-control"
            value={filters.q}
            onChange={(event) => setFilters({ ...filters, q: event.target.value })}
            placeholder="Name or facility code"
          />
        </label>
        <label>
          Status
          <select
            className="form-select"
            value={filters.availability}
            onChange={(event) => setFilters({ ...filters, availability: event.target.value })}
          >
            <option value="">All statuses</option>
            <option value="available">Available</option>
            <option value="not_available">Not Available</option>
            <option value="under_maintenance">Under Maintenance</option>
            <option value="out_of_service">Out of Service</option>
            <option value="not_verified">Not Verified</option>
            <option value="temporarily_closed">Temporarily Closed</option>
          </select>
        </label>
        <label>
          Category
          <input
            className="form-control"
            value={filters.category}
            onChange={(event) => setFilters({ ...filters, category: event.target.value })}
            placeholder="lift, ramp, restroom"
          />
        </label>
        <button type="submit" className="btn btn-primary align-self-end">Apply filters</button>
      </form>

      <section className="content-card mt-4" aria-labelledby="facility-list">
        <div className="content-card-head">
          <h2 id="facility-list">Registered facilities</h2>
          {user?.admin && <Link className="btn btn-sm btn-outline-primary" to="/admin/campus">Manage campus</Link>}
        </div>
        {loading ? (
          <Spinner label="Loading facilities" />
        ) : facilities.length === 0 ? (
          <p className="text-muted">No facilities match the current filters.</p>
        ) : (
          <div className="table-responsive">
            <table className="table align-middle">
              <caption className="visually-hidden">Facility availability status</caption>
              <thead>
                <tr>
                  <th scope="col">Facility</th>
                  <th scope="col">Category</th>
                  <th scope="col">Location</th>
                  <th scope="col">Availability</th>
                  <th scope="col">Last updated</th>
                </tr>
              </thead>
              <tbody>
                {facilities.map((facility) => (
                  <tr key={facility.id}>
                    <th scope="row"><Link to={`/facilities/${facility.id}`}>{facility.name}</Link></th>
                    <td>{facility.category}</td>
                    <td>{facility.location}</td>
                    <td><StatusBadge status={facility.availability}>{facility.availability_label}</StatusBadge></td>
                    <td>{formatDateTime(facility.last_updated_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
