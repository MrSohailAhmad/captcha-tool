import { useEffect, useState } from "react";
import { api } from "../api.js";

export default function StatsPanel({ version }) {
  const [stats, setStats] = useState(null);
  const [attempts, setAttempts] = useState([]);
  const [error, setError] = useState("");

  useEffect(() => {
    Promise.all([api.stats(), api.attempts(20)])
      .then(([s, a]) => {
        setStats(s);
        setAttempts(a.attempts);
        setError("");
      })
      .catch((err) => setError(err.message));
  }, [version]);

  return (
    <section className="card wide" aria-labelledby="stats-title">
      <header className="card-head">
        <span className="step">05</span>
        <div>
          <h2 id="stats-title">Results &amp; statistics</h2>
          <p className="muted">Every solve and verification attempt, stored locally. Refreshes after each run.</p>
        </div>
      </header>

      {error ? (
        <div className="alert error">{error}</div>
      ) : !stats ? (
        <div className="cards" aria-busy="true">
          {Array.from({ length: 7 }, (_, i) => (
            <div className="stat" key={i}>
              <div className="skeleton" />
              <div className="skeleton short" />
            </div>
          ))}
        </div>
      ) : (
        <>
          <div className="cards">
            <Stat label="Total attempts" value={stats.total} />
            <Stat label="Successful" value={stats.success} tone="ok" />
            <Stat label="Failed" value={stats.failure} tone="bad" />
            <Stat label="Success rate" value={`${(stats.success_rate * 100).toFixed(1)}%`} />
            <Stat label="Avg time" value={stats.avg_duration_ms} unit="ms" />
            <Stat label="p95 time" value={stats.p95_duration_ms} unit="ms" />
            <Stat label="Total cost" value={`$${stats.total_cost_usd.toFixed(4)}`} />
          </div>

          <div className="breakdowns">
            <Breakdown title="By challenge type" data={stats.by_challenge_type} />
            <Breakdown title="By solving method" data={stats.by_method} />
            <Breakdown title="By provider" data={stats.by_provider} />
          </div>

          <h3>Recent attempts</h3>
          {attempts.length === 0 ? (
            <p className="empty">No attempts yet. Solve a challenge or verify a token to see it here.</p>
          ) : (
            <div className="table-wrap" tabIndex={0} aria-label="Recent attempts table">
              <table>
                <thead>
                  <tr>
                    <th>When</th><th>Kind</th><th>Type / provider</th><th>Method</th>
                    <th>Outcome</th><th>Detail</th><th className="num">Time</th>
                  </tr>
                </thead>
                <tbody>
                  {attempts.map((a) => (
                    <tr key={a.id}>
                      <td className="mono">{new Date(a.created_at * 1000).toLocaleTimeString()}</td>
                      <td>{a.kind}</td>
                      <td>{a.challenge_type || a.provider || "–"}</td>
                      <td>{a.method || "–"}</td>
                      <td>
                        <span className={`badge ${a.outcome === "success" ? "ok" : "bad"}`}>{a.outcome}</span>
                      </td>
                      <td className="detail">{a.detail || "–"}</td>
                      <td className="num mono">{a.duration_ms == null ? "–" : `${a.duration_ms} ms`}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}
    </section>
  );
}

function Stat({ label, value, unit, tone }) {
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

function Breakdown({ title, data }) {
  // "n/a" groups attempts the dimension does not apply to (e.g. solves under "By provider").
  const rows = Object.entries(data).filter(([key]) => key !== "n/a");
  return (
    <div className="breakdown">
      <h4>{title}</h4>
      {rows.length === 0 ? (
        <p className="muted">No data</p>
      ) : (
        <ul>
          {rows.map(([key, v]) => {
            const pct = v.total ? (v.success / v.total) * 100 : 0;
            return (
              <li key={key}>
                <div className="bd-line">
                  <span>{key}</span>
                  <span className="mono">
                    {v.success}/{v.total} <span className="muted-inline">· {pct.toFixed(0)}%</span>
                  </span>
                </div>
                <span className="meter" aria-hidden="true">
                  <span style={{ width: `${pct}%` }} />
                </span>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
