import { useState } from "react";
import { api } from "../api.js";

export default function SolvePanel({ onAttempt }) {
  const [sample, setSample] = useState(null);
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function run(action) {
    setBusy(true);
    setError("");
    try {
      await action();
      onAttempt();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  const newSample = () =>
    run(async () => {
      const s = await api.newSample();
      setSample(s);
      setResult(null);
    });

  const solveSample = () =>
    run(async () => {
      setResult(await api.solveSample(sample.sample_id));
    });

  const uploadFile = (file) =>
    run(async () => {
      setSample(null);
      setResult(await api.solveFile(file));
    });

  return (
    <section className="card">
      <h2>1. Solve a challenge</h2>
      <p className="muted">
        Generate a synthetic text CAPTCHA, or upload your own image. Unsupported challenges are rejected with a reason.
      </p>

      <div className="row">
        <button onClick={newSample} disabled={busy}>New sample</button>
        <label className="file-btn">
          Upload image
          <input
            type="file"
            accept="image/*"
            disabled={busy}
            onChange={(e) => e.target.files[0] && uploadFile(e.target.files[0])}
          />
        </label>
      </div>

      {sample && (
        <div className="challenge">
          <img src={api.sampleImageUrl(sample.sample_id)} alt="CAPTCHA challenge" />
          <button onClick={solveSample} disabled={busy}>
            {busy ? "Solving..." : "Solve"}
          </button>
        </div>
      )}

      {error && <div className="alert error">{error}</div>}
      {result && <SolveResult result={result} />}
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

  const verdict =
    result.correct === null ? null : result.correct ? "Correct" : "Incorrect";

  return (
    <div className="result">
      <div className="result-text">
        <span className="label">Solved text</span>
        <code>{result.text || "(none)"}</code>
        {verdict && (
          <span className={`badge ${result.correct ? "ok" : "bad"}`}>{verdict}</span>
        )}
      </div>
      {result.expected && (
        <div className="muted">Expected: <code>{result.expected}</code></div>
      )}
      <dl className="facts">
        <dt>Status</dt><dd>{result.status.replace("_", " ")}</dd>
        <dt>Challenge type</dt><dd>{result.challenge_type}</dd>
        <dt>Method</dt><dd>{result.method}</dd>
        <dt>Confidence</dt><dd>{result.confidence == null ? "n/a" : `${(result.confidence * 100).toFixed(1)}%`}</dd>
        <dt>Processing time</dt><dd>{result.duration_ms} ms</dd>
        <dt>Cost per challenge</dt><dd>${result.cost_usd.toFixed(4)}</dd>
      </dl>
    </div>
  );
}
