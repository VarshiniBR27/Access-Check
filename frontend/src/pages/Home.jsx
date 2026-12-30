import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../api";
import { ErrorAlert, Spinner, usePageTitle } from "../components/UI";
import PlaceCard from "../components/PlaceCard";

export default function Home() {
  usePageTitle("Find accessible public places");
  const navigate = useNavigate();
  const [query, setQuery] = useState("");
  const [stats, setStats] = useState(null);
  const [categories, setCategories] = useState([]);
  const [places, setPlaces] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    let cancelled = false;
    async function load() {
      try {
        const [statsData, categoryData, placeData] = await Promise.all([
          api("/api/stats", { auth: false }),
          api("/api/categories", { auth: false }),
          api("/api/places?per_page=6&sort=score", { auth: false }),
        ]);
        if (cancelled) return;
        setStats(statsData);
        setCategories(categoryData.categories);
        setPlaces(placeData.places);
      } catch (err) {
        if (!cancelled) setError(err);
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    load();
    return () => {
      cancelled = true;
    };
  }, []);

  const submitSearch = (event) => {
    event.preventDefault();
    const params = new URLSearchParams();
    if (query.trim()) params.set("q", query.trim());
    navigate(`/search?${params.toString()}`);
  };

  return (
    <div>
      <section className="hero">
        <div className="container">
          <div className="row align-items-center g-5">
            <div className="col-lg-7">
              <p className="eyebrow hero-eyebrow">Smart public place accessibility</p>
              <h1>Find public places you can actually get into.</h1>
              <p className="hero-lead">
                AccessCheck combines community reports with administrator verification to score
                real accessibility facilities: ramps, lifts, restrooms, tactile paths and more. No
                guessed ratings, no unverified claims presented as facts.
              </p>
              <form className="hero-search" onSubmit={submitSearch} role="search">
                <label htmlFor="home-search" className="visually-hidden">
                  Search public places by name, address or city
                </label>
                <input
                  id="home-search"
                  type="search"
                  className="form-control form-control-lg"
                  placeholder="Search a hospital, station, mall, park or office"
                  value={query}
                  onChange={(event) => setQuery(event.target.value)}
                />
                <button type="submit" className="btn btn-primary btn-lg">
                  Search places
                </button>
              </form>
              <div className="hero-actions">
                <Link className="btn btn-outline-light" to="/map">
                  Open the accessibility map
                </Link>
                <Link className="btn btn-ghost-light" to="/reports/new">
                  Contribute a report
                </Link>
              </div>
            </div>
            <div className="col-lg-5">
              <div className="hero-panel" aria-label="How scoring works">
                <h2 className="panel-title">Score built from verified evidence</h2>
                <ul className="check-list">
                  <li>Community members submit facility reports with photo evidence.</li>
                  <li>Administrators verify each report before it counts.</li>
                  <li>
                    The score is the weighted share of verified facilities present, out of 100.
                  </li>
                  <li>Places without verified data show as Unverified, never as a guess.</li>
                </ul>
                <p className="panel-note">
                  AI image suggestions are shown as unverified hints and never change a score on
                  their own.
                </p>
              </div>
            </div>
          </div>
        </div>
      </section>

      {error && (
        <div className="container section-small">
          <ErrorAlert error={error} />
        </div>
      )}

      {loading ? (
        <div className="container section">
          <Spinner label="Loading accessibility data" />
        </div>
      ) : (
        <>
          {stats && (
            <section className="container stats-strip" aria-label="AccessCheck at a glance">
              <div>
                <span className="stat-value">{stats.approved_places}</span>
                <span className="stat-label">Published places</span>
              </div>
              <div>
                <span className="stat-value">{stats.verified_reports}</span>
                <span className="stat-label">Verified facility reports</span>
              </div>
              <div>
                <span className="stat-value">{stats.users}</span>
                <span className="stat-label">Community members</span>
              </div>
              <div>
                <span className="stat-value">{stats.reviews}</span>
                <span className="stat-label">Experience reviews</span>
              </div>
            </section>
          )}

          <section className="container section">
            <div className="section-heading">
              <div>
                <p className="eyebrow">Browse by category</p>
                <h2>Choose the kind of place you need</h2>
              </div>
              <Link to="/search" className="btn btn-outline-primary">
                See all places
              </Link>
            </div>
            <div className="category-grid">
              {categories.map((category) => (
                <Link
                  key={category.id}
                  to={`/search?category=${category.slug}`}
                  className="category-card"
                >
                  <span className="category-name">{category.name}</span>
                  <span className="category-count">
                    {category.place_count} published {category.place_count === 1 ? "place" : "places"}
                  </span>
                </Link>
              ))}
            </div>
          </section>

          <section className="section-muted">
            <div className="container section">
              <div className="section-heading">
                <div>
                  <p className="eyebrow">Published and verified</p>
                  <h2>Places with accessibility evidence</h2>
                </div>
                <Link to="/map" className="btn btn-outline-primary">
                  View on map
                </Link>
              </div>
              {places.length === 0 ? (
                <p className="text-muted">No published places yet. Check back soon.</p>
              ) : (
                <div className="row g-4">
                  {places.map((place) => (
                    <div className="col-md-6 col-lg-4" key={place.id}>
                      <PlaceCard place={place} />
                    </div>
                  ))}
                </div>
              )}
            </div>
          </section>

          <section className="container section">
            <div className="row g-4">
              <div className="col-lg-4">
                <div className="info-card">
                  <h2>1. Search</h2>
                  <p>Filter by name, city, category or accessibility rating and open the map.</p>
                </div>
              </div>
              <div className="col-lg-4">
                <div className="info-card">
                  <h2>2. Check the evidence</h2>
                  <p>
                    Every published facility is tied to a verified report. Unverified places are
                    clearly labelled instead of scored.
                  </p>
                </div>
              </div>
              <div className="col-lg-4">
                <div className="info-card">
                  <h2>3. Contribute</h2>
                  <p>
                    Report a missing ramp or a newly opened accessible restroom. Upload a photo and
                    an administrator will verify it.
                  </p>
                </div>
              </div>
            </div>

            <div className="ai-note mt-4">
              <div>
                <h2>AI is assistive, never authoritative</h2>
                <p>
                  Uploaded photos can be checked by an optional computer-vision prototype for
                  possible ramps, stairs or entrances. The output is low confidence, clearly
                  labelled and always queued for human verification.
                </p>
              </div>
              <Link to="/reports/new" className="btn btn-primary">
                Submit a report with a photo
              </Link>
            </div>
          </section>
        </>
      )}
    </div>
  );
}
