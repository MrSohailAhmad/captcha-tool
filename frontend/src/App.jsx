import { useCallback, useEffect, useState } from "react";
import { api } from "./api.js";
import SolvePanel from "./components/SolvePanel.jsx";
import VerifyPanel from "./components/VerifyPanel.jsx";
import StatsPanel from "./components/StatsPanel.jsx";
import IdentifyPanel from "./components/IdentifyPanel.jsx";
import BatchPanel from "./components/BatchPanel.jsx";
import FormsPanel from "./components/FormsPanel.jsx";
import SiteListPanel from "./components/SiteListPanel.jsx";

export default function App() {
  // Bumped after each attempt so the stats panel refreshes.
  const [version, setVersion] = useState(0);
  const bump = useCallback(() => setVersion((v) => v + 1), []);

  // Backend reachability, shown in the header so a dead server is obvious at a glance.
  const [online, setOnline] = useState(null);
  useEffect(() => {
    api.config().then(() => setOnline(true)).catch(() => setOnline(false));
  }, [version]);

  return (
    <div className="app">
      <header className="header">
        <div>
          <p className="eyebrow">Assessment tool</p>
          <h1>CAPTCHA Solving &amp; Verification</h1>
          <p className="subtitle">
            Synthetic challenges and official provider test keys only. Nothing here touches third-party sites.
          </p>
        </div>
        <div className="status" role="status">
          <span className={`dot ${online === null ? "" : online ? "on" : "off"}`} aria-hidden="true" />
          {online === null ? "Checking backend" : online ? "Backend online" : "Backend offline"}
        </div>
      </header>

      <main className="grid">
        <SolvePanel onAttempt={bump} />
        <VerifyPanel onAttempt={bump} />
        <IdentifyPanel />
        <BatchPanel />
        <FormsPanel />
        <SiteListPanel />
        <StatsPanel version={version} />
      </main>
    </div>
  );
}
