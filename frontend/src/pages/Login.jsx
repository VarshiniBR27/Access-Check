import { useState } from "react";
import { Link, Navigate, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../auth";
import { ErrorAlert, usePageTitle } from "../components/UI";

export default function Login() {
  usePageTitle("Log in");
  const { user, login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState(null);
  const [submitting, setSubmitting] = useState(false);

  if (user) {
    return <Navigate to="/dashboard" replace />;
  }

  const submit = async (event) => {
    event.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const account = await login(email.trim(), password);
      const destination = location.state?.from?.pathname || (account.admin ? "/admin" : "/dashboard");
      navigate(destination, { replace: true });
    } catch (err) {
      setError(err);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="container auth-page">
      <div className="auth-card">
        <p className="eyebrow">Welcome back</p>
        <h1>Log in to AccessCheck</h1>
        <p className="text-muted">
          Track your reports, review places you have visited and help keep accessibility data
          accurate.
        </p>
        <ErrorAlert error={error} />
        <form onSubmit={submit} noValidate>
          <div className="mb-3">
            <label htmlFor="login-email" className="form-label">
              Email address
            </label>
            <input
              id="login-email"
              type="email"
              className="form-control"
              autoComplete="email"
              required
              value={email}
              onChange={(event) => setEmail(event.target.value)}
            />
          </div>
          <div className="mb-3">
            <label htmlFor="login-password" className="form-label">
              Password
            </label>
            <input
              id="login-password"
              type="password"
              className="form-control"
              autoComplete="current-password"
              required
              value={password}
              onChange={(event) => setPassword(event.target.value)}
            />
          </div>
          <button type="submit" className="btn btn-primary w-100" disabled={submitting}>
            {submitting ? "Logging in..." : "Log in"}
          </button>
        </form>
        <p className="auth-alt">
          New to AccessCheck? <Link to="/register">Create an account</Link>
        </p>
        <div className="demo-hint" aria-label="Demo credentials">
          <strong>Demo accounts</strong>
          <span>Administrator: admin@accesscheck.dev / Admin@12345</span>
          <span>Community user: demo@accesscheck.dev / Demo@12345</span>
        </div>
      </div>
    </div>
  );
}
