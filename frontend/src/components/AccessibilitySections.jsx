import { useState } from "react";
import { Link } from "react-router-dom";
import { api, formatDateTime, statusLabel } from "../api";
import { useAuth } from "../auth";
import { EmptyState, ErrorAlert, StatusBadge } from "./UI";

function Field({ label, value }) {
  return (
    <div className="safety-field">
      <dt>{label}</dt>
      <dd>{value ?? "Not recorded"}</dd>
    </div>
  );
}

export function BreakdownPanel({ breakdown, showFlags = true }) {
  if (!breakdown) {
    return (
      <p className="text-muted mb-0">
        No category breakdown has been calculated yet. Verify facilities to generate one.
      </p>
    );
  }
  const rows = [
    ["Mobility", breakdown.mobility_score],
    ["Visual", breakdown.visual_score],
    ["Hearing", breakdown.hearing_score],
    ["Emergency safety", breakdown.emergency_score],
  ];
  return (
    <div className="breakdown-panel">
      <p className="mb-2">
        <span className="classification-pill">{breakdown.classification || "Unverified"}</span>
      </p>
      <ul className="subscore-list">
        {rows.map(([label, value]) => (
          <li key={label}>
            <div className="subscore-head">
              <span>{label} accessibility</span>
              <strong>{value === null || value === undefined ? "Not verified" : `${value}/100`}</strong>
            </div>
            <div className="subscore-meter" aria-hidden="true">
              <span style={{ width: `${value ?? 0}%` }} />
            </div>
          </li>
        ))}
      </ul>
      {showFlags && breakdown.critical_flags?.length > 0 && (
        <div className="critical-box" role="alert">
          <strong>Critical accessibility gaps</strong>
          <ul>
            {breakdown.critical_flags.map((flag) => (
              <li key={flag}>{flag}</li>
            ))}
          </ul>
        </div>
      )}
      <p className="small text-muted mb-0">Breakdown calculated {formatDateTime(breakdown.computed_at)}.</p>
    </div>
  );
}

export function LiftPanel({ lift }) {
  if (!lift) {
    return (
      <EmptyState title="No lift information recorded">
        Staff have not surveyed lift access for this place. Ask on site before relying on a lift.
      </EmptyState>
    );
  }
  return (
    <div className={lift.warning ? "lift-panel has-warning" : "lift-panel"}>
      {lift.warning && (
        <div className="alert alert-warning" role="alert">
          <strong>Lift warning.</strong> {lift.warning}
        </div>
      )}
      <dl className="safety-fields">
        <Field label="Lift available" value={lift.available ? "Yes" : "No"} />
        <Field label="Number of lifts" value={lift.lift_count} />
        <Field label="Wheelchair accessible" value={lift.wheelchair_accessible ? "Yes" : "No"} />
        <Field label="Working status" value={<StatusBadge status={lift.status} />} />
        <Field label="Braille buttons" value={lift.braille_buttons ? "Yes" : "No"} />
        <Field label="Audio announcements" value={lift.audio_announcements ? "Yes" : "No"} />
        <Field label="Visual floor indicators" value={lift.visual_indicators ? "Yes" : "No"} />
        <Field label="Emergency alarm inside lift" value={lift.emergency_alarm ? "Yes" : "No"} />
        <Field label="Dimensions" value={lift.dimensions} />
        <Field label="Capacity" value={lift.capacity_kg ? `${lift.capacity_kg} kg` : null} />
        <Field label="Location in building" value={lift.location} />
        <Field label="Alternative accessible route" value={lift.alternative_route} />
      </dl>
      <p className="small text-muted mb-0">
        Last updated {formatDateTime(lift.updated_at)}. Status changes are recorded by administrators.
      </p>
    </div>
  );
}

const EMERGENCY_FLAGS = [
  ["accessible_exits", "Wheelchair-accessible emergency exits"],
  ["evacuation_routes_wheelchair", "Wheelchair-friendly evacuation routes"],
  ["emergency_ramps", "Emergency ramps"],
  ["stair_evacuation_support", "Stair evacuation support equipment"],
  ["visual_fire_alarms", "Visual fire alarms"],
  ["audio_fire_alarms", "Audio fire alarms"],
  ["emergency_call_buttons", "Emergency assistance buttons"],
  ["first_aid", "First-aid facilities"],
  ["assistance_staff", "Emergency assistance staff"],
  ["evac_assistance_elderly", "Evacuation help for older visitors"],
  ["nearby_medical", "Nearby medical support"],
];

export function EmergencyPanel({ emergency, contacts = [] }) {
  if (!emergency) {
    return (
      <div className="emergency-panel">
        <div className="alert alert-warning" role="alert">
          Emergency accessibility has not been surveyed for this place. Do not assume an accessible
          evacuation route exists.
        </div>
        <p className="mb-0">
          If you use a wheelchair, never treat an ordinary stairway as an evacuation route. Ask
          staff for a verified step-free exit.
        </p>
      </div>
    );
  }
  return (
    <div className="emergency-panel">
      <div className="emergency-instruction" role="note">
        <strong>Emergency guidance:</strong> Use only a recorded step-free evacuation route if you
        use a wheelchair or mobility aid. Ordinary stairs are not a wheelchair evacuation route.
        Ask trained staff for assistance if a route is blocked.
      </div>
      {emergency.critical_warnings?.length > 0 && (
        <div className="critical-box critical-box-light" role="alert">
          <strong>Critical emergency gaps</strong>
          <ul>
            {emergency.critical_warnings.map((warning) => (
              <li key={warning}>{warning}</li>
            ))}
          </ul>
        </div>
      )}
      <ul className="emergency-flag-list">
        {EMERGENCY_FLAGS.map(([key, label]) => (
          <li key={key} className={emergency[key] ? "flag-yes" : "flag-no"}>
            <span aria-hidden="true">{emergency[key] ? "✓" : "✕"}</span>
            <span>{label}</span>
            <span className="visually-hidden">
              {emergency[key] ? "recorded" : "not recorded"}
            </span>
          </li>
        ))}
      </ul>
      <dl className="safety-fields">
        <Field label="Assembly point" value={emergency.assembly_point} />
        <Field label="Emergency notes" value={emergency.notes} />
      </dl>
      {contacts.length > 0 ? (
        <>
          <h3 className="h6 text-uppercase">Emergency contacts</h3>
          <ul className="contact-list">
            {contacts.map((contact) => (
              <li key={contact.id}>
                <strong>{contact.name}</strong>
                {contact.role && <span> - {contact.role}</span>}
                <a className="contact-phone" href={`tel:${contact.phone}`}>
                  {contact.phone}
                </a>
                {contact.is_primary && <span className="badge text-bg-light ms-2">Primary</span>}
              </li>
            ))}
          </ul>
        </>
      ) : (
        <p className="mb-0">No emergency contacts have been published for this place.</p>
      )}
      <p className="small mb-0 mt-2">
        Last updated {formatDateTime(emergency.updated_at)}.
      </p>
    </div>
  );
}

export function FacilityStatusPanel({ statuses = [] }) {
  if (statuses.length === 0) {
    return (
      <EmptyState title="No live facility status updates">
        Facility status will appear here when an administrator records a lift, ramp, restroom,
        exit, parking or pathway update.
      </EmptyState>
    );
  }
  return (
    <div className="table-responsive">
      <table className="table align-middle">
        <caption className="visually-hidden">Current facility status and last update time</caption>
        <thead>
          <tr>
            <th scope="col">Facility</th>
            <th scope="col">Status</th>
            <th scope="col">Last updated</th>
            <th scope="col">Notes</th>
          </tr>
        </thead>
        <tbody>
          {statuses.map((row) => (
            <tr key={row.id}>
              <th scope="row">{row.label || statusLabel(row.facility_type)}</th>
              <td>
                <StatusBadge status={row.status} />
                {row.temporary && <span className="badge text-bg-warning ms-2">Temporary</span>}
              </td>
              <td>{formatDateTime(row.updated_at)}</td>
              <td className="small">{row.notes || "-"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function RoutesPanel({ routes = [] }) {
  if (routes.length === 0) {
    return (
      <EmptyState title="No accessible routes recorded">
        Step-free routes are added by administrators after an on-site check.
      </EmptyState>
    );
  }
  return (
    <div className="route-list">
      <p className="small text-muted">
        Routes are recorded from staff surveys. A route marked unverified or blocked is not a
        confirmed safe route.
      </p>
      <ul>
        {routes.map((route) => (
          <li key={route.id} className={route.blocked ? "route-blocked" : ""}>
            <div className="route-head">
              <strong>{route.name}</strong>
              <span className="route-tags">
                <span className={`badge ${route.step_free ? "text-bg-success" : "text-bg-danger"}`}>
                  {route.step_free ? "Step-free" : "Not step-free"}
                </span>
                {route.blocked && <span className="badge text-bg-danger">Blocked</span>}
              </span>
            </div>
            <p className="mb-1">
              {route.from_location} <span aria-hidden="true">→</span> {route.to_location}
            </p>
            {route.notes && <p className="small text-muted mb-0">{route.notes}</p>}
            <p className="small text-muted mb-0">Updated {formatDateTime(route.updated_at)}</p>
          </li>
        ))}
      </ul>
    </div>
  );
}

const FEEDBACK_CATEGORIES = [
  ["broken_lift", "Broken or unsafe lift"],
  ["blocked_ramp", "Blocked ramp or pathway"],
  ["inaccessible_exit", "Inaccessible emergency exit"],
  ["incorrect_information", "Incorrect information"],
  ["suggestion", "Suggestion"],
  ["other", "Other"],
];

export function FeedbackForm({ placeId }) {
  const { user } = useAuth();
  const [form, setForm] = useState({ category: "suggestion", comment: "" });
  const [photo, setPhoto] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null);

  if (!user) {
    return (
      <p className="mb-0">
        <Link to="/login">Log in</Link> to send feedback about a broken facility.
      </p>
    );
  }

  const submit = async (event) => {
    event.preventDefault();
    setError(null);
    setNotice(null);
    if (form.comment.trim().length < 5) {
      setError("Describe the issue in at least 5 characters.");
      return;
    }
    setBusy(true);
    try {
      const data = new FormData();
      data.append("category", form.category);
      data.append("comment", form.comment.trim());
      if (photo) data.append("photo", photo);
      await api(`/api/places/${placeId}/feedback`, { method: "POST", form: data });
      setForm({ category: "suggestion", comment: "" });
      setPhoto(null);
      setNotice("Thank you. Your feedback is pending administrator verification.");
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  };

  return (
    <form onSubmit={submit} noValidate>
      <ErrorAlert error={error} />
      {notice && (
        <p className="alert alert-success" role="status">
          {notice}
        </p>
      )}
      <div className="row g-3">
        <div className="col-sm-5">
          <label htmlFor="feedback-category" className="form-label">
            Issue type
          </label>
          <select
            id="feedback-category"
            className="form-select"
            value={form.category}
            onChange={(event) =>
              setForm((current) => ({ ...current, category: event.target.value }))
            }
          >
            {FEEDBACK_CATEGORIES.map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
        </div>
        <div className="col-sm-7">
          <label htmlFor="feedback-photo" className="form-label">
            Photo (optional, max 5 MB)
          </label>
          <input
            id="feedback-photo"
            type="file"
            className="form-control"
            accept="image/jpeg,image/png,image/webp"
            onChange={(event) => setPhoto(event.target.files?.[0] || null)}
          />
        </div>
        <div className="col-12">
          <label htmlFor="feedback-comment" className="form-label">
            What is wrong or needs improvement?
          </label>
          <textarea
            id="feedback-comment"
            className="form-control"
            rows="3"
            required
            value={form.comment}
            onChange={(event) =>
              setForm((current) => ({ ...current, comment: event.target.value }))
            }
            placeholder="For example: the lift on level 2 has been out of service since Monday."
          />
        </div>
      </div>
      <button type="submit" className="btn btn-primary mt-3" disabled={busy}>
        {busy ? "Sending feedback..." : "Send feedback"}
      </button>
    </form>
  );
}
