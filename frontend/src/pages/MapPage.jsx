import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api } from "../api";
import MapView, { MapLegend } from "../components/MapView";
import ScoreBadge from "../components/ScoreBadge";
import { ErrorAlert, Spinner, usePageTitle } from "../components/UI";

export default function MapPage() {
  usePageTitle("Accessibility map");
  const [searchParams, setSearchParams] = useSearchParams();
  const category = searchParams.get("category") || "";
  const [categories, setCategories] = useState([]);
  const [places, setPlaces] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [locationMessage, setLocationMessage] = useState(null);
  const [locating, setLocating] = useState(false);

  useEffect(() => {
    api("/api/categories", { auth: false })
      .then((data) => setCategories(data.categories))
      .catch(() => setCategories([]));
  }, []);

  const loadPlaces = (categorySlug = category) => {
    setLoading(true);
    setError(null);
    const query = categorySlug ? `?category=${encodeURIComponent(categorySlug)}` : "";
    api(`/api/map/places${query}`, { auth: false })
      .then((data) => setPlaces(data.places))
      .catch(setError)
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    setLocationMessage(null);
    loadPlaces(category);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [category]);

  const changeCategory = (value) => {
    const next = new URLSearchParams(searchParams);
    if (value) next.set("category", value);
    else next.delete("category");
    setSearchParams(next);
  };

  const findNearby = () => {
    if (!navigator.geolocation) {
      setLocationMessage("Geolocation is not supported by this browser.");
      return;
    }
    setLocating(true);
    setLocationMessage(null);
    navigator.geolocation.getCurrentPosition(
      async (position) => {
        try {
          const { latitude, longitude } = position.coords;
          const data = await api(
            `/api/places?lat=${latitude}&lng=${longitude}&radius_km=10&per_page=60`,
            { auth: false }
          );
          setPlaces(data.places);
          setLocationMessage(
            `${data.places.length} accessible place${data.places.length === 1 ? "" : "s"} found within 10 km.`
          );
        } catch (err) {
          setLocationMessage(err.message);
        } finally {
          setLocating(false);
        }
      },
      () => {
        setLocationMessage("Location permission was denied. You can still browse the map.");
        setLocating(false);
      },
      { timeout: 10000 }
    );
  };

  return (
    <div className="container section">
      <div className="page-heading">
        <p className="eyebrow">OpenStreetMap</p>
        <h1>Accessibility map</h1>
        <p className="text-muted">
          Markers are colour-coded by verified accessibility rating. Select a marker to open the
          place.
        </p>
      </div>

      <div className="map-toolbar">
        <div>
          <label htmlFor="map-category" className="form-label">
            Category
          </label>
          <select
            id="map-category"
            className="form-select"
            value={category}
            onChange={(event) => changeCategory(event.target.value)}
          >
            <option value="">All categories</option>
            {categories.map((item) => (
              <option key={item.id} value={item.slug}>
                {item.name}
              </option>
            ))}
          </select>
        </div>
        <button type="button" className="btn btn-primary" onClick={findNearby} disabled={locating}>
          {locating ? "Finding your location..." : "Find places near me"}
        </button>
      </div>

      {locationMessage && (
        <p className="alert alert-info" role="status">
          {locationMessage}
        </p>
      )}
      {error && <ErrorAlert error={error} onRetry={() => loadPlaces(category)} />}

      <div className="map-layout">
        <div className="map-panel">
          {loading ? <Spinner label="Loading map" /> : <MapView places={places} />}
          <MapLegend />
        </div>
        <aside className="map-list" aria-label="Places shown on the map">
          <h2 className="map-list-title">{places.length} places on this map</h2>
          {places.length === 0 && !loading && (
            <p className="text-muted">No published places match this filter.</p>
          )}
          <ul className="map-list-items">
            {places.map((place) => (
              <li key={place.id}>
                <div className="map-list-item">
                  <div>
                    <Link to={`/places/${place.id}`} className="map-list-link">
                      {place.name}
                    </Link>
                    <span className="map-list-meta">
                      {typeof place.category === "string"
                        ? place.category
                        : place.category?.name || "Public place"}
                      {place.distance_km !== undefined && ` - ${place.distance_km} km away`}
                    </span>
                  </div>
                  <ScoreBadge score={place.score} compact />
                </div>
              </li>
            ))}
          </ul>
        </aside>
      </div>
    </div>
  );
}
