import { useState } from "react";
import { api } from "../api.js";
import Icon from "./Icon.jsx";

// Expected CSV headers (the assessment format).
const HEADERS = "Company, Website, City, State, Category, Platform, Captcha, Contact Page";

export default function SiteListPanel() {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [shot, setShot] = useState(null);

  async function upload(file) {
    setBusy(true);
    setError("");
    try {
      setData(await api.runFormsCsv(file));
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  const runs = data?.runs || [];
  const submitted = runs.filter((r) => r.submitted && r.status === "success").length;
  const detected = runs.filter((r) => r.detected && r.detected !== "not_found").length;

  return (
    <section className="card wide" aria-labelledby="sitelist-title">
      <header className="card-head">
        <span className="step">01</span>
        <div>
          <h2 id="sitelist-title">Site list from CSV</h2>
          <p className="muted">
            Upload a CSV of contact pages ({HEADERS}). The tool opens each page and identifies its CAPTCHA.
            For forms you own (localhost / .localhost / .test) it also fills and submits; third-party URLs
            get read-only detection and are never submitted to.
          </p>
        </div>
      </header>

      <div className="row">
        <label className={`file-btn primary ${busy ? "disabled" : ""}`}>
          {busy ? <span className="spinner" aria-hidden="true" /> : <Icon name="upload" />}
          {busy ? "Running…" : "Upload CSV and run"}
          <input
            type="file"
            accept=".csv,text/csv"
            disabled={busy}
            onChange={(e) => {
              const f = e.target.files[0];
              e.target.value = "";
              if (f) upload(f);
            }}
          />
        </label>
        <a className="file-btn" href={api.sampleCsvUrl()} download>
          <Icon name="image" />
          Download sample CSV
        </a>
        {data?.ran_at && (
          <span className="muted small" style={{ margin: 0 }}>
            {submitted}/{runs.length} submitted · {detected}/{runs.length} CAPTCHAs identified
          </span>
        )}
      </div>

      <div aria-live="polite">
        {error && <div className="alert error">{error}</div>}
        {busy && <p className="muted small">Opening each page in a headless browser; a few seconds per site.</p>}

        {runs.length === 0 && !busy ? (
          <p className="empty">
            No run yet. Download the sample CSV, or upload your own with the headers above.
          </p>
        ) : (
          <div className="table-wrap" tabIndex={0} aria-label="Site list results">
            <table>
              <thead>
                <tr>
                  <th>Company</th><th>Contact page</th><th>CSV says</th><th>Detected</th>
                  <th>Match</th><th>Action</th><th>Status</th><th>Shot</th>
                </tr>
              </thead>
              <tbody>
                {runs.map((r) => (
                  <tr key={r.url}>
                    <td>{r.company || "–"}</td>
                    <td className="mono">{r.url.replace(/^https?:\/\//, "")}</td>
                    <td>{r.expected || "none"}</td>
                    <td>{r.detected || "–"}</td>
                    <td>{matchCell(r)}</td>
                    <td>{r.owned ? "fill + submit" : "detect only"}</td>
                    <td>{statusCell(r)}</td>
                    <td>
                      {r.shot_name
                        ? <button className="chip" onClick={() => setShot(r.shot_name)}>view</button>
                        : "–"}
                    </td>
                  </tr>
                ))}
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

function matchCell(r) {
  if (r.match === null || r.match === undefined) return <span className="muted-inline">–</span>;
  return r.match
    ? <span className="badge ok">matches</span>
    : <span className="badge bad">differs</span>;
}

function statusCell(r) {
  if (r.owned) {
    const ok = r.submitted && r.status === "success";
    return <span className={`badge ${ok ? "ok" : "bad"}`}>{r.status || "–"}</span>;
  }
  return <span className="badge">{r.status || "detected_only"}</span>;
}
