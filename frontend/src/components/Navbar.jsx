import { useEffect, useState } from "react";
import { Link, NavLink, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../auth";

const NAV_LINKS = [
  { to: "/search", label: "Explore places" },
  { to: "/map", label: "Map" },
  { to: "/facilities", label: "Facilities" },
  { to: "/inspections", label: "Inspections" },
  { to: "/maintenance", label: "Maintenance" },
  { to: "/reports/new", label: "Submit report" },
];

const STAFF_NAV_LINKS = [
  { to: "/emergency", label: "Emergency" },
];

function navClass({ isActive }) {
  return `nav-link${isActive ? " active" : ""}`;
}

export default function Navbar() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [open, setOpen] = useState(false);

  useEffect(() => {
    setOpen(false);
  }, [location.pathname]);

  const handleLogout = () => {
    logout();
    navigate("/");
  };

  return (
    <header className="site-header">
      <div className="container">
        <nav className="navbar" aria-label="Main navigation">
          <Link to="/" className="brand" aria-label="AccessCheck home">
            <span className="brand-mark" aria-hidden="true">
              AC
            </span>
            <span className="brand-text">
              <span className="brand-name">AccessCheck</span>
              <span className="brand-tagline">Accessibility, verified.</span>
            </span>
          </Link>

          <button
            type="button"
            className="nav-toggle"
            aria-expanded={open}
            aria-controls="primary-navigation"
            onClick={() => setOpen((value) => !value)}
          >
            <span className="visually-hidden">Toggle navigation menu</span>
            <span className="nav-toggle-bar" aria-hidden="true" />
            <span className="nav-toggle-bar" aria-hidden="true" />
            <span className="nav-toggle-bar" aria-hidden="true" />
          </button>

          <div id="primary-navigation" className={`nav-links ${open ? "open" : ""}`}>
            <div className="nav-main">
              {NAV_LINKS.map((link) => (
                <NavLink key={link.to} to={link.to} className={navClass}>
                  {link.label}
                </NavLink>
              ))}
              {user && (
                <>
                  <NavLink to="/dashboard" className={navClass}>
                    Dashboard
                  </NavLink>
                  {STAFF_NAV_LINKS.map((link) => (
                    <NavLink key={link.to} to={link.to} className={navClass}>
                      {link.label}
                    </NavLink>
                  ))}
                </>
              )}
              {user?.admin && (
                <NavLink to="/admin" className={navClass}>
                  Admin
                </NavLink>
              )}
            </div>
            <div className="nav-auth">
              {user ? (
                <>
                  <NavLink to="/profile" className={({ isActive }) => `nav-link nav-user${isActive ? " active" : ""}`}>
                    {user.name}
                  </NavLink>
                  <button type="button" className="btn btn-sm btn-outline-light" onClick={handleLogout}>
                    Log out
                  </button>
                </>
              ) : (
                <>
                  <NavLink to="/login" className="nav-link">
                    Log in
                  </NavLink>
                  <Link to="/register" className="btn btn-sm btn-light">
                    Create account
                  </Link>
                </>
              )}
            </div>
          </div>
        </nav>
      </div>
    </header>
  );
}
