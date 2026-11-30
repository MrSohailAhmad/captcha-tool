import { useState } from "react";
import { api } from "../api.js";
import Icon from "./Icon.jsx";

// Embed snippets built with each provider's published public test site key.
const EXAMPLES = {
  "reCAPTCHA": `<script src="https://www.google.com/recaptcha/api.js" async defer></script>
<div class="g-recaptcha" data-sitekey="6LeIxAcTAAAAAJcZVRqyHh71UMIEGNQ_MXjiZKhI"></div>`,
  hCaptcha: `<script src="https://js.hcaptcha.com/1/api.js" async defer></script>
<div class="h-captcha" data-sitekey="10000000-ffff-ffff-ffff-000000000001"></div>`,
  Turnstile: `<script src="https://challenges.cloudflare.com/turnstile/v0/api.js" async defer></script>
<div class="cf-turnstile" data-sitekey="1x00000000000000000000AA"></div>`,
};

// Reads the markup of the test widget rendered in the Verify panel, including any open shadow roots.
// Issued tokens are stripped from the response fields so they never leave the widget.
function liveWidgetMarkup() {
  const root = document.querySelector(".widget");
  if (!root) return "";
  const clone = root.cloneNode(true);
  clone.querySelectorAll('[name$="-response"]').forEach((el) => {
    el.removeAttribute("value");
    el.textContent = "";
  });
  const parts = [clone.innerHTML];
  root.querySelectorAll("*").forEach((el) => el.shadowRoot && parts.push(el.shadowRoot.innerHTML));
  return parts.join("\n");
}

export default function IdentifyPanel() {
  const [markup, setMarkup] = useState("");
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function identify(text) {
    setBusy(true);
    setError("");
    try {
      setResult(await api.identify(text));
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  function useLiveWidget() {
    const live = liveWidgetMarkup();
    if (!live.trim()) {
      setError("No widget is rendered in the Verify panel yet.");
      return;
    }
    setMarkup(live);
    identify(live);
  }

  const tone = result ? (result.status === "identified" ? "ok" : result.status === "ambiguous" ? "" : "bad") : "";

  return (
    <section className="card" aria-labelledby="identify-title">
      <header className="card-head">
        <span className="step">03</span>
        <div>
          <h2 id="identify-title">Identify the provider</h2>
          <p className="muted">
            Detect reCAPTCHA, hCaptcha or Turnstile from widget markup. Paste a snippet from a page you own, or read the
            live test widget above. Nothing is fetched from the web.
          </p>
        </div>
      </header>

      <label className="field-label" htmlFor="identify-markup">Widget markup</label>
      <textarea
        id="identify-markup"
        className="code-input"
        rows={5}
        spellCheck={false}
        placeholder={'<div class="g-recaptcha" data-sitekey="…"></div>'}
        value={markup}
        onChange={(e) => setMarkup(e.target.value)}
      />
      <div className="chips" aria-label="Load an example snippet">
        <span className="muted-inline">Examples:</span>
        {Object.entries(EXAMPLES).map(([name, snippet]) => (
          <button key={name} className="chip" onClick={() => setMarkup(snippet)} disabled={busy}>
            {name}
          </button>
        ))}
      </div>

      <div className="row">
        <button onClick={() => identify(markup)} disabled={busy || !markup.trim()} aria-busy={busy}>
          {busy ? <span className="spinner" aria-hidden="true" /> : <Icon name="search" />}
          {busy ? "Identifying…" : "Identify"}
        </button>
        <button className="secondary" onClick={useLiveWidget} disabled={busy}>
          <Icon name="scan" />
          Read live widget
        </button>
      </div>

      <div aria-live="polite">
        {error && <div className="alert error">{error}</div>}
        {result && (
          <div className="result">
            <div className={`readout ${tone}`}>
              <div>
                <span className="label">Provider</span>
                <span className="readout-status">
                  {result.label || (result.status === "ambiguous" ? "Ambiguous" : "Not found")}
                </span>
                <span className="readout-detail">{result.detail}</span>
              </div>
              <span className={`badge ${tone}`}>{Math.round(result.confidence * 100)}% confidence</span>
            </div>
            <dl className="facts">
              <dt>Site key</dt>
              <dd className="break">{result.site_key || "none found"}</dd>
              <dt>Scores</dt>
              <dd>
                {Object.entries(result.scores).map(([k, v]) => `${k} ${v}`).join(" · ") || "–"}
              </dd>
            </dl>
            {result.evidence.length > 0 && (
              <ul className="evidence">
                {result.evidence.map((e) => <li key={e}>{e}</li>)}
              </ul>
            )}
          </div>
        )}
      </div>
    </section>
  );
}
