import { useEffect, useState } from "react";
import { api, formatDateTime } from "../../api";
import { ErrorAlert, Spinner, usePageTitle } from "../../components/UI";

const EMPTY_INSTITUTION = {
  name: "",
  code: "",
  institution_type: "university",
  address: "",
  city: "",
  latitude: "",
  longitude: "",
  contact_name: "",
  contact_email: "",
  contact_phone: "",
};

export default function CampusAdmin() {
  usePageTitle("Campus administration");
  const [institutions, setInstitutions] = useState([]);
  const [form, setForm] = useState(EMPTY_INSTITUTION);
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);

  const load = () => {
    setLoading(true);
    api("/api/institutions?per_page=60")
      .then((data) => {
        setInstitutions(data.institutions);
        setError(null);
      })
      .catch(setError)
      .finally(() => setLoading(false));
  };

  useEffect(load, []);

  const submit = async (event) => {
    event.preventDefault();
    setSaving(true);
    try {
      await api("/api/institutions", { method: "POST", body: form });
      setForm(EMPTY_INSTITUTION);
      load();
    } catch (err) {
      setError(err);
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="container section">
      <div className="page-heading">
        <p className="eyebrow">Institution management</p>
        <h1>Campus administration</h1>
        <p className="text-muted">Register institutions. Campuses, buildings, floors and rooms are then managed through the REST API.</p>
      </div>
      {error && <ErrorAlert error={error} onRetry={load} />}

      <div className="row g-4">
        <div className="col-lg-5">
          <section className="content-card" aria-labelledby="new-institution">
            <h2 id="new-institution">Register institution</h2>
            <form onSubmit={submit}>
              {Object.entries(form).map(([field, value]) => (
                <div className="mb-3" key={field}>
                  <label className="form-label" htmlFor={`inst-${field}`}>
                    {field.replaceAll("_", " ")}
                  </label>
                  {field === "institution_type" ? (
                    <select
                      id={`inst-${field}`}
                      className="form-select"
                      value={value}
                      onChange={(event) => setForm({ ...form, [field]: event.target.value })}
                    >
                      <option value="university">University</option>
                      <option value="college">College</option>
                      <option value="school">School</option>
                      <option value="hospital">Hospital</option>
                      <option value="government">Government</option>
                      <option value="public_institution">Public institution</option>
                    </select>
                  ) : (
                    <input
                      id={`inst-${field}`}
                      className="form-control"
                      type={field === "latitude" || field === "longitude" ? "number" : "text"}
                      step="any"
                      value={value}
                      onChange={(event) => setForm({ ...form, [field]: event.target.value })}
                      required={["name", "address", "city", "latitude", "longitude"].includes(field)}
                    />
                  )}
                </div>
              ))}
              <button type="submit" className="btn btn-primary" disabled={saving}>
                {saving ? "Saving..." : "Register institution"}
              </button>
            </form>
          </section>
        </div>
        <div className="col-lg-7">
          <section className="content-card" aria-labelledby="institution-list">
            <h2 id="institution-list">Registered institutions</h2>
            {loading ? (
              <Spinner label="Loading institutions" />
            ) : institutions.length === 0 ? (
              <p className="text-muted">No institutions registered yet.</p>
            ) : (
              <div className="table-responsive">
                <table className="table align-middle">
                  <thead>
                    <tr>
                      <th scope="col">Name</th>
                      <th scope="col">Code</th>
                      <th scope="col">City</th>
                      <th scope="col">Created</th>
                    </tr>
                  </thead>
                  <tbody>
                    {institutions.map((institution) => (
                      <tr key={institution.id}>
                        <th scope="row">{institution.name}</th>
                        <td>{institution.code}</td>
                        <td>{institution.city}</td>
                        <td>{formatDateTime(institution.created_at)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        </div>
      </div>
    </div>
  );
}
