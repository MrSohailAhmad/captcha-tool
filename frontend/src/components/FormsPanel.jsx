import { useEffect, useState } from "react";
import { api } from "../api.js";
import Icon from "./Icon.jsx";

export default function FormsPanel() {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [shot, setShot] = useState(null);

  useEffect(() => {
    api.formRuns().then(setData).catch((err) => setError(err.message));
  }, []);

  async function run() {
    setBusy(true);
    setError("");
    try {
      setData(await api.runForms());
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  const runs = data?.runs || [];
  const passed = runs.filter((r) => r.captcha_passed && r.status === "success").length;

  return (
    <section className="card wide" aria-labelledby="forms-title">
      <header className="card-head">
        <span className="step">06</span>
        <div>
          <h2 id="forms-title">Contact-form automation</h2>
          <p className="muted">
            Playwright opens each local test form, identifies the CAPTCHA, fills the fields, completes the provider's
            test widget, and submits. Candidate-owned test pages with test keys only — no third-party sites.
          </p>
        </div>
      </header>

      <div className="row">
        <button onClick={run} disabled={busy} aria-busy={busy}>
          {busy ? <span className="spinner" aria-hidden="true" /> : <Icon name="robot" />}
          {busy ? "Running the browser…" : "Run automation"}
        </button>
        {data?.ran_at && (
          <span className="muted small" style={{ margin: 0 }}>
            {runs.length > 0 && `${passed}/${runs.length} passed · `}
            last run {new Date(data.ran_at * 1000).toLocaleTimeString()}
          </span>
        )}
      </div>

      <div aria-live="polite">
        {error && <div className="alert error">{error}</div>}
        {busy && <p className="muted small">Launching a headless browser and driving each form; this takes a few seconds per site.</p>}

        {runs.length === 0 && !busy ? (
          <p className="empty">No runs yet. Click “Run automation”, or run <code>scripts/run_forms.py</code> from the backend.</p>
        ) : (
          <div className="table-wrap" tabIndex={0} aria-label="Form automation results">
            <table>
              <thead>
                <tr>
                  <th>Form</th><th>Detected</th><th>CAPTCHA</th><th>Submitted</th>
                  <th>Status</th><th className="num">Time</th><th>Shot</th>
                </tr>
              </thead>
              <tbody>
                {runs.map((r) => {
                  const ok = r.captcha_passed && r.status === "success";
                  return (
                    <tr key={r.url}>
                      <td className="mono">{r.url.replace(/^https?:\/\//, "")}</td>
                      <td>{r.detected || "–"}</td>
                      <td>
                        {r.captcha_passed
                          ? <span className="badge ok">passed</span>
                          : <span className="badge bad">no token</span>}
                      </td>
                      <td>{r.submitted ? "yes" : "no"}</td>
                      <td>
                        <span className={`badge ${ok ? "ok" : "bad"}`}>{r.status || "–"}</span>
                      </td>
                      <td className="num mono">{r.ms ? `${r.ms} ms` : "–"}</td>
                      <td>
                        {r.shot_name ? (
                          <button className="chip" onClick={() => setShot(r.shot_name)}>view</button>
                        ) : "–"}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {shot && (
        <div className="shot-modal" role="dialog" aria-label="Screenshot" onClick={() => setShot(null)}>
          <div className="shot-inner" onClick={(e) => e.stopPropagation()}>
            <div className="shot-bar">
              <span className="mono">{shot}</span>
              <button className="ghost" onClick={() => setShot(null)}>Close</button>
            </div>
            <img src={api.formScreenshotUrl(shot)} alt="Automation screenshot" />
          </div>
        </div>
      )}
    </section>
  );
}
