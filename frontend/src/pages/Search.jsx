import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api } from "../api";
import { EmptyState, ErrorAlert, Spinner, usePageTitle } from "../components/UI";
import PlaceCard from "../components/PlaceCard";

const RATINGS = [
  "Highly Accessible",
  "Partially Accessible",
  "Not Accessible",
  "Unverified",
];

const ADVANCED_FILTERS = [
  ["lift", "Lift recorded"],
  ["wheelchair", "Wheelchair accessible"],
  ["restroom", "Accessible restroom"],
  ["step_free", "Step-free access"],
  ["braille", "Braille signage"],
  ["audio", "Audio announcements"],
  ["emergency_exit", "Accessible emergency exit"],
  ["emergency_assistance", "Emergency assistance staff"],
  ["sos", "SOS / call button"],
  ["fully_accessible", "Fully accessible only"],
];

const CLASSIFICATIONS = [
  "Fully Accessible",
  "Partially Accessible",
  "Not Accessible",
  "Unverified",
];

export default function Search() {
  usePageTitle("Search accessible public places");
  const [searchParams, setSearchParams] = useSearchParams();
  const [categories, setCategories] = useState([]);
  const [results, setResults] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const q = searchParams.get("q") || "";
  const category = searchParams.get("category") || "";
  const rating = searchParams.get("rating") || "";
  const classification = searchParams.get("classification") || "";
  const sort = searchParams.get("sort") || "score";
  const queryString = searchParams.toString();
  const [searchText, setSearchText] = useState(q);

  useEffect(() => {
    setSearchText(q);
  }, [q]);

  useEffect(() => {
    api("/api/categories", { auth: false })
      .then((data) => setCategories(data.categories))
      .catch(() => setCategories([]));
  }, []);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError(null);
    const params = new URLSearchParams(searchParams);
    params.set("per_page", "9");
    api(`/api/places?${params.toString()}`, { auth: false })
      .then((data) => {
        if (!cancelled) setResults(data);
      })
      .catch((err) => {
        if (!cancelled) setError(err);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [queryString]);

  const updateParam = (key, value) => {
    const next = new URLSearchParams(searchParams);
    if (value) next.set(key, value);
    else next.delete(key);
    if (key !== "page") next.delete("page");
    setSearchParams(next);
  };

  const submitSearch = (event) => {
    event.preventDefault();
    updateParam("q", searchText.trim());
  };

  const clearFilters = () => {
    setSearchParams(new URLSearchParams());
    setSearchText("");
  };

  const places = results?.places || [];
  const meta = results?.meta;
  const activeAdvanced = ADVANCED_FILTERS.filter(([key]) => searchParams.get(key) === "1");
  const hasFilters =
    q || category || rating || classification || sort !== "score" || activeAdvanced.length > 0;

  return (
    <div className="container section">
      <div className="page-heading">
        <p className="eyebrow">Explore verified accessibility</p>
        <h1>Search public places</h1>
        <p className="text-muted">
          Filter by name, city, category or accessibility rating. Only published places appear in
          results.
        </p>
      </div>

      <form className="filter-bar" onSubmit={submitSearch} role="search">
        <div className="filter-search">
          <label htmlFor="search-query" className="form-label">
            Search
          </label>
          <input
            id="search-query"
            type="search"
            className="form-control"
            placeholder="Name, address or city"
            value={searchText}
            onChange={(event) => setSearchText(event.target.value)}
          />
        </div>
        <div>
          <label htmlFor="search-category" className="form-label">
            Category
          </label>
          <select
            id="search-category"
            className="form-select"
            value={category}
            onChange={(event) => updateParam("category", event.target.value)}
          >
            <option value="">All categories</option>
            {categories.map((item) => (
              <option key={item.id} value={item.slug}>
                {item.name}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label htmlFor="search-rating" className="form-label">
            Accessibility
          </label>
          <select
            id="search-rating"
            className="form-select"
            value={rating}
            onChange={(event) => updateParam("rating", event.target.value)}
          >
            <option value="">Any rating</option>
            {RATINGS.map((item) => (
              <option key={item} value={item}>
                {item}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label htmlFor="search-sort" className="form-label">
            Sort by
          </label>
          <select
            id="search-sort"
            className="form-select"
            value={sort}
            onChange={(event) => updateParam("sort", event.target.value)}
          >
            <option value="score">Accessibility score</option>
            <option value="name">Name (A to Z)</option>
          </select>
        </div>
        <div className="filter-actions">
          <button type="submit" className="btn btn-primary">
            Apply search
          </button>
          {hasFilters && (
            <button type="button" className="btn btn-outline-secondary" onClick={clearFilters}>
              Clear
            </button>
          )}
        </div>
      </form>

      <fieldset className="filter-chips">
        <legend className="form-label">Facility and safety filters</legend>
        <div className="chip-row">
          {ADVANCED_FILTERS.map(([key, label]) => {
            const checked = searchParams.get(key) === "1";
            return (
              <label key={key} className={checked ? "chip is-checked" : "chip"}>
                <input
                  type="checkbox"
                  checked={checked}
                  onChange={() => updateParam(key, checked ? "" : "1")}
                />
                <span>{label}</span>
              </label>
            );
          })}
        </div>
        <div className="chip-select">
          <label htmlFor="search-classification" className="form-label">
            Classification
          </label>
          <select
            id="search-classification"
            className="form-select form-select-sm"
            value={classification}
            onChange={(event) => updateParam("classification", event.target.value)}
          >
            <option value="">Any classification</option>
            {CLASSIFICATIONS.map((item) => (
              <option key={item} value={item}>
                {item}
              </option>
            ))}
          </select>
        </div>
      </fieldset>

      <div className="results-head">
        <p className="mb-0 text-muted" role="status" aria-live="polite">
          {meta ? `${meta.total} ${meta.total === 1 ? "place" : "places"} found` : "Searching..."}
          {q && ` for "${q}"`}
        </p>
        <div className="results-actions">
          <Link
            to={`/map${category ? `?category=${category}` : ""}`}
            className="btn btn-sm btn-outline-primary"
          >
            View on map
          </Link>
        </div>
      </div>

      {error && <ErrorAlert error={error} />}
      {loading ? (
        <Spinner label="Loading places" />
      ) : places.length === 0 ? (
        <EmptyState title="No matching places">
          Try a different search term, remove a filter, or contribute a new place once you have
          verified its facilities.
        </EmptyState>
      ) : (
        <>
          <div className="row g-4">
            {places.map((place) => (
              <div className="col-md-6 col-xl-4" key={place.id}>
                <PlaceCard place={place} />
              </div>
            ))}
          </div>
          {meta && meta.pages > 1 && (
            <nav className="pagination-bar" aria-label="Search results pages">
              <button
                type="button"
                className="btn btn-outline-primary"
                disabled={meta.page <= 1}
                onClick={() => updateParam("page", String(meta.page - 1))}
              >
                Previous
              </button>
              <span className="pagination-status">
                Page {meta.page} of {meta.pages}
              </span>
              <button
                type="button"
                className="btn btn-outline-primary"
                disabled={meta.page >= meta.pages}
                onClick={() => updateParam("page", String(meta.page + 1))}
              >
                Next
              </button>
            </nav>
          )}
        </>
      )}
    </div>
  );
}
