import { useState } from "react";
import { api } from "../api.js";
import Icon from "./Icon.jsx";

const pct = (x) => `${(x * 100).toFixed(1)}%`;

export default function BatchPanel() {
  const [mode, setMode] = useState("generate");
  const [count, setCount] = useState(100);
  const [length, setLength] = useState(6);
  const [distortion, setDistortion] = useState(false);
  const [seed, setSeed] = useState("");
  const [report, setReport] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function run(action) {
    setBusy(true);
    setError("");
    try {
      setReport(await action());
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  const generate = () =>
    run(() =>
      api.batchGenerate({
        count: Number(count),
        length: Number(length),
        distortion,
        seed: seed === "" ? null : Number(seed),
      })
    );

  return (
    <section className="card" aria-labelledby="batch-title">
      <header className="card-head">
        <span className="step">05</span>
        <div>
          <h2 id="batch-title">Batch accuracy</h2>
          <p className="muted">
            Run the solver over a labelled set and measure accuracy. Generated sets use fresh seeds the model has not
            seen; this measures fit to our generator, not real-world CAPTCHAs.
          </p>
        </div>
      </header>

      <div className="segmented" role="tablist" aria-label="Dataset source">
        <button role="tab" aria-selected={mode === "generate"} className={mode === "generate" ? "seg active" : "seg"}
          onClick={() => setMode("generate")}>
          Generate set
        </button>
        <button role="tab" aria-selected={mode === "upload"} className={mode === "upload" ? "seg active" : "seg"}
          onClick={() => setMode("upload")}>
          Upload ZIP
        </button>
      </div>

      {mode === "generate" ? (
        <>
          <div className="form-grid">
            <label>
              <span className="field-label">Images</span>
              <input type="number" min={1} max={500} value={count} onChange={(e) => setCount(e.target.value)} />
            </label>
            <label>
              <span className="field-label">Characters</span>
              <select value={length} onChange={(e) => setLength(e.target.value)}>
                {[4, 5, 6, 7, 8].map((n) => <option key={n} value={n}>{n}</option>)}
              </select>
            </label>
            <label>
              <span className="field-label">Seed (optional)</span>
              <input type="number" placeholder="random" value={seed} onChange={(e) => setSeed(e.target.value)} />
            </label>
          </div>
          <label className="check">
            <input type="checkbox" checked={distortion} onChange={(e) => setDistortion(e.target.checked)} />
            Add distortion (blur and extra strokes)
          </label>
          <div className="row">
            <button onClick={generate} disabled={busy} aria-busy={busy}>
              {busy ? <span className="spinner" aria-hidden="true" /> : <Icon name="play" />}
              {busy ? "Running…" : "Run batch"}
            </button>
          </div>
        </>
      ) : (
        <>
          <p className="muted hint">
            A ZIP of images named after their answers, e.g. <code>K7M2QX.png</code> or <code>K7M2QX_01.png</code>.
            Up to 500 images, 20 MB.
          </p>
          <div className="row">
            <label className={`file-btn primary ${busy ? "disabled" : ""}`}>
              {busy ? <span className="spinner" aria-hidden="true" /> : <Icon name="upload" />}
              {busy ? "Running…" : "Choose ZIP and run"}
              <input
                type="file"
                accept=".zip,application/zip"
                disabled={busy}
                onChange={(e) => {
                  const f = e.target.files[0];
                  e.target.value = "";
                  if (f) run(() => api.batchUpload(f));
                }}
              />
            </label>
          </div>
        </>
      )}

      <div aria-live="polite">
        {error && <div className="alert error">{error}</div>}
        {report && <BatchReport report={report} />}
      </div>
    </section>
  );
}

function BatchReport({ report: r }) {
  const gap = r.accuracy - r.pipeline_accuracy;
  return (
    <div className="result">
      <div className="cards compact">
        <Metric label="Solver accuracy" value={pct(r.accuracy)} tone="ok" />
        <Metric label="Pipeline accuracy" value={pct(r.pipeline_accuracy)} />
        <Metric label="Character accuracy" value={pct(r.char_accuracy)} />
        <Metric label="Avg / p95" value={`${r.avg_duration_ms}/${r.p95_duration_ms}`} unit="ms" />
      </div>
      <p className="muted small">
        {r.correct}/{r.total} exact matches in {(r.total_duration_ms / 1000).toFixed(1)} s · cost ${r.cost_usd.toFixed(2)}
        {r.skipped?.length ? ` · ${r.skipped.length} file(s) skipped` : ""}
      </p>

      {r.detector_rejected > 0 && (
        <div className="alert warn">
          <strong>Detector rejected {r.detector_rejected} of {r.total} images</strong>
          Pipeline accuracy counts these as failures, as the Solve panel would ({pct(gap)} below the solver alone).
          <ul className="evidence">
            {Object.entries(r.reject_reasons).map(([reason, n]) => <li key={reason}>{reason}: {n}</li>)}
          </ul>
        </div>
      )}

      <h4 className="sub">Confidence calibration</h4>
      <ul className="calib">
        {r.calibration.map((b) => (
          <li key={b.band}>
            <span className="mono">{b.band}–{(Number(b.band) + 0.1).toFixed(1)}</span>
            <span className="meter" aria-hidden="true">
              <span style={{ width: `${(b.correct / b.total) * 100}%` }} />
            </span>
            <span className="mono">{b.correct}/{b.total}</span>
          </li>
        ))}
      </ul>

      {r.misses.length > 0 && (
        <>
          <h4 className="sub">Misses and rejections (first {r.misses.length})</h4>
          <div className="table-wrap">
            <table>
              <thead>
                <tr><th>Expected</th><th>Predicted</th><th className="num">Conf.</th><th>Note</th></tr>
              </thead>
              <tbody>
                {r.misses.map((m) => (
                  <tr key={m.name}>
                    <td className="mono">{m.expected}</td>
                    <td className="mono">{m.predicted ?? "–"}</td>
                    <td className="num mono">{m.confidence == null ? "–" : m.confidence.toFixed(2)}</td>
                    <td className="detail">{m.reason || (m.predicted === m.expected ? "" : "wrong text")}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  );
}

function Metric({ label, value, unit, tone }) {
  return (
    <div className={`stat ${tone || ""}`}>
      <div className="stat-value">
        {value}
        {unit && <span className="unit">{unit}</span>}
      </div>
      <div className="stat-label">{label}</div>
    </div>
  );
}
