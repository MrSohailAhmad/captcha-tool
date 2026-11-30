import { useEffect, useRef, useState } from "react";
import { api } from "../api.js";
import Icon from "./Icon.jsx";

// Loads a provider's script once and resolves with its global widget API.
const loadedScripts = {};
function loadScript(url, globalName) {
  if (!loadedScripts[url]) {
    loadedScripts[url] = new Promise((resolve, reject) => {
      const script = document.createElement("script");
      script.src = url;
      script.async = true;
      script.onload = () => resolve();
      script.onerror = () => reject(new Error(`Could not load ${url}`));
      document.head.appendChild(script);
    });
  }
  return loadedScripts[url].then(
    () =>
      new Promise((resolve, reject) => {
        const started = Date.now();
        const tick = () => {
          if (window[globalName]?.render) return resolve(window[globalName]);
          if (Date.now() - started > 8000) return reject(new Error(`${globalName} did not initialise`));
          setTimeout(tick, 100);
        };
        tick();
      })
  );
}

const GLOBALS = { recaptcha: "grecaptcha", hcaptcha: "hcaptcha", turnstile: "turnstile" };

export default function VerifyPanel({ onAttempt }) {
  const [providers, setProviders] = useState([]);
  const [active, setActive] = useState("");
  const [token, setToken] = useState("");
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [widgetError, setWidgetError] = useState("");
  const widgetRef = useRef(null);
  const widgetIdRef = useRef(null);

  useEffect(() => {
    api.config().then((cfg) => {
      setProviders(cfg.providers);
      const first = cfg.providers.find((p) => p.configured);
      if (first) setActive(first.key);
    }).catch((err) => setError(err.message));
  }, []);

  // Render the chosen provider's widget with its public test site key.
  useEffect(() => {
    const provider = providers.find((p) => p.key === active);
    if (!provider || !provider.configured || !widgetRef.current) return;
    let cancelled = false;
    setWidgetError("");
    setToken("");
    widgetRef.current.innerHTML = "";
    widgetIdRef.current = null;

    loadScript(provider.script_url, GLOBALS[provider.key])
      .then((api_) => {
        if (cancelled) return;
        const el = document.createElement("div");
        widgetRef.current.appendChild(el);
        widgetIdRef.current = api_.render(el, {
          sitekey: provider.site_key,
          callback: (t) => setToken(t),
          "expired-callback": () => setToken(""),
          "error-callback": () => setToken(""),
        });
      })
      .catch((err) => !cancelled && setWidgetError(err.message));

    return () => {
      cancelled = true;
    };
  }, [active, providers]);

  function resetWidget() {
    const globalApi = window[GLOBALS[active]];
    if (globalApi?.reset && widgetIdRef.current !== null) {
      globalApi.reset(widgetIdRef.current);
    }
    setToken("");
  }

  async function submit(tokenToSend) {
    setBusy(true);
    setError("");
    try {
      setResult(await api.verify(active, tokenToSend));
      onAttempt();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  const current = providers.find((p) => p.key === active);
  const lastToken = useRef("");
  if (token) lastToken.current = token;

  const tokenTail = token ? token.slice(-8) : "";
  const tone = result ? (result.status === "success" ? "ok" : "bad") : "";

  return (
    <section className="card" aria-labelledby="verify-title">
      <header className="card-head">
        <span className="step">02</span>
        <div>
          <h2 id="verify-title">Verify an official token</h2>
          <p className="muted">
            Complete the provider's test widget, then send the token. The backend checks it with the provider's
            siteverify API; the secret key never reaches the browser.
          </p>
        </div>
      </header>

      <div className="segmented" role="tablist" aria-label="CAPTCHA provider">
        {providers.map((p) => (
          <button
            key={p.key}
            role="tab"
            aria-selected={p.key === active}
            className={p.key === active ? "seg active" : "seg"}
            onClick={() => setActive(p.key)}
            disabled={!p.configured}
            title={p.configured ? "" : "Set the keys in backend/.env"}
          >
            {p.label}
          </button>
        ))}
      </div>

      {current && !current.configured && (
        <div className="alert warn">{current.label} keys are not set in backend/.env.</div>
      )}

      <div className="widget" ref={widgetRef} />
      {widgetError && <div className="alert error">{widgetError}</div>}

      <p className={`token-line ${token ? "ready" : ""}`}>
        <span className="dot" aria-hidden="true" />
        {token ? (
          <>Token received <code>…{tokenTail}</code></>
        ) : (
          "Waiting for the widget to issue a token"
        )}
      </p>

      <div className="row">
        <button onClick={() => submit(token)} disabled={busy || !token} aria-busy={busy}>
          {busy ? <span className="spinner" aria-hidden="true" /> : <Icon name="shield" />}
          {busy ? "Verifying…" : "Verify token"}
        </button>
      </div>

      <fieldset className="edge-tests">
        <legend>Edge-case tests</legend>
        <div className="row tight">
          <button
            className="secondary"
            onClick={() => submit(lastToken.current)}
            disabled={busy || !lastToken.current}
            title="Send the previous token again; the backend should reject it as reused"
          >
            <Icon name="repeat" />
            Reuse last token
          </button>
          <button
            className="secondary"
            onClick={() => submit("")}
            disabled={busy}
            title="Send an empty token; the backend should reject it as missing"
          >
            <Icon name="slash" />
            Send empty token
          </button>
          <button className="ghost" onClick={resetWidget} disabled={busy}>
            <Icon name="rotate" />
            Reset widget
          </button>
        </div>
      </fieldset>

      <div aria-live="polite">
        {error && <div className="alert error">{error}</div>}
        {result && (
          <div className={`readout ${tone} result`}>
            <div>
              <span className="label">Verification result</span>
              <span className="readout-status cap">{result.status.replace(/_/g, " ")}</span>
              <span className="readout-detail">{result.detail}</span>
              <span className="label">
                {result.provider} · {result.duration_ms} ms
                {result.hostname ? ` · ${result.hostname}` : ""}
              </span>
            </div>
            <span className={`badge ${tone}`}>{tone === "ok" ? "Accepted" : "Rejected"}</span>
          </div>
        )}
      </div>
    </section>
  );
}
