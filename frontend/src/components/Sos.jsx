import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, formatDateTime, statusLabel } from "../api";
import { useAuth } from "../auth";
import { ErrorAlert, StatusBadge } from "./UI";

const TYPES = [
  ["medical", "Medical emergency"],
  ["mobility", "Mobility or wheelchair assistance"],
  ["fire", "Fire or smoke"],
  ["evacuation", "Building evacuation"],
  ["other", "Other assistance"],
];

export function SosDialog({ open, onClose, place = null }) {
  const { user } = useAuth();
  const [places, setPlaces] = useState([]);
  const [placeId, setPlaceId] = useState(place ? String(place.id) : "");
  const [form, setForm] = useState({
    emergency_type: "mobility",
    message: "",
    contact_number: "",
    location_note: "",
  });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const [result, setResult] = useState(null);

  useEffect(() => {
    if (!open) return undefined;
    setError(null);
    setResult(null);
    setPlaceId(place ? String(place.id) : "");
    if (!place && user) {
      api("/api/places?per_page=50", { auth: false })
        .then((data) => setPlaces(data.places))
        .catch(() => setPlaces([]));
    }
    const onKeyDown = (event) => {
      if (event.key === "Escape") onClose();
    };
    document.addEventListener("keydown", onKeyDown);
    return () => document.removeEventListener("keydown", onKeyDown);
  }, [open, place, user, onClose]);

  if (!open) return null;

  const selected = place || places.find((item) => String(item.id) === String(placeId));

  const submit = async (event) => {
    event.preventDefault();
    setError(null);
    if (!placeId) {
      setError("Select the public place where you need help.");
      return;
    }
    setBusy(true);
    try {
      const data = await api("/api/sos", {
        method: "POST",
        body: {
          place_id: Number(placeId),
          emergency_type: form.emergency_type,
          message: form.message.trim(),
          contact_number: form.contact_number.trim(),
          location_note: form.location_note.trim(),
        },
      });
      setResult(data);
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="sos-backdrop" role="presentation" onMouseDown={onClose}>
      <div
        className="sos-dialog"
        role="dialog"
        aria-modal="true"
        aria-labelledby="sos-title"
        onMouseDown={(event) => event.stopPropagation()}
      >
        <div className="sos-dialog-head">
          <div>
            <p className="eyebrow mb-1">Emergency assistance</p>
            <h2 id="sos-title">Request SOS help</h2>
          </div>
          <button type="button" className="btn btn-sm btn-outline-secondary" onClick={onClose}>
            Close
          </button>
        </div>

        <p className="sos-disclaimer" role="note">
          This sends an assistance request to AccessCheck staff only. It does not contact police,
          ambulance or fire services. If there is immediate danger, call your local emergency
          number now.
        </p>

        {!user ? (
          <div className="alert alert-warning" role="alert">
            <p className="mb-2">Log in so staff can identify and follow up your emergency request.</p>
            <Link to="/login" className="btn btn-primary">
              Log in to use SOS
            </Link>
          </div>
        ) : result ? (
          <div className="sos-result" role="status" aria-live="assertive">
            <h3>
              Request #{result.sos_request.id} recorded{" "}
              <StatusBadge status={result.sos_request.status} />
            </h3>
            <p className="mb-2">
              {result.duplicate
                ? "You already have an open SOS request at this place. Staff can see it."
                : "Your request is now in the staff queue."}
            </p>
            {result.emergency_contacts.length > 0 && (
              <div className="mb-3">
                <h4 className="h6">Emergency contacts</h4>
                <ul className="contact-list">
                  {result.emergency_contacts.map((contact) => (
                    <li key={contact.id}>
                      <strong>{contact.name}</strong>
                      {contact.role && <span className="text-muted"> - {contact.role}</span>}
                      <a className="contact-phone" href={`tel:${contact.phone}`}>
                        {contact.phone}
                      </a>
                    </li>
                  ))}
                </ul>
              </div>
            )}
            <p className="small mb-2">{result.notification.message}</p>
            <p className="small text-muted">
              Generated {formatDateTime(result.sos_request.created_at)}. External emergency
              services contacted: No.
            </p>
            <button type="button" className="btn btn-primary" onClick={onClose}>
              Done
            </button>
          </div>
        ) : (
          <form onSubmit={submit} noValidate>
            <ErrorAlert error={error} />
            {place ? (
              <p className="mb-3">
                <span className="text-muted small d-block">Public place</span>
                <strong>{place.name}</strong>
              </p>
            ) : (
              <div className="mb-3">
                <label htmlFor="sos-place" className="form-label">
                  Where are you?
                </label>
                <select
                  id="sos-place"
                  className="form-select"
                  value={placeId}
                  onChange={(event) => setPlaceId(event.target.value)}
                  required
                >
                  <option value="">Select a public place</option>
                  {places.map((item) => (
                    <option key={item.id} value={item.id}>
                      {item.name} - {item.city}
                    </option>
                  ))}
                </select>
              </div>
            )}

            <div className="row g-3">
              <div className="col-sm-6">
                <label htmlFor="sos-type" className="form-label">
                  Emergency type
                </label>
                <select
                  id="sos-type"
                  className="form-select"
                  value={form.emergency_type}
                  onChange={(event) =>
                    setForm((current) => ({ ...current, emergency_type: event.target.value }))
                  }
                >
                  {TYPES.map(([value, label]) => (
                    <option key={value} value={value}>
                      {label}
                    </option>
                  ))}
                </select>
              </div>
              <div className="col-sm-6">
                <label htmlFor="sos-contact" className="form-label">
                  Contact number (optional)
                </label>
                <input
                  id="sos-contact"
                  className="form-control"
                  value={form.contact_number}
                  onChange={(event) =>
                    setForm((current) => ({ ...current, contact_number: event.target.value }))
                  }
                  inputMode="tel"
                />
              </div>
              <div className="col-12">
                <label htmlFor="sos-location" className="form-label">
                  Exact location inside or near the place
                </label>
                <input
                  id="sos-location"
                  className="form-control"
                  value={form.location_note}
                  onChange={(event) =>
                    setForm((current) => ({ ...current, location_note: event.target.value }))
                  }
                  placeholder="For example: near the main lift on level 2"
                />
              </div>
              <div className="col-12">
                <label htmlFor="sos-message" className="form-label">
                  What help do you need?
                </label>
                <textarea
                  id="sos-message"
                  className="form-control"
                  rows="3"
                  value={form.message}
                  onChange={(event) =>
                    setForm((current) => ({ ...current, message: event.target.value }))
                  }
                  placeholder="Describe the emergency and any assistance you need."
                />
              </div>
            </div>

            {selected?.emergency_contacts?.length > 0 && (
              <div className="mt-3">
                <h4 className="h6">Place emergency contacts</h4>
                <ul className="contact-list">
                  {selected.emergency_contacts.map((contact) => (
                    <li key={contact.id}>
                      <strong>{contact.name}</strong>
                      <a className="contact-phone" href={`tel:${contact.phone}`}>
                        {contact.phone}
                      </a>
                    </li>
                  ))}
                </ul>
              </div>
            )}

            <div className="d-flex gap-2 mt-3">
              <button type="submit" className="btn btn-danger" disabled={busy}>
                {busy ? "Sending request..." : "Send SOS request"}
              </button>
              <button type="button" className="btn btn-outline-secondary" onClick={onClose}>
                Cancel
              </button>
            </div>
            <p className="small text-muted mt-2 mb-0">
              Requests are visible to administrators and recorded with status{" "}
              {statusLabel("pending")}, {statusLabel("accepted")},{" "}
              {statusLabel("assistance_provided")} or {statusLabel("resolved")}.
            </p>
          </form>
        )}
      </div>
    </div>
  );
}

export function SosLauncher() {
  const [open, setOpen] = useState(false);
  return (
    <>
      <button
        type="button"
        className="sos-fab"
        onClick={() => setOpen(true)}
        aria-label="Open emergency SOS assistance"
      >
        <span className="sos-fab-mark" aria-hidden="true">
          !
        </span>
        <span>SOS</span>
      </button>
      <SosDialog open={open} onClose={() => setOpen(false)} />
    </>
  );
}
