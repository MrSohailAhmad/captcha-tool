import { useEffect, useRef, useState } from "react";
import { api } from "../api.js";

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

  return (
    <section className="card">
      <h2>2. Verify an official token</h2>
      <p className="muted">
        Complete the provider's test widget, then send the token to the backend. The backend checks it with the
        provider's siteverify API using the secret key, which never reaches the browser.
      </p>

      <div className="row">
        {providers.map((p) => (
          <button
            key={p.key}
            className={p.key === active ? "tab active" : "tab"}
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

      <div className="row">
        <button onClick={() => submit(token)} disabled={busy || !token}>
          Verify token
        </button>
        <button className="secondary" onClick={() => submit(lastToken.current)} disabled={busy || !lastToken.current}>
          Resend last token (reuse test)
        </button>
        <button className="secondary" onClick={() => submit("")} disabled={busy}>
          Send missing token
        </button>
        <button className="secondary" onClick={resetWidget} disabled={busy}>
          Reset widget
        </button>
      </div>

      {error && <div className="alert error">{error}</div>}
      {result && (
        <div className={`alert ${result.status === "success" ? "ok" : "bad-box"}`}>
          <strong>{result.status.replace(/_/g, " ")}</strong>
          <div>{result.detail}</div>
          <div className="muted">
            Provider: {result.provider} · {result.duration_ms} ms
            {result.hostname ? ` · hostname: ${result.hostname}` : ""}
          </div>
        </div>
      )}
    </section>
  );
}
