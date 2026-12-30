const API_BASE = import.meta.env.VITE_API_BASE || "";
const TOKEN_KEY = "accesscheck_token";

export function getToken() {
  return localStorage.getItem(TOKEN_KEY);
}

export function setToken(token) {
  if (token) {
    localStorage.setItem(TOKEN_KEY, token);
  } else {
    localStorage.removeItem(TOKEN_KEY);
  }
}

export function assetUrl(path) {
  if (!path) return "";
  return `${API_BASE}${path}`;
}

export async function api(path, { method = "GET", body, form, auth = true } = {}) {
  const headers = {};
  const token = getToken();
  if (auth && token) {
    headers.Authorization = `Bearer ${token}`;
  }

  let payload;
  if (form) {
    payload = form;
  } else if (body !== undefined) {
    headers["Content-Type"] = "application/json";
    payload = JSON.stringify(body);
  }

  const response = await fetch(`${API_BASE}${path}`, {
    method,
    headers,
    body: payload,
  });

  if (response.status === 401 && auth) {
    window.dispatchEvent(new Event("accesscheck:unauthorized"));
  }

  if (response.status === 204) {
    return null;
  }

  const text = await response.text();
  let data = null;
  if (text) {
    try {
      data = JSON.parse(text);
    } catch {
      data = { error: text };
    }
  }

  if (!response.ok) {
    const error = new Error(data?.error || `Request failed with status ${response.status}.`);
    error.status = response.status;
    error.data = data;
    throw error;
  }
  return data;
}

export function formatDate(value) {
  if (!value) return "Not available";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "Not available";
  return date.toLocaleDateString(undefined, {
    year: "numeric",
    month: "short",
    day: "numeric",
  });
}

export function formatDateTime(value) {
  if (!value) return "Not available";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "Not available";
  return date.toLocaleString(undefined, {
    year: "numeric",
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

const STATUS_LABELS = {
  pending: "Pending",
  approved: "Approved",
  rejected: "Rejected",
  accepted: "Accepted",
  assistance_provided: "Assistance provided",
  resolved: "Resolved",
  cancelled: "Cancelled",
  available: "Available",
  unavailable: "Unavailable",
  under_maintenance: "Under maintenance",
  out_of_service: "Out of service",
  blocked: "Blocked",
  unknown: "Not verified",
  working: "Working",
  present: "Present",
  absent: "Absent",
  verified: "Verified",
  open: "Open",
  closed: "Closed",
  scheduled: "Scheduled",
  in_progress: "In progress",
  completed: "Completed",
  pass: "Pass",
  fail: "Fail",
  not_applicable: "Not applicable",
  not_observed: "Not observed",
  not_verified: "Not verified",
  temporarily_closed: "Temporarily closed",
  medium: "Medium",
  high: "High",
  critical: "Critical",
  deferred: "Deferred",
  assigned: "Assigned",
  on_hold: "On hold",
};

export function statusLabel(status) {
  if (!status) return "Unknown";
  return (
    STATUS_LABELS[status] ||
    status
      .replace(/_/g, " ")
      .replace(/\b\w/g, (character) => character.toUpperCase())
  );
}
