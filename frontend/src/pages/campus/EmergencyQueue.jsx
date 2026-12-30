import { useCallback, useEffect, useState } from "react";
import { api, formatDateTime, statusLabel } from "../../api";
import { ErrorAlert, Spinner, StatusBadge, usePageTitle } from "../../components/UI";

const EMPTY_FILTERS = { q: "", status: "" };
const STATUSES = ["pending", "accepted", "assistance_provided", "resolved", "cancelled"];

export default function EmergencyQueue() {
  usePageTitle("Emergency response queue");
  const [requests, setRequests] = useState([]);
  const [stats, setStats] = useState(null);
  const [filters, setFilters] = useState(EMPTY_FILTERS);
  const [selectedId, setSelectedId] = useState(null);
  const [detail, setDetail] = useState(null);
  const [note, setNote] = useState("");
  const [loading, setLoading] = useState(true);
  const [detailLoading, setDetailLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null);

  const loadQueue = useCallback((currentFilters) => {
    const params = new URLSearchParams({ per_page: "60" });
    Object.entries(currentFilters).forEach(([key, value]) => {
      if (value) params.set(key, String(value));
    });
    setLoading(true);
    Promise.all([
      api("/api/emergency/stats"),
      api(`/api/emergency/sos?${params}`),
    ])
      .then(([statsData, queueData]) => {
        setStats(statsData);
        setRequests(queueData.sos_requests);
        setNotice(queueData.safety_notice);
        setError(null);
      })
      .catch(setError)
      .finally(() => setLoading(false));
  }, []);

  const loadDetail = useCallback((id) => {
    if (!id) {
      setDetail(null);
      return;
    }
    setDetailLoading(true);
    api(`/api/emergency/sos/${id}`)
      .then((data) => {
        setDetail(data);
        setNotice(data.safety_notice);
        setError(null);
      })
      .catch(setError)
      .finally(() => setDetailLoading(false));
  }, []);

  useEffect(() => {
    loadQueue(filters);
  }, [filters, loadQueue]);

  useEffect(() => {
    if (!selectedId && requests.length) setSelectedId(requests[0].id);
  }, [requests, selectedId]);

  useEffect(() => {
    loadDetail(selectedId);
  }, [selectedId, loadDetail]);

  const act = async (action) => {
    if (!selectedId) return;
    setSaving(true);
    try {
      await api(`/api/emergency/sos/${selectedId}/${action}`, {
        method: "POST",
        body: { note },
      });
      setNote("");
      await Promise.all([loadQueue(filters), loadDetail(selectedId)]);
    } catch (err) {
      setError(err);
    } finally {
      setSaving(false);
    }
  };

  const current = detail?.sos_request;
  const open = current && !["resolved", "cancelled"].includes(current.status);

  return (
    <div className="container section">
      <div className="page-heading">
        <p className="eyebrow">Operations and response</p>
        <h1>Emergency response queue</h1>
        <p className="text-muted">
          Record staff response to SOS requests. This queue does not contact police, ambulance,
          fire, or other external emergency services.
        </p>
      </div>

      {notice && <div className="alert alert-warning" role="note">{notice}</div>}
      {error && <ErrorAlert error={error} onRetry={() => loadQueue(filters)} />}

      {stats && (
        <div className="dashboard-stats">
          <div className="dash-stat"><span className="dash-stat-value">{stats.open}</span><span className="dash-stat-label">Open requests</span></div>
          <div className="dash-stat"><span className="dash-stat-value">{stats.counts.pending}</span><span className="dash-stat-label">Pending</span></div>
          <div className="dash-stat"><span className="dash-stat-value">{stats.counts.accepted}</span><span className="dash-stat-label">Accepted</span></div>
          <div className="dash-stat"><span className="dash-stat-value">{stats.counts.assistance_provided}</span><span className="dash-stat-label">Assistance recorded</span></div>
          <div className="dash-stat"><span className="dash-stat-value">{stats.counts.resolved}</span><span className="dash-stat-label">Resolved</span></div>
        </div>
      )}

      <form className="filter-bar mt-4" onSubmit={(event) => { event.preventDefault(); loadQueue(filters); }} aria-label="Filter emergency queue">
        <label>
          Search
          <input
            className="form-control"
            value={filters.q}
            onChange={(event) => setFilters({ ...filters, q: event.target.value })}
            placeholder="Place, message or location note"
          />
        </label>
        <label>
          Status
          <select
            className="form-select"
            value={filters.status}
            onChange={(event) => setFilters({ ...filters, status: event.target.value })}
          >
            <option value="">All open and closed</option>
            {STATUSES.map((value) => (
              <option key={value} value={value}>{statusLabel(value)}</option>
            ))}
          </select>
        </label>
        <button type="submit" className="btn btn-outline-primary">Apply</button>
      </form>

      {loading ? (
        <Spinner label="Loading emergency queue" />
      ) : requests.length === 0 ? (
        <div className="content-card">No SOS requests match the current filters.</div>
      ) : (
        <div className="row g-4 mt-4">
          <div className="col-lg-5">
            <section className="content-card" aria-labelledby="sos-queue-list">
              <h2 id="sos-queue-list">Requests</h2>
              <div className="list-group">
                {requests.map((item) => (
                  <button
                    type="button"
                    key={item.id}
                    className={`list-group-item list-group-item-action${item.id === selectedId ? " active" : ""}`}
                    onClick={() => { setSelectedId(item.id); setNote(""); }}
                  >
                    <div className="d-flex justify-content-between gap-2">
                      <strong>{item.place?.name || `Place ${item.place_id}`}</strong>
                      <StatusBadge status={item.status} />
                    </div>
                    <small className="d-block text-muted mt-1">
                      {statusLabel(item.emergency_type)} · {formatDateTime(item.created_at)}
                    </small>
                  </button>
                ))}
              </div>
            </section>
          </div>

          <div className="col-lg-7">
            <section className="content-card" aria-labelledby="sos-queue-detail">
              <h2 id="sos-queue-detail">Request detail</h2>
              {detailLoading ? (
                <Spinner label="Loading request detail" />
              ) : !detail ? (
                <p className="text-muted">Select a request to view its response history.</p>
              ) : (
                <>
                  <dl className="row mb-3">
                    <dt className="col-sm-4">Requester</dt>
                    <dd className="col-sm-8">{current.user?.name || "Unknown"}</dd>
                    <dt className="col-sm-4">Emergency type</dt>
                    <dd className="col-sm-8">{statusLabel(current.emergency_type)}</dd>
                    <dt className="col-sm-4">Contact</dt>
                    <dd className="col-sm-8">{current.contact_number || "Not provided"}</dd>
                    <dt className="col-sm-4">Location note</dt>
                    <dd className="col-sm-8">{current.location_note || "Not provided"}</dd>
                    <dt className="col-sm-4">Message</dt>
                    <dd className="col-sm-8">{current.message || "No additional message"}</dd>
                    <dt className="col-sm-4">Handler</dt>
                    <dd className="col-sm-8">{current.handled_by || "Unassigned"}</dd>
                  </dl>

                  <div className="mb-3">
                    <label className="form-label" htmlFor="emergency-response-note">Response note</label>
                    <textarea
                      id="emergency-response-note"
                      className="form-control"
                      rows="3"
                      value={note}
                      onChange={(event) => setNote(event.target.value)}
                      placeholder="Required when resolving; useful for every response step"
                      disabled={!open || saving}
                    />
                  </div>

                  <div className="d-flex flex-wrap gap-2 mb-4">
                    <button type="button" className="btn btn-primary" disabled={!open || current.status !== "pending" || saving} onClick={() => act("accept")}>
                      Accept
                    </button>
                    <button type="button" className="btn btn-outline-primary" disabled={!open || current.status !== "accepted" || saving} onClick={() => act("assistance")}>
                      Record assistance
                    </button>
                    <button type="button" className="btn btn-success" disabled={!open || saving} onClick={() => act("resolve")}>
                      Resolve
                    </button>
                    <button type="button" className="btn btn-outline-danger" disabled={!open || saving} onClick={() => act("cancel")}>
                      Cancel
                    </button>
                  </div>

                  {detail.emergency_contacts?.length > 0 && (
                    <div className="mb-4">
                      <h3>On-site emergency contacts</h3>
                      <ul className="list-unstyled">
                        {detail.emergency_contacts.map((contact) => (
                          <li key={contact.id}>
                            <strong>{contact.name}</strong> — {contact.phone}
                            {contact.is_primary ? " (primary)" : ""}
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}

                  <div>
                    <h3>Response history</h3>
                    {detail.response_log.length === 0 ? (
                      <p className="text-muted">No staff response recorded yet.</p>
                    ) : (
                      <ol className="timeline">
                        {detail.response_log.map((entry) => (
                          <li key={entry.id}>
                            <StatusBadge status={entry.new_status} />
                            <span className="ms-2">{entry.responder || "System"}</span>
                            <small className="d-block text-muted">{formatDateTime(entry.created_at)}</small>
                            {entry.note && <p className="mb-0">{entry.note}</p>}
                          </li>
                        ))}
                      </ol>
                    )}
                  </div>
                </>
              )}
            </section>
          </div>
        </div>
      )}
    </div>
  );
}
