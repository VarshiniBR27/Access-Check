import { useCallback, useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { api, formatDateTime } from "../../api";
import { useAuth } from "../../auth";
import { ErrorAlert, Spinner, StatusBadge, usePageTitle } from "../../components/UI";

const STATUSES = [
  "available",
  "not_available",
  "under_maintenance",
  "out_of_service",
  "not_verified",
  "temporarily_closed",
];

export default function FacilityDetails() {
  const { id } = useParams();
  usePageTitle("Facility details");
  const { user } = useAuth();
  const [facility, setFacility] = useState(null);
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(true);
  const [status, setStatus] = useState("not_verified");
  const [reason, setReason] = useState("");
  const [verify, setVerify] = useState(false);
  const [saving, setSaving] = useState(false);

  const load = useCallback(() => {
    setLoading(true);
    api(`/api/facilities/${id}`)
      .then((data) => {
        setFacility(data.facility);
        setStatus(data.facility.availability);
        setError(null);
      })
      .catch(setError)
      .finally(() => setLoading(false));
  }, [id]);

  useEffect(load, [load]);

  const update = async (event) => {
    event.preventDefault();
    setSaving(true);
    try {
      await api(`/api/facilities/${id}/availability`, {
        method: "PATCH",
        body: { availability: status, reason, verify },
      });
      setReason("");
      setVerify(false);
      load();
    } catch (err) {
      setError(err);
    } finally {
      setSaving(false);
    }
  };

  if (loading) return <div className="container section"><Spinner label="Loading facility" /></div>;
  if (!facility) return <div className="container section"><ErrorAlert error={error} /></div>;

  return (
    <div className="container section">
      <div className="page-heading">
        <p className="eyebrow">Facility record</p>
        <h1>{facility.name}</h1>
        <p className="text-muted">{facility.location}</p>
      </div>
      {error && <ErrorAlert error={error} />}

      <section className="content-card" aria-labelledby="current-status">
        <h2 id="current-status">Current availability</h2>
        <p>
          <StatusBadge status={facility.availability}>{facility.availability_label}</StatusBadge>
        </p>
        <dl className="row">
          <dt className="col-sm-3">Facility code</dt><dd className="col-sm-9">{facility.code}</dd>
          <dt className="col-sm-3">Category</dt><dd className="col-sm-9">{facility.category}</dd>
          <dt className="col-sm-3">Condition</dt><dd className="col-sm-9">{facility.condition || "Not recorded"}</dd>
          <dt className="col-sm-3">Verified</dt><dd className="col-sm-9">{facility.verified ? "Yes" : "No"}</dd>
          <dt className="col-sm-3">Last updated</dt><dd className="col-sm-9">{formatDateTime(facility.last_updated_at)}</dd>
        </dl>
      </section>

      {user?.admin && (
        <section className="content-card mt-4" aria-labelledby="status-update">
          <h2 id="status-update">Update availability</h2>
          <form onSubmit={update}>
            <div className="row g-3">
              <div className="col-md-6">
                <label className="form-label" htmlFor="availability">New status</label>
                <select
                  id="availability"
                  className="form-select"
                  value={status}
                  onChange={(event) => setStatus(event.target.value)}
                >
                  {STATUSES.map((value) => (
                    <option key={value} value={value}>{value.replaceAll("_", " ")}</option>
                  ))}
                </select>
              </div>
              <div className="col-md-6">
                <label className="form-label" htmlFor="reason">Reason for change</label>
                <input
                  id="reason"
                  className="form-control"
                  value={reason}
                  onChange={(event) => setReason(event.target.value)}
                  required={status !== facility.availability && status !== "not_verified"}
                />
              </div>
              <div className="col-12">
                <div className="form-check">
                  <input
                    id="verify"
                    className="form-check-input"
                    type="checkbox"
                    checked={verify}
                    onChange={(event) => setVerify(event.target.checked)}
                  />
                  <label className="form-check-label" htmlFor="verify">
                    Mark as verified after an on-site inspection
                  </label>
                </div>
              </div>
              <div className="col-12">
                <button className="btn btn-primary" type="submit" disabled={saving}>
                  {saving ? "Saving..." : "Save status"}
                </button>
              </div>
            </div>
          </form>
        </section>
      )}

      <section className="content-card mt-4" aria-labelledby="status-history">
        <h2 id="status-history">Status history</h2>
        {facility.history?.length ? (
          <ol className="timeline">
            {facility.history.map((item) => (
              <li key={item.id}>
                <strong>{item.previous_status || "Registered"} → {item.new_status}</strong>
                <div className="text-muted">
                  {formatDateTime(item.created_at)} by {item.changed_by}
                </div>
                {item.reason && <p className="mb-0">{item.reason}</p>}
              </li>
            ))}
          </ol>
        ) : (
          <p className="text-muted">No status changes recorded.</p>
        )}
      </section>
    </div>
  );
}
