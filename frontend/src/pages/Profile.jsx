import { useState } from "react";
import { api, formatDate } from "../api";
import { useAuth } from "../auth";
import { ErrorAlert, usePageTitle } from "../components/UI";

export default function Profile() {
  usePageTitle("Your profile");
  const { user, refresh } = useAuth();
  const [profile, setProfile] = useState({ name: user.name, bio: user.bio || "" });
  const [profileError, setProfileError] = useState(null);
  const [profileNotice, setProfileNotice] = useState(null);
  const [savingProfile, setSavingProfile] = useState(false);

  const [passwords, setPasswords] = useState({
    current_password: "",
    new_password: "",
    confirm: "",
  });
  const [passwordError, setPasswordError] = useState(null);
  const [passwordNotice, setPasswordNotice] = useState(null);
  const [savingPassword, setSavingPassword] = useState(false);

  const saveProfile = async (event) => {
    event.preventDefault();
    setProfileError(null);
    setProfileNotice(null);
    if (profile.name.trim().length < 2) {
      setProfileError("Name must be at least 2 characters.");
      return;
    }
    setSavingProfile(true);
    try {
      await api("/api/auth/me", {
        method: "PATCH",
        body: { name: profile.name.trim(), bio: profile.bio.trim() },
      });
      await refresh();
      setProfileNotice("Profile updated.");
    } catch (err) {
      setProfileError(err);
    } finally {
      setSavingProfile(false);
    }
  };

  const savePassword = async (event) => {
    event.preventDefault();
    setPasswordError(null);
    setPasswordNotice(null);
    if (passwords.new_password.length < 8) {
      setPasswordError("New password must be at least 8 characters.");
      return;
    }
    if (
      !/[A-Za-z]/.test(passwords.new_password) ||
      !/\d/.test(passwords.new_password)
    ) {
      setPasswordError("New password must include a letter and a number.");
      return;
    }
    if (passwords.new_password !== passwords.confirm) {
      setPasswordError("New passwords do not match.");
      return;
    }
    setSavingPassword(true);
    try {
      await api("/api/auth/me", {
        method: "PATCH",
        body: {
          current_password: passwords.current_password,
          new_password: passwords.new_password,
        },
      });
      setPasswords({ current_password: "", new_password: "", confirm: "" });
      setPasswordNotice("Password changed.");
    } catch (err) {
      setPasswordError(err);
    } finally {
      setSavingPassword(false);
    }
  };

  return (
    <div className="container section">
      <div className="page-heading">
        <p className="eyebrow">Account</p>
        <h1>Your profile</h1>
        <p className="text-muted">
          Keep your account details up to date. Your email is used only for login.
        </p>
      </div>

      <div className="row g-4">
        <div className="col-lg-7">
          <div className="content-card">
            <h2>Profile details</h2>
            <ErrorAlert error={profileError} />
            {profileNotice && (
              <p className="alert alert-success" role="status">
                {profileNotice}
              </p>
            )}
            <form onSubmit={saveProfile}>
              <div className="mb-3">
                <label htmlFor="profile-email" className="form-label">
                  Email
                </label>
                <input id="profile-email" className="form-control" value={user.email} disabled />
              </div>
              <div className="mb-3">
                <label htmlFor="profile-name" className="form-label">
                  Full name
                </label>
                <input
                  id="profile-name"
                  className="form-control"
                  value={profile.name}
                  onChange={(event) =>
                    setProfile((current) => ({ ...current, name: event.target.value }))
                  }
                  required
                />
              </div>
              <div className="mb-3">
                <label htmlFor="profile-bio" className="form-label">
                  Short bio (optional)
                </label>
                <textarea
                  id="profile-bio"
                  className="form-control"
                  rows="3"
                  maxLength={300}
                  value={profile.bio}
                  onChange={(event) =>
                    setProfile((current) => ({ ...current, bio: event.target.value }))
                  }
                  placeholder="Example: Wheelchair user contributing accessibility evidence in Bengaluru."
                />
                <div className="form-text">{profile.bio.length} / 300 characters</div>
              </div>
              <button type="submit" className="btn btn-primary" disabled={savingProfile}>
                {savingProfile ? "Saving..." : "Save profile"}
              </button>
            </form>
          </div>

          <div className="content-card">
            <h2>Change password</h2>
            <ErrorAlert error={passwordError} />
            {passwordNotice && (
              <p className="alert alert-success" role="status">
                {passwordNotice}
              </p>
            )}
            <form onSubmit={savePassword}>
              <div className="mb-3">
                <label htmlFor="current-password" className="form-label">
                  Current password
                </label>
                <input
                  id="current-password"
                  type="password"
                  className="form-control"
                  autoComplete="current-password"
                  value={passwords.current_password}
                  onChange={(event) =>
                    setPasswords((current) => ({ ...current, current_password: event.target.value }))
                  }
                  required
                />
              </div>
              <div className="mb-3">
                <label htmlFor="new-password" className="form-label">
                  New password
                </label>
                <input
                  id="new-password"
                  type="password"
                  className="form-control"
                  autoComplete="new-password"
                  value={passwords.new_password}
                  onChange={(event) =>
                    setPasswords((current) => ({ ...current, new_password: event.target.value }))
                  }
                  required
                />
              </div>
              <div className="mb-3">
                <label htmlFor="confirm-password" className="form-label">
                  Confirm new password
                </label>
                <input
                  id="confirm-password"
                  type="password"
                  className="form-control"
                  autoComplete="new-password"
                  value={passwords.confirm}
                  onChange={(event) =>
                    setPasswords((current) => ({ ...current, confirm: event.target.value }))
                  }
                  required
                />
              </div>
              <button type="submit" className="btn btn-primary" disabled={savingPassword}>
                {savingPassword ? "Changing..." : "Change password"}
              </button>
            </form>
          </div>
        </div>

        <div className="col-lg-5">
          <div className="content-card">
            <h2>Account summary</h2>
            <dl className="meta-list">
              <div>
                <dt>Role</dt>
                <dd>{user.admin ? "Administrator" : "Community user"}</dd>
              </div>
              <div>
                <dt>Member since</dt>
                <dd>{formatDate(user.created_at)}</dd>
              </div>
              <div>
                <dt>Reports submitted</dt>
                <dd>{user.reports_count ?? 0}</dd>
              </div>
              <div>
                <dt>Reviews written</dt>
                <dd>{user.reviews_count ?? 0}</dd>
              </div>
              <div>
                <dt>Places suggested</dt>
                <dd>{user.suggested_places_count ?? 0}</dd>
              </div>
            </dl>
          </div>
          <div className="content-card">
            <h2>Accessibility commitment</h2>
            <p className="text-muted mb-0">
              Your contributions are attributed to your display name on reviews. Reports show your
              name only to administrators. Photos you upload with reports may be shown publicly as
              evidence after verification.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
