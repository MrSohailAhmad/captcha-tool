"""Local 'Contact Us' pages used to demonstrate the automation end to end.

These are candidate-owned test pages served by this backend. Each renders one
provider's widget with the provider's PUBLIC TEST site key, so completing the
widget is a test action, not bypassing a real site's protection. The Playwright
runner (scripts/run_forms.py) drives these pages.
"""

from app.verify.providers import PROVIDERS

# How each provider's widget is embedded and how the token reaches the form.
WIDGETS = {
    "recaptcha": {
        "script": "https://www.google.com/recaptcha/api.js",
        "html": '<div class="g-recaptcha" data-sitekey="{site_key}" data-callback="onToken"></div>',
        "note": "reCAPTCHA v2 checkbox (test key). The box must be ticked; the test key never shows an image challenge.",
    },
    "hcaptcha": {
        "script": "https://js.hcaptcha.com/1/api.js",
        "html": '<div class="h-captcha" data-sitekey="{site_key}" data-callback="onToken"></div>',
        "note": "hCaptcha (test key). The box must be ticked; the test key always passes.",
    },
    "turnstile": {
        "script": "https://challenges.cloudflare.com/turnstile/v0/api.js",
        "html": '<div class="cf-turnstile" data-sitekey="{site_key}" data-callback="onToken"></div>',
        "note": "Cloudflare Turnstile (test key). Runs automatically and issues a token with no interaction.",
    },
}

PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Contact Us — {label} demo</title>
<script src="{script}" async defer></script>
<style>
  :root {{ color-scheme: light; }}
  body {{ font-family: system-ui, -apple-system, "Segoe UI", sans-serif; background: #f3f2ee; color: #161a20;
         margin: 0; padding: 40px 16px; }}
  .card {{ max-width: 520px; margin: 0 auto; background: #fff; border: 1px solid #d8d6cf; border-radius: 8px;
          padding: 28px; }}
  h1 {{ font-size: 1.3rem; margin: 0 0 4px; }}
  .tag {{ display: inline-block; font-size: 0.72rem; letter-spacing: 0.08em; text-transform: uppercase;
         color: #0f5c5a; margin-bottom: 14px; }}
  .note {{ font-size: 0.85rem; color: #4a515c; margin: 0 0 20px; }}
  label {{ display: block; font-size: 0.85rem; font-weight: 600; margin: 14px 0 4px; }}
  input, textarea {{ width: 100%; box-sizing: border-box; padding: 9px 11px; border: 1px solid #d8d6cf;
                    border-radius: 4px; font: inherit; }}
  textarea {{ min-height: 90px; resize: vertical; }}
  .widget {{ margin: 18px 0; min-height: 70px; }}
  button {{ margin-top: 8px; background: #0f5c5a; color: #fff; border: 0; border-radius: 4px;
           padding: 11px 18px; font: inherit; font-weight: 600; cursor: pointer; }}
  button:disabled {{ opacity: 0.5; cursor: not-allowed; }}
  #result {{ margin-top: 18px; padding: 12px 14px; border-radius: 4px; font-size: 0.9rem; display: none; }}
  #result.ok {{ background: #e7f1ea; color: #22633f; border-left: 4px solid #22633f; }}
  #result.bad {{ background: #f7e9e6; color: #a23b2a; border-left: 4px solid #a23b2a; }}
</style>
</head>
<body>
  <div class="card">
    <span class="tag">Candidate-owned test form · test keys only</span>
    <h1>Contact Us</h1>
    <p class="note">{label} demo. {note}</p>
    <form id="contact" data-provider="{provider}">
      <label for="name">Name</label>
      <input id="name" name="name" autocomplete="off" required>
      <label for="email">Email</label>
      <input id="email" name="email" type="email" autocomplete="off" required>
      <label for="message">Message</label>
      <textarea id="message" name="message" required></textarea>
      <div class="widget">{widget}</div>
      <button id="submit" type="submit">Send message</button>
    </form>
    <div id="result"></div>
  </div>
<script>
  // Captures the token the widget issues; the Playwright runner also reads it from the DOM.
  window.__captchaToken = "";
  window.onToken = function (t) {{ window.__captchaToken = t; }};

  document.getElementById("contact").addEventListener("submit", async function (e) {{
    e.preventDefault();
    var el = document.getElementById("result");
    var token = window.__captchaToken || (document.querySelector('[name$="-response"]') || {{}}).value || "";
    var body = {{
      provider: this.dataset.provider,
      token: token,
      name: document.getElementById("name").value,
      email: document.getElementById("email").value,
      message: document.getElementById("message").value,
    }};
    var res = await fetch("/api/contact/submit", {{
      method: "POST", headers: {{ "Content-Type": "application/json" }}, body: JSON.stringify(body),
    }});
    var data = await res.json();
    el.style.display = "block";
    el.className = data.ok ? "ok" : "bad";
    el.setAttribute("data-status", data.status);
    el.textContent = data.message;
  }});
</script>
</body>
</html>"""


def render_page(provider_key: str, site_key: str) -> str:
    provider = PROVIDERS[provider_key]
    widget = WIDGETS[provider_key]
    return PAGE.format(
        provider=provider_key,
        label=provider.label,
        script=widget["script"],
        note=widget["note"],
        widget=widget["html"].format(site_key=site_key),
    )


INDEX = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Test contact forms</title>
<style>body{{font-family:system-ui,sans-serif;background:#f3f2ee;color:#161a20;padding:40px 16px}}
.card{{max-width:520px;margin:0 auto;background:#fff;border:1px solid #d8d6cf;border-radius:8px;padding:28px}}
a{{display:block;padding:12px 14px;margin:8px 0;border:1px solid #d8d6cf;border-radius:4px;color:#0f5c5a;
text-decoration:none;font-weight:600}}a:hover{{border-color:#0f5c5a}}</style></head>
<body><div class="card"><h1>Test contact forms</h1>
<p>Candidate-owned demo pages using provider test keys, for the automation runner.</p>
{links}</div></body></html>"""
