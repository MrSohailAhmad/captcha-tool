import { useState } from "react";
import { api } from "../api.js";
import Icon from "./Icon.jsx";

export default function SolvePanel({ onAttempt }) {
  const [sample, setSample] = useState(null);
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(""); // "", "sample", "solve", "upload"

  async function run(kind, action) {
    setBusy(kind);
    setError("");
    try {
      await action();
      onAttempt();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy("");
    }
  }

  const newSample = () =>
    run("sample", async () => {
      const s = await api.newSample();
      setSample(s);
      setResult(null);
    });

  const solveSample = () =>
    run("solve", async () => {
      setResult(await api.solveSample(sample.sample_id));
    });

  const uploadFile = (file) =>
    run("upload", async () => {
      setSample(null);
      setResult(await api.solveFile(file));
    });

  return (
    <section className="card" aria-labelledby="solve-title">
      <header className="card-head">
        <span className="step">02</span>
        <div>
          <h2 id="solve-title">Solve a challenge</h2>
          <p className="muted">
            Generate a synthetic text CAPTCHA or upload an image. Unsupported challenges are rejected with a reason.
          </p>
        </div>
      </header>

      <div className="specimen">
        {sample ? (
          <img src={api.sampleImageUrl(sample.sample_id)} alt="Synthetic CAPTCHA challenge" />
        ) : (
          <div className="specimen-empty">
            <Icon name="image" size={22} />
            <span>{busy === "upload" ? "Solving uploaded image…" : "No challenge loaded"}</span>
          </div>
        )}
      </div>

      <div className="row">
        <button
          className={sample && !result ? "secondary" : ""}
          onClick={newSample}
          disabled={!!busy}
        >
          <Icon name="refresh" />
          {busy === "sample" ? "Generating…" : "New sample"}
        </button>
        {sample && (
          <button
            className={result ? "secondary" : ""}
            onClick={solveSample}
            disabled={!!busy}
            aria-busy={busy === "solve"}
          >
            {busy === "solve" ? <span className="spinner" aria-hidden="true" /> : <Icon name="scan" />}
            {busy === "solve" ? "Solving…" : "Solve"}
          </button>
        )}
        <label className={`file-btn ${busy ? "disabled" : ""}`}>
          <Icon name="upload" />
          Upload image
          <input
            type="file"
            accept="image/*"
            disabled={!!busy}
            onChange={(e) => {
              const f = e.target.files[0];
              e.target.value = "";
              if (f) uploadFile(f);
            }}
          />
        </label>
      </div>

      <div aria-live="polite">
        {error && <div className="alert error">{error}</div>}
        {result && <SolveResult result={result} />}
      </div>
    </section>
  );
}

function SolveResult({ result }) {
  if (result.status === "unsupported") {
    return (
      <div className="alert warn">
        <strong>Unsupported challenge</strong>
        <div>{result.reason}</div>
      </div>
    );
  }

  const tone = result.correct === null ? "" : result.correct ? "ok" : "bad";
  const verdict = result.correct === null ? null : result.correct ? "Correct" : "Incorrect";

  return (
    <div className="result">
      <div className={`readout ${tone}`}>
        <div>
          <span className="label">Solved text</span>
          <code className="readout-value">{result.text || "(none)"}</code>
          {result.expected && !result.correct && (
            <span className="label">
              Expected <code>{result.expected}</code>
            </span>
          )}
        </div>
        {verdict && <span className={`badge ${tone}`}>{verdict}</span>}
      </div>
      <dl className="facts">
        <dt>Status</dt><dd>{result.status.replace(/_/g, " ")}</dd>
        <dt>Challenge type</dt><dd>{result.challenge_type}</dd>
        <dt>Method</dt><dd>{result.method}</dd>
        <dt>Confidence</dt>
        <dd>
          {result.confidence == null ? "n/a" : (
            <span className="meter-row">
              <span className="meter" aria-hidden="true">
                <span style={{ width: `${result.confidence * 100}%` }} />
              </span>
              {(result.confidence * 100).toFixed(1)}%
            </span>
          )}
        </dd>
        <dt>Processing time</dt><dd>{result.duration_ms} ms</dd>
        <dt>Cost per challenge</dt><dd>${result.cost_usd.toFixed(4)}</dd>
      </dl>
    </div>
  );
}
