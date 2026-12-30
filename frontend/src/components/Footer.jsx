import { Link } from "react-router-dom";

export default function Footer() {
  return (
    <footer className="site-footer">
      <div className="container">
        <div className="footer-grid">
          <div>
            <p className="footer-brand">AccessCheck</p>
            <p className="footer-copy">
              A community-supported accessibility assessment system for public places.
              Accessibility scores are published only from administrator-verified reports.
            </p>
          </div>
          <div>
            <h2 className="footer-heading">Explore</h2>
            <ul className="footer-links">
              <li>
                <Link to="/search">Search places</Link>
              </li>
              <li>
                <Link to="/map">Interactive map</Link>
              </li>
              <li>
                <Link to="/reports/new">Submit a report</Link>
              </li>
            </ul>
          </div>
          <div>
            <h2 className="footer-heading">Account</h2>
            <ul className="footer-links">
              <li>
                <Link to="/register">Create account</Link>
              </li>
              <li>
                <Link to="/login">Log in</Link>
              </li>
              <li>
                <Link to="/dashboard">Your dashboard</Link>
              </li>
            </ul>
          </div>
        </div>
        <div className="footer-bottom">
          <p>
            &copy; {new Date().getFullYear()} AccessCheck. Built with React, Flask and
            OpenStreetMap.
          </p>
          <p className="footer-note">
            AI image analysis is an assistive prototype only. Every accessibility fact
            requires human verification before publication.
          </p>
        </div>
      </div>
    </footer>
  );
}
