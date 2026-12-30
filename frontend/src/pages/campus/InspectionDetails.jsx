import { useCallback, useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { api, formatDateTime } from "../../api";
import { ErrorAlert, Spinner, StatusBadge, usePageTitle } from "../../components/UI";

const RESPONSE_OPTIONS = [
  ["pass", "Pass"],
  ["fail", "Fail"],
  ["not_applicable", "Not applicable"],
  ["not_observed", "Not observed"],
];

const EMPTY_FINDING = {
  title: "",
  question_id: "",
  severity: "medium",
  description: "",
  recommendation: "",
};

export default function InspectionDetails() {
  const { id } = useParams();
  usePageTitle("Inspection details");
  const [inspection, setInspection] = useState(null);
  const [questions, setQuestions] = useState([]);
  const [responses, setResponses] = useState({});
  const [finding, setFinding] = useState(EMPTY_FINDING);
  const [completion, setCompletion] = useState({
    summary: "",
    recommendation: "",
    apply_facility_status: false,
    facility_availability: "not_verified",
  });
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState(null);

  const load = useCallback(() => {
    setLoading(true);
    Promise.all([api(`/api/inspections/${id}`), api("/api/inspection/templates")])
      .then(([detail, templateData]) => {
        const current = detail.inspection;
        setInspection(current);
        setQuestions(
          templateData.templates.find((item) => item.id === current.template_id)?.questions || []
        );
        setResponses(
          Object.fromEntries(
            current.responses.map((item) => [item.question_id, { status: item.status, note: item.note || "" }])
          )
        );
        setError(null);
      })
      .catch(setError)
      .finally(() => setLoading(false));
  }, [id]);

  useEffect(load, [load]);

  const submitResponses = async (event) => {
    event.preventDefault();
    setSaving(true);
    try {
      await api(`/api/inspections/${id}/responses`, {
        method: "POST",
        body: {
          responses: questions.map((question) => ({
            question_id: question.id,
            status: responses[question.id]?.status || "not_observed",
            note: responses[question.id]?.note || null,
          })),
        },
      });
      load();
    } catch (err) {
      setError(err);
    } finally {
      setSaving(false);
    }
  };

  const submitFinding = async (event) => {
    event.preventDefault();
    setSaving(true);
    try {
      await api(`/api/inspections/${id}/findings`, {
        method: "POST",
        body: {
          ...finding,
          question_id: finding.question_id ? Number(finding.question_id) : null,
        },
      });
      setFinding(EMPTY_FINDING);
      load();
    } catch (err) {
      setError(err);
    } finally {
      setSaving(false);
    }
  };

  const updateFinding = async (findingId, status) => {
    try {
      await api(`/api/inspections/${id}/findings/${findingId}`, {
        method: "PATCH",
        body: { status },
      });
      load();
    } catch (err) {
      setError(err);
    }
  };

  const complete = async (event) => {
    event.preventDefault();
    setSaving(true);
    try {
      await api(`/api/inspections/${id}/complete`, {
        method: "POST",
        body: completion,
      });
      load();
    } catch (err) {
      setError(err);
    } finally {
      setSaving(false);
    }
  };

  if (loading) return <div className="container section"><Spinner label="Loading inspection" /></div>;
  if (!inspection) return <div className="container section"><ErrorAlert error={error} /></div>;

  const locked = inspection.status === "completed";

  return (
    <div className="container section">
      <div className="page-heading">
        <p className="eyebrow">{inspection.code}</p>
        <h1>{inspection.title}</h1>
        <p className="text-muted">
          {inspection.facility_name} · {inspection.facility_location}
        </p>
        <StatusBadge status={inspection.status} />
      </div>

      {error && <ErrorAlert error={error} />}

      <section className="content-card" aria-labelledby="inspection-summary">
        <h2 id="inspection-summary">Inspection summary</h2>
        <dl className="row">
          <dt className="col-sm-3">Template</dt><dd className="col-sm-9">{inspection.template_name}</dd>
          <dt className="col-sm-3">Scheduled</dt><dd className="col-sm-9">{formatDateTime(inspection.scheduled_for)}</dd>
          <dt className="col-sm-3">Score</dt><dd className="col-sm-9">{inspection.score === null ? "Not scored" : `${inspection.score}%`}</dd>
          <dt className="col-sm-3">Responses</dt><dd className="col-sm-9">{inspection.response_count} of {questions.length}</dd>
          <dt className="col-sm-3">Findings</dt><dd className="col-sm-9">{inspection.finding_count} total, {inspection.open_finding_count} open</dd>
        </dl>
      </section>

      <section className="content-card mt-4" aria-labelledby="checklist">
        <h2 id="checklist">Accessibility checklist</h2>
        <form onSubmit={submitResponses}>
          <div className="table-responsive">
            <table className="table align-middle">
              <thead>
                <tr>
                  <th scope="col">Question</th>
                  <th scope="col">Severity</th>
                  <th scope="col">Result</th>
                  <th scope="col">Evidence note</th>
                </tr>
              </thead>
              <tbody>
                {questions.map((question) => (
                  <tr key={question.id}>
                    <th scope="row">{question.prompt}</th>
                    <td>{question.severity}</td>
                    <td>
                      <select
                        className="form-select"
                        value={responses[question.id]?.status || "not_observed"}
                        disabled={locked}
                        onChange={(event) =>
                          setResponses({
                            ...responses,
                            [question.id]: {
                              ...responses[question.id],
                              status: event.target.value,
                            },
                          })
                        }
                      >
                        {RESPONSE_OPTIONS.map(([value, label]) => (
                          <option key={value} value={value}>{label}</option>
                        ))}
                      </select>
                    </td>
                    <td>
                      <input
                        className="form-control"
                        value={responses[question.id]?.note || ""}
                        disabled={locked}
                        onChange={(event) =>
                          setResponses({
                            ...responses,
                            [question.id]: {
                              ...responses[question.id],
                              status: responses[question.id]?.status || "not_observed",
                              note: event.target.value,
                            },
                          })
                        }
                      />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {!locked && (
            <button type="submit" className="btn btn-primary" disabled={saving || questions.length === 0}>
              {saving ? "Saving..." : "Save checklist"}
            </button>
          )}
        </form>
      </section>

      <section className="content-card mt-4" aria-labelledby="findings">
        <h2 id="findings">Findings</h2>
        {inspection.findings.length === 0 ? (
          <p className="text-muted">No findings recorded.</p>
        ) : (
          <ul className="findings-list">
            {inspection.findings.map((item) => (
              <li key={item.id}>
                <div>
                  <strong>{item.title}</strong>
                  <span className="text-muted"> · {item.severity}</span>
                </div>
                {item.description && <p className="mb-1">{item.description}</p>}
                {item.recommendation && <p className="mb-1"><strong>Recommendation:</strong> {item.recommendation}</p>}
                {!locked && (
                  <select
                    className="form-select form-select-sm w-auto"
                    value={item.status}
                    onChange={(event) => updateFinding(item.id, event.target.value)}
                  >
                    <option value="open">Open</option>
                    <option value="in_progress">In progress</option>
                    <option value="resolved">Resolved</option>
                    <option value="deferred">Deferred</option>
                  </select>
                )}
              </li>
            ))}
          </ul>
        )}

        {!locked && (
          <form className="row g-3 mt-3" onSubmit={submitFinding} aria-label="Add finding">
            <div className="col-md-6">
              <label className="form-label" htmlFor="finding-title">Finding title</label>
              <input
                id="finding-title"
                className="form-control"
                value={finding.title}
                onChange={(event) => setFinding({ ...finding, title: event.target.value })}
                required
              />
            </div>
            <div className="col-md-3">
              <label className="form-label" htmlFor="finding-severity">Severity</label>
              <select
                id="finding-severity"
                className="form-select"
                value={finding.severity}
                onChange={(event) => setFinding({ ...finding, severity: event.target.value })}
              >
                {["low", "medium", "high", "critical"].map((value) => (
                  <option key={value} value={value}>{value}</option>
                ))}
              </select>
            </div>
            <div className="col-md-3">
              <label className="form-label" htmlFor="finding-question">Related question</label>
              <select
                id="finding-question"
                className="form-select"
                value={finding.question_id}
                onChange={(event) => setFinding({ ...finding, question_id: event.target.value })}
              >
                <option value="">None</option>
                {questions.map((question) => (
                  <option key={question.id} value={question.id}>{question.code}</option>
                ))}
              </select>
            </div>
            <div className="col-12">
              <label className="form-label" htmlFor="finding-description">Description</label>
              <textarea
                id="finding-description"
                className="form-control"
                rows="2"
                value={finding.description}
                onChange={(event) => setFinding({ ...finding, description: event.target.value })}
              />
            </div>
            <div className="col-12">
              <label className="form-label" htmlFor="finding-recommendation">Recommendation</label>
              <input
                id="finding-recommendation"
                className="form-control"
                value={finding.recommendation}
                onChange={(event) => setFinding({ ...finding, recommendation: event.target.value })}
              />
            </div>
            <div className="col-12">
              <button type="submit" className="btn btn-outline-primary" disabled={saving}>
                Add finding
              </button>
            </div>
          </form>
        )}
      </section>

      {!locked && (
        <section className="content-card mt-4" aria-labelledby="complete-inspection">
          <h2 id="complete-inspection">Complete inspection</h2>
          <form onSubmit={complete}>
            <div className="mb-3">
              <label className="form-label" htmlFor="inspection-summary-text">Summary</label>
              <textarea
                id="inspection-summary-text"
                className="form-control"
                rows="3"
                value={completion.summary}
                onChange={(event) => setCompletion({ ...completion, summary: event.target.value })}
              />
            </div>
            <div className="mb-3">
              <label className="form-label" htmlFor="inspection-recommendation">Overall recommendation</label>
              <input
                id="inspection-recommendation"
                className="form-control"
                value={completion.recommendation}
                onChange={(event) => setCompletion({ ...completion, recommendation: event.target.value })}
              />
            </div>
            <div className="form-check mb-3">
              <input
                id="apply-status"
                className="form-check-input"
                type="checkbox"
                checked={completion.apply_facility_status}
                onChange={(event) =>
                  setCompletion({ ...completion, apply_facility_status: event.target.checked })
                }
              />
              <label className="form-check-label" htmlFor="apply-status">
                Update the linked facility availability
              </label>
            </div>
            {completion.apply_facility_status && (
              <div className="mb-3">
                <label className="form-label" htmlFor="facility-availability">New availability</label>
                <select
                  id="facility-availability"
                  className="form-select"
                  value={completion.facility_availability}
                  onChange={(event) =>
                    setCompletion({ ...completion, facility_availability: event.target.value })
                  }
                >
                  {[
                    "not_verified",
                    "available",
                    "not_available",
                    "under_maintenance",
                    "out_of_service",
                    "temporarily_closed",
                  ].map((value) => (
                    <option key={value} value={value}>{value.replaceAll("_", " ")}</option>
                  ))}
                </select>
              </div>
            )}
            <button type="submit" className="btn btn-success" disabled={saving}>
              {saving ? "Completing..." : "Complete inspection"}
            </button>
          </form>
        </section>
      )}
    </div>
  );
}
