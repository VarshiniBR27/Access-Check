import { useEffect } from "react";
import { statusLabel } from "../api";

export function usePageTitle(title) {
  useEffect(() => {
    document.title = title ? `${title} | AccessCheck` : "AccessCheck - Smart Public Place Accessibility";
    return () => {
      document.title = "AccessCheck - Smart Public Place Accessibility";
    };
  }, [title]);
}

export function Spinner({ label = "Loading" }) {
  return (
    <div className="state-box" role="status" aria-live="polite">
      <span className="spinner-border text-primary" aria-hidden="true" />
      <span>{label}</span>
    </div>
  );
}

export function LoadingScreen({ label = "Loading AccessCheck" }) {
  return (
    <div className="loading-screen">
      <Spinner label={label} />
    </div>
  );
}

export function ErrorAlert({ error, onRetry }) {
  if (!error) return null;
  const details = error?.data?.details;
  return (
    <div className="alert alert-danger" role="alert">
      <div className="fw-semibold">{typeof error === "string" ? error : error.message}</div>
      {details && typeof details === "object" && (
        <ul className="mb-0 mt-2">
          {Object.entries(details).map(([field, message]) => (
            <li key={field}>
              {field}: {String(message)}
            </li>
          ))}
        </ul>
      )}
      {onRetry && (
        <button type="button" className="btn btn-sm btn-outline-danger mt-3" onClick={onRetry}>
          Try again
        </button>
      )}
    </div>
  );
}

export function EmptyState({ title, children }) {
  return (
    <div className="empty-state">
      <h3>{title}</h3>
      {children && <p className="text-muted mb-0">{children}</p>}
    </div>
  );
}

const STATUS_CLASS = {
  approved: "status-approved",
  pending: "status-pending",
  rejected: "status-rejected",
  present: "status-approved",
  absent: "status-rejected",
  unknown: "status-unknown",
  available: "status-approved",
  working: "status-approved",
  verified: "status-approved",
  resolved: "status-approved",
  assistance_provided: "status-pending",
  accepted: "status-pending",
  under_maintenance: "status-pending",
  unavailable: "status-rejected",
  blocked: "status-rejected",
  out_of_service: "status-rejected",
  not_available: "status-rejected",
  not_verified: "status-unknown",
  temporarily_closed: "status-info",
  scheduled: "status-pending",
  in_progress: "status-pending",
  completed: "status-approved",
  pass: "status-approved",
  fail: "status-rejected",
  not_applicable: "status-unknown",
  not_observed: "status-unknown",
  open: "status-rejected",
  deferred: "status-info",
  assigned: "status-pending",
  on_hold: "status-info",
  high: "status-pending",
  critical: "status-rejected",
  cancelled: "status-unknown",
};

export function StatusBadge({ status, children }) {
  return (
    <span className={`status-badge ${STATUS_CLASS[status] || "status-unknown"}`}>
      {children || statusLabel(status)}
    </span>
  );
}

export function DemoBadge() {
  return (
    <span className="demo-badge" title="Sample seed record for demonstration">
      Demo data
    </span>
  );
}
