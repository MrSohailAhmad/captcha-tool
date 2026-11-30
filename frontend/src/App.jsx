import { useCallback, useState } from "react";
import SolvePanel from "./components/SolvePanel.jsx";
import VerifyPanel from "./components/VerifyPanel.jsx";
import StatsPanel from "./components/StatsPanel.jsx";

export default function App() {
  // Bumped after each attempt so the stats panel refreshes.
  const [version, setVersion] = useState(0);
  const bump = useCallback(() => setVersion((v) => v + 1), []);

  return (
    <div className="app">
      <header className="header">
        <h1>CAPTCHA Solving &amp; Verification Tool</h1>
        <p className="subtitle">
          Synthetic challenges and official provider test keys only. Nothing here touches third-party sites.
        </p>
      </header>

      <main className="grid">
        <SolvePanel onAttempt={bump} />
        <VerifyPanel onAttempt={bump} />
        <StatsPanel version={version} />
      </main>
    </div>
  );
}
