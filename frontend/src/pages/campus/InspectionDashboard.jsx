import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, formatDateTime } from "../../api";
import { ErrorAlert, Spinner, StatusBadge, usePageTitle } from "../../components/UI";

const EMPTY_FORM = { template_id: "", facility_id: "", title: "", scheduled_for: "" };

export default function InspectionDashboard() {
  usePageTitle("Inspections");
  const [inspections, setInspections] = useState([]);
  const [templates, setTemplates] = useState([]);
  const [facilities, setFacilities] = useState([]);
  const [stats, setStats] = useState(null);
  const [form, setForm] = useState(EMPTY_FORM);
  const [filters, setFilters] = useState({ q: "", status: "", overdue: false });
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
      api("/api/inspections/stats"),
      api(`/api/inspections?${params}`),
      api("/api/inspection/templates"),
      api("/api/facilities?per_page=60"),
    ])
      .then(([statsData, inspectionData, templateData, facilityData]) => {
        setStats(statsData);
        setInspections(inspectionData.inspections);
        setTemplates(templateData.templates);
        setFacilities(facilityData.facilities);
        if (!form.template_id && templateData.templates[0]) {
          setForm((current) => ({ ...current, template_id: templateData.templates[0].id }));
        }
        setError(null);
      })
      .catch(setError)
      .finally(() => setLoading(false));
  }, [form.template_id]);

  useEffect(() => {
    load(filters);
  }, [load, filters]);

  const submitFilter = (event) => {
    event.preventDefault();
    load(filters);
  };

  const schedule = async (event) => {
    event.preventDefault();
    if (!form.scheduled_for) return;
    setSaving(true);
    try {
      await api("/api/inspections", {
        method: "POST",
        body: {
          ...form,
          template_id: Number(form.template_id),
          facility_id: Number(form.facility_id),
          scheduled_for: new Date(form.scheduled_for).toISOString(),
        },
      });
      setForm({ ...EMPTY_FORM, template_id: form.template_id });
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
        <p className="eyebrow">Accessibility assurance</p>
        <h1>Inspections</h1>
        <p className="text-muted">
          Checklist results are evidence-based. Completion never turns a failed critical item into
          an available facility.
        </p>
      </div>

      {error && <ErrorAlert error={error} onRetry={() => load(filters)} />}

      {stats && (
        <div className="dashboard-stats">
          <div className="dash-stat"><span className="dash-stat-value">{stats.total}</span><span className="dash-stat-label">Total inspections</span></div>
          <div className="dash-stat"><span className="dash-stat-value">{stats.by_status.scheduled}</span><span className="dash-stat-label">Scheduled</span></div>
          <div className="dash-stat"><span className="dash-stat-value">{stats.by_status.in_progress}</span><span className="dash-stat-label">In progress</span></div>
          <div className="dash-stat"><span className="dash-stat-value">{stats.by_status.completed}</span><span className="dash-stat-label">Completed</span></div>
          <div className="dash-stat"><span className="dash-stat-value">{stats.overdue}</span><span className="dash-stat-label">Overdue</span></div>
          <div className="dash-stat"><span className="dash-stat-value">{stats.open_critical_findings}</span><span className="dash-stat-label">Open critical findings</span></div>
        </div>
      )}

      <div className="row g-4 mt-4">
        <div className="col-lg-4">
          <section className="content-card" aria-labelledby="schedule-inspection">
            <h2 id="schedule-inspection">Schedule inspection</h2>
            <form onSubmit={schedule}>
              <div className="mb-3">
                <label className="form-label" htmlFor="inspection-template">Checklist</label>
                <select
                  id="inspection-template"
                  className="form-select"
                  value={form.template_id}
                  onChange={(event) => setForm({ ...form, template_id: event.target.value })}
                  required
                >
                  {templates.map((template) => (
                    <option key={template.id} value={template.id}>{template.name}</option>
                  ))}
                </select>
              </div>
              <div className="mb-3">
                <label className="form-label" htmlFor="inspection-facility">Facility</label>
                <select
                  id="inspection-facility"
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
                <label className="form-label" htmlFor="inspection-title">Title</label>
                <input
                  id="inspection-title"
                  className="form-control"
                  value={form.title}
                  onChange={(event) => setForm({ ...form, title: event.target.value })}
                  placeholder="Accessibility audit"
                />
              </div>
              <div className="mb-3">
                <label className="form-label" htmlFor="inspection-time">Scheduled time</label>
                <input
                  id="inspection-time"
                  className="form-control"
                  type="datetime-local"
                  value={form.scheduled_for}
                  onChange={(event) => setForm({ ...form, scheduled_for: event.target.value })}
                  required
                />
              </div>
              <button type="submit" className="btn btn-primary" disabled={saving || facilities.length === 0}>
                {saving ? "Scheduling..." : "Schedule inspection"}
              </button>
            </form>
          </section>
        </div>

        <div className="col-lg-8">
          <form className="filter-bar" onSubmit={submitFilter} aria-label="Filter inspections">
            <label>
              Search
              <input
                className="form-control"
                value={filters.q}
                onChange={(event) => setFilters({ ...filters, q: event.target.value })}
                placeholder="Title or inspection code"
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
                <option value="scheduled">Scheduled</option>
                <option value="in_progress">In progress</option>
                <option value="completed">Completed</option>
                <option value="cancelled">Cancelled</option>
              </select>
            </label>
            <div className="form-check align-self-end mb-2">
              <input
                id="overdue-filter"
                className="form-check-input"
                type="checkbox"
                checked={filters.overdue}
                onChange={(event) => setFilters({ ...filters, overdue: event.target.checked })}
              />
              <label className="form-check-label" htmlFor="overdue-filter">Overdue only</label>
            </div>
            <button type="submit" className="btn btn-primary align-self-end">Apply filters</button>
          </form>

          <section className="content-card mt-4" aria-labelledby="inspection-list">
            <h2 id="inspection-list">Inspection queue</h2>
            {loading ? (
              <Spinner label="Loading inspections" />
            ) : inspections.length === 0 ? (
              <p className="text-muted">No inspections match the current filters.</p>
            ) : (
              <div className="table-responsive">
                <table className="table align-middle">
                  <thead>
                    <tr>
                      <th scope="col">Inspection</th>
                      <th scope="col">Facility</th>
                      <th scope="col">Status</th>
                      <th scope="col">Score</th>
                      <th scope="col">Scheduled</th>
                    </tr>
                  </thead>
                  <tbody>
                    {inspections.map((inspection) => (
                      <tr key={inspection.id}>
                        <th scope="row">
                          <Link to={`/inspections/${inspection.id}`}>{inspection.title}</Link>
                          <div className="small text-muted">{inspection.code}</div>
                        </th>
                        <td>{inspection.facility_name}</td>
                        <td>
                          <StatusBadge status={inspection.status}>
                            {inspection.overdue ? "Overdue" : undefined}
                          </StatusBadge>
                        </td>
                        <td>{inspection.score === null ? "Not scored" : `${inspection.score}%`}</td>
                        <td>{formatDateTime(inspection.scheduled_for)}</td>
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
