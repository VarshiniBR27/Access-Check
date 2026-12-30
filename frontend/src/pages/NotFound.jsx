import { Link } from "react-router-dom";
import { usePageTitle } from "../components/UI";

export default function NotFound() {
  usePageTitle("Page not found");
  return (
    <div className="container section">
      <div className="empty-state not-found">
        <p className="eyebrow">404</p>
        <h1>That page could not be found</h1>
        <p className="text-muted">
          The link may be outdated, or the place may not be published. Accessibility data is only
          shown for approved places.
        </p>
        <div className="d-flex gap-2 justify-content-center flex-wrap">
          <Link to="/" className="btn btn-primary">
            Go home
          </Link>
          <Link to="/search" className="btn btn-outline-primary">
            Search places
          </Link>
        </div>
      </div>
    </div>
  );
}
