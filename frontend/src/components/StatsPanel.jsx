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

  if (error) return <section className="card"><h2>3. Results</h2><div className="alert error">{error}</div></section>;
  if (!stats) return <section className="card"><h2>3. Results</h2><p className="muted">Loading...</p></section>;

  return (
    <section className="card wide">
      <h2>3. Results &amp; statistics</h2>

      <div className="cards">
        <Stat label="Total attempts" value={stats.total} />
        <Stat label="Successful" value={stats.success} tone="ok" />
        <Stat label="Failed" value={stats.failure} tone="bad" />
        <Stat label="Success rate" value={`${(stats.success_rate * 100).toFixed(1)}%`} />
        <Stat label="Avg time" value={`${stats.avg_duration_ms} ms`} />
        <Stat label="p95 time" value={`${stats.p95_duration_ms} ms`} />
        <Stat label="Total cost" value={`$${stats.total_cost_usd.toFixed(4)}`} />
      </div>

      <div className="breakdowns">
        <Breakdown title="By challenge type" data={stats.by_challenge_type} />
        <Breakdown title="By solving method" data={stats.by_method} />
        <Breakdown title="By provider" data={stats.by_provider} />
      </div>

      <h3>Recent attempts</h3>
      {attempts.length === 0 ? (
        <p className="muted">No attempts yet.</p>
      ) : (
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>When</th><th>Kind</th><th>Type / provider</th><th>Method</th>
                <th>Outcome</th><th>Detail</th><th>Time</th>
              </tr>
            </thead>
            <tbody>
              {attempts.map((a) => (
                <tr key={a.id}>
                  <td>{new Date(a.created_at * 1000).toLocaleTimeString()}</td>
                  <td>{a.kind}</td>
                  <td>{a.challenge_type || a.provider || "-"}</td>
                  <td>{a.method || "-"}</td>
                  <td><span className={`badge ${a.outcome === "success" ? "ok" : "bad"}`}>{a.outcome}</span></td>
                  <td className="detail">{a.detail || "-"}</td>
                  <td>{a.duration_ms == null ? "-" : `${a.duration_ms} ms`}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

function Stat({ label, value, tone }) {
  return (
    <div className={`stat ${tone || ""}`}>
      <div className="stat-value">{value}</div>
      <div className="stat-label">{label}</div>
    </div>
  );
}

function Breakdown({ title, data }) {
  const rows = Object.entries(data);
  return (
    <div className="breakdown">
      <h4>{title}</h4>
      {rows.length === 0 ? (
        <p className="muted">No data</p>
      ) : (
        <ul>
          {rows.map(([key, v]) => (
            <li key={key}>
              <span>{key}</span>
              <span>{v.success}/{v.total} ok</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
