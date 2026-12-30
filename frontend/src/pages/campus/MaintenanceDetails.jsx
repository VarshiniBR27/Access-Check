import { useCallback, useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { api, formatDateTime } from "../../api";
import { ErrorAlert, Spinner, StatusBadge, usePageTitle } from "../../components/UI";

export default function MaintenanceDetails() {
  const { id } = useParams();
  usePageTitle("Maintenance request");
  const [request, setRequest] = useState(null);
  const [statusForm, setStatusForm] = useState({ status: "in_progress", message: "", resolution_note: "", reason: "" });
  const [assignee, setAssignee] = useState("");
  const [note, setNote] = useState("");
  const [verifyForm, setVerifyForm] = useState({
    message: "",
    apply_facility_status: false,
    facility_availability: "not_verified",
  });
  const [rejectReason, setRejectReason] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState(null);

  const load = useCallback(() => {
    setSaving(true);
    api(`/api/maintenance/requests/${id}`)
      .then((data) => setRequest(data.request))
      .catch(setError)
      .finally(() => setSaving(false));
  }, [id]);

  useEffect(load, [load]);

  const run = async (path, method, body) => {
    setSaving(true);
    setError(null);
    try {
      await api(`/api/maintenance/requests/${id}/${path}`, { method, body });
      load();
    } catch (err) {
      setError(err);
    } finally {
      setSaving(false);
    }
  };

  if (saving && !request) return <div className="container section"><Spinner label="Loading request" /></div>;
  if (!request) return <div className="container section"><ErrorAlert error={error} /></div>;

  const closed = ["verified", "rejected", "cancelled"].includes(request.status);

  return (
    <div className="container section">
      <div className="page-heading">
        <p className="eyebrow">{request.code}</p>
        <h1>{request.title}</h1>
        <p className="text-muted">{request.facility_name}</p>
        <div className="d-flex gap-2 flex-wrap">
          <StatusBadge status={request.status}>{request.overdue ? "Overdue" : undefined}</StatusBadge>
          <StatusBadge status={request.priority} />
        </div>
      </div>

      {error && <ErrorAlert error={error} />}

      <section className="content-card" aria-labelledby="maintenance-summary">
        <h2 id="maintenance-summary">Request summary</h2>
        <dl className="row">
          <dt className="col-sm-3">Priority</dt><dd className="col-sm-9">{request.priority}</dd>
          <dt className="col-sm-3">Source</dt><dd className="col-sm-9">{request.source}</dd>
          <dt className="col-sm-3">Assigned to</dt><dd className="col-sm-9">{request.assigned_to_name || "Unassigned"}</dd>
          <dt className="col-sm-3">Due</dt><dd className="col-sm-9">{formatDateTime(request.due_at)}</dd>
          <dt className="col-sm-3">Resolved</dt><dd className="col-sm-9">{formatDateTime(request.resolved_at)}</dd>
          <dt className="col-sm-3">Verified</dt><dd className="col-sm-9">{formatDateTime(request.verified_at)}</dd>
        </dl>
        {request.description && <p>{request.description}</p>}
        {request.resolution_note && <p><strong>Resolution:</strong> {request.resolution_note}</p>}
        {request.reject_reason && <p><strong>Reason:</strong> {request.reject_reason}</p>}
        {request.finding_title && <p><strong>Linked finding:</strong> {request.finding_title}</p>}
      </section>

      <section className="content-card mt-4" aria-labelledby="maintenance-timeline">
        <h2 id="maintenance-timeline">Work log</h2>
        {request.updates.length === 0 ? (
          <p className="text-muted">No updates recorded.</p>
        ) : (
          <ol className="timeline">
            {request.updates.map((item) => (
              <li key={item.id}>
                <strong>{item.update_type.replaceAll("_", " ")}</strong>
                {item.old_status && item.new_status && (
                  <span className="text-muted"> · {item.old_status} → {item.new_status}</span>
                )}
                <div className="text-muted">{formatDateTime(item.created_at)} by {item.author || "System"}</div>
                {item.message && <p className="mb-0">{item.message}</p>}
              </li>
            ))}
          </ol>
        )}
      </section>

      {!closed && (
        <div className="row g-4 mt-4">
          <div className="col-lg-6">
            <section className="content-card" aria-labelledby="assign-work">
              <h2 id="assign-work">Assign work</h2>
              <form onSubmit={(event) => { event.preventDefault(); run("assign", "PATCH", { assigned_to: assignee ? Number(assignee) : null }); }}>
                <label className="form-label" htmlFor="assignee-id">Assignee user ID</label>
                <input
                  id="assignee-id"
                  className="form-control"
                  inputMode="numeric"
                  value={assignee}
                  onChange={(event) => setAssignee(event.target.value)}
                  placeholder="Leave blank to unassign"
                />
                <button type="submit" className="btn btn-outline-primary mt-3" disabled={saving}>Save assignment</button>
              </form>
            </section>

            <section className="content-card mt-4" aria-labelledby="update-status">
              <h2 id="update-status">Update status</h2>
              <form onSubmit={(event) => { event.preventDefault(); run("status", "PATCH", statusForm); }}>
                <div className="mb-3">
                  <label className="form-label" htmlFor="maintenance-status">Status</label>
                  <select
                    id="maintenance-status"
                    className="form-select"
                    value={statusForm.status}
                    onChange={(event) => setStatusForm({ ...statusForm, status: event.target.value })}
                  >
                    {["assigned", "in_progress", "on_hold", "resolved", "cancelled"].map((value) => (
                      <option key={value} value={value}>{value.replaceAll("_", " ")}</option>
                    ))}
                  </select>
                </div>
                {statusForm.status === "resolved" && (
                  <div className="mb-3">
                    <label className="form-label" htmlFor="resolution-note">Resolution note</label>
                    <textarea
                      id="resolution-note"
                      className="form-control"
                      rows="3"
                      value={statusForm.resolution_note}
                      onChange={(event) => setStatusForm({ ...statusForm, resolution_note: event.target.value })}
                      required
                    />
                  </div>
                )}
                {statusForm.status === "cancelled" && (
                  <div className="mb-3">
                    <label className="form-label" htmlFor="cancel-reason">Cancellation reason</label>
                    <input
                      id="cancel-reason"
                      className="form-control"
                      value={statusForm.reason}
                      onChange={(event) => setStatusForm({ ...statusForm, reason: event.target.value })}
                      required
                    />
                  </div>
                )}
                <div className="mb-3">
                  <label className="form-label" htmlFor="status-message">Message</label>
                  <input
                    id="status-message"
                    className="form-control"
                    value={statusForm.message}
                    onChange={(event) => setStatusForm({ ...statusForm, message: event.target.value })}
                  />
                </div>
                <button type="submit" className="btn btn-primary" disabled={saving}>Save status</button>
              </form>
            </section>
          </div>

          <div className="col-lg-6">
            <section className="content-card" aria-labelledby="work-note">
              <h2 id="work-note">Add work note</h2>
              <form onSubmit={(event) => { event.preventDefault(); run("updates", "POST", { message: note }); setNote(""); }}>
                <label className="form-label" htmlFor="work-note-text">Note</label>
                <textarea
                  id="work-note-text"
                  className="form-control"
                  rows="3"
                  value={note}
                  onChange={(event) => setNote(event.target.value)}
                  required
                />
                <button type="submit" className="btn btn-outline-primary mt-3" disabled={saving}>Add note</button>
              </form>
            </section>

            {request.status === "resolved" && (
              <section className="content-card mt-4" aria-labelledby="verify-work">
                <h2 id="verify-work">Verify repair</h2>
                <form onSubmit={(event) => { event.preventDefault(); run("verify", "POST", verifyForm); }}>
                  <div className="mb-3">
                    <label className="form-label" htmlFor="verify-message">Verification note</label>
                    <input
                      id="verify-message"
                      className="form-control"
                      value={verifyForm.message}
                      onChange={(event) => setVerifyForm({ ...verifyForm, message: event.target.value })}
                    />
                  </div>
                  <div className="form-check mb-3">
                    <input
                      id="apply-maintenance-status"
                      className="form-check-input"
                      type="checkbox"
                      checked={verifyForm.apply_facility_status}
                      onChange={(event) => setVerifyForm({ ...verifyForm, apply_facility_status: event.target.checked })}
                    />
                    <label className="form-check-label" htmlFor="apply-maintenance-status">
                      Update the linked facility availability
                    </label>
                  </div>
                  {verifyForm.apply_facility_status && (
                    <div className="mb-3">
                      <label className="form-label" htmlFor="maintenance-availability">New availability</label>
                      <select
                        id="maintenance-availability"
                        className="form-select"
                        value={verifyForm.facility_availability}
                        onChange={(event) => setVerifyForm({ ...verifyForm, facility_availability: event.target.value })}
                      >
                        {["not_verified", "available", "under_maintenance", "out_of_service", "temporarily_closed"].map((value) => (
                          <option key={value} value={value}>{value.replaceAll("_", " ")}</option>
                        ))}
                      </select>
                    </div>
                  )}
                  <button type="submit" className="btn btn-success" disabled={saving}>Verify repair</button>
                </form>
              </section>
            )}

            <section className="content-card mt-4" aria-labelledby="reject-work">
              <h2 id="reject-work">Reject request</h2>
              <form onSubmit={(event) => { event.preventDefault(); run("reject", "POST", { reason: rejectReason }); setRejectReason(""); }}>
                <label className="form-label" htmlFor="reject-reason">Reason</label>
                <input
                  id="reject-reason"
                  className="form-control"
                  value={rejectReason}
                  onChange={(event) => setRejectReason(event.target.value)}
                  required
                />
                <button type="submit" className="btn btn-outline-danger mt-3" disabled={saving}>Reject request</button>
              </form>
            </section>
          </div>
        </div>
      )}
    </div>
  );
}
