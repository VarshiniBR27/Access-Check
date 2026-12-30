import { useState } from "react";
import { Link, Navigate, useNavigate } from "react-router-dom";
import { useAuth } from "../auth";
import { ErrorAlert, usePageTitle } from "../components/UI";

export default function Register() {
  usePageTitle("Create an account");
  const { user, register } = useAuth();
  const navigate = useNavigate();
  const [form, setForm] = useState({ name: "", email: "", password: "", confirm: "" });
  const [error, setError] = useState(null);
  const [submitting, setSubmitting] = useState(false);

  if (user) {
    return <Navigate to="/dashboard" replace />;
  }

  const update = (field) => (event) =>
    setForm((current) => ({ ...current, [field]: event.target.value }));

  const submit = async (event) => {
    event.preventDefault();
    setError(null);
    if (form.name.trim().length < 2) {
      setError("Enter your name using at least 2 characters.");
      return;
    }
    if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(form.email.trim())) {
      setError("Enter a valid email address.");
      return;
    }
    if (form.password.length < 8 || !/[A-Za-z]/.test(form.password) || !/\d/.test(form.password)) {
      setError("Use at least 8 characters with one letter and one number.");
      return;
    }
    if (form.password !== form.confirm) {
      setError("Passwords do not match.");
      return;
    }
    setSubmitting(true);
    try {
      await register(form.name.trim(), form.email.trim(), form.password);
      navigate("/dashboard", { replace: true });
    } catch (err) {
      setError(err);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="container auth-page">
      <div className="auth-card">
        <p className="eyebrow">Join the community</p>
        <h1>Create your AccessCheck account</h1>
        <p className="text-muted">
          Contribute verified accessibility information and keep track of the reports you submit.
        </p>
        <ErrorAlert error={error} />
        <form onSubmit={submit} noValidate>
          <div className="mb-3">
            <label htmlFor="register-name" className="form-label">
              Full name
            </label>
            <input
              id="register-name"
              className="form-control"
              autoComplete="name"
              required
              value={form.name}
              onChange={update("name")}
            />
          </div>
          <div className="mb-3">
            <label htmlFor="register-email" className="form-label">
              Email address
            </label>
            <input
              id="register-email"
              type="email"
              className="form-control"
              autoComplete="email"
              required
              value={form.email}
              onChange={update("email")}
            />
          </div>
          <div className="mb-3">
            <label htmlFor="register-password" className="form-label">
              Password
            </label>
            <input
              id="register-password"
              type="password"
              className="form-control"
              autoComplete="new-password"
              required
              value={form.password}
              onChange={update("password")}
              aria-describedby="password-help"
            />
            <div id="password-help" className="form-text">
              At least 8 characters with one letter and one number.
            </div>
          </div>
          <div className="mb-3">
            <label htmlFor="register-confirm" className="form-label">
              Confirm password
            </label>
            <input
              id="register-confirm"
              type="password"
              className="form-control"
              autoComplete="new-password"
              required
              value={form.confirm}
              onChange={update("confirm")}
            />
          </div>
          <button type="submit" className="btn btn-primary w-100" disabled={submitting}>
            {submitting ? "Creating account..." : "Create account"}
          </button>
        </form>
        <p className="auth-alt">
          Already registered? <Link to="/login">Log in</Link>
        </p>
      </div>
    </div>
  );
}
