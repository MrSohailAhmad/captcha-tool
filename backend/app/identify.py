"""Identifies which CAPTCHA provider a widget belongs to from its HTML markup.

Works on markup the caller already has: a snippet from a candidate-owned page,
or the DOM of the provider test widget rendered by this app. Nothing is
fetched from the network, so it cannot be pointed at third-party sites.

Each provider has weighted signals (script and iframe hosts, CSS classes,
response field names, JS API calls, site-key format). The provider with the
highest score wins; confidence reflects both how strong and how one-sided the
evidence is.
"""

import re
from dataclasses import dataclass, field

from app.verify.providers import PROVIDERS


@dataclass(frozen=True)
class Signal:
    pattern: re.Pattern
    weight: int
    description: str


def _s(pattern: str, weight: int, description: str) -> Signal:
    return Signal(re.compile(pattern, re.IGNORECASE), weight, description)


SIGNALS: dict[str, list[Signal]] = {
    "recaptcha": [
        _s(r"(?:www\.)?(?:google\.com|recaptcha\.net)/recaptcha/", 3, "reCAPTCHA script or iframe host"),
        _s(r"gstatic\.com/recaptcha/", 3, "reCAPTCHA static asset host"),
        _s(r"class\s*=\s*[\"'][^\"']*\bg-recaptcha\b", 2, "g-recaptcha widget class"),
        _s(r"\bgrecaptcha\.(?:render|execute|ready|getResponse)\b", 2, "grecaptcha JavaScript API call"),
        # hCaptcha also writes a g-recaptcha-response field for compatibility, so keep this weak.
        _s(r"name\s*=\s*[\"']g-recaptcha-response[\"']", 1, "g-recaptcha-response field"),
    ],
    "hcaptcha": [
        _s(r"\bhcaptcha\.com", 3, "hCaptcha script or iframe host"),
        _s(r"class\s*=\s*[\"'][^\"']*\bh-captcha\b", 2, "h-captcha widget class"),
        _s(r"name\s*=\s*[\"']h-captcha-response[\"']", 2, "h-captcha-response field"),
        _s(r"\bhcaptcha\.(?:render|execute|getResponse)\b", 2, "hcaptcha JavaScript API call"),
    ],
    "turnstile": [
        _s(r"challenges\.cloudflare\.com", 3, "Cloudflare challenge host"),
        _s(r"class\s*=\s*[\"'][^\"']*\bcf-turnstile\b", 2, "cf-turnstile widget class"),
        _s(r"name\s*=\s*[\"']cf-turnstile-response[\"']", 2, "cf-turnstile-response field"),
        # Turnstile renders its iframe in a closed shadow root; the light DOM keeps this id prefix.
        _s(r"id\s*=\s*[\"']cf-chl-widget-", 2, "Cloudflare challenge widget id"),
        _s(r"\bturnstile\.(?:render|execute|getResponse)\b", 2, "turnstile JavaScript API call"),
    ],
}

# Site-key formats. Keys are public by design, so returning them is safe.
SITE_KEY_FORMATS: dict[str, re.Pattern] = {
    "recaptcha": re.compile(r"^6L[0-9A-Za-z_-]{38}$"),
    "hcaptcha": re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", re.IGNORECASE),
    "turnstile": re.compile(r"^[0-3]x[0-9A-Za-z_-]{20,}$"),
}
SITE_KEY_WEIGHT = 2

# Where a site key can appear: data attribute, iframe query (k=) or hash (sitekey=), JS option.
SITE_KEY_SOURCES = [
    re.compile(r"data-sitekey\s*=\s*[\"']([^\"']+)[\"']", re.IGNORECASE),
    re.compile(r"[?&#]k=([0-9A-Za-z_-]+)"),
    re.compile(r"[?&#]sitekey=([0-9A-Za-z_-]+)", re.IGNORECASE),
    re.compile(r"sitekey[\"']?\s*:\s*[\"']([^\"']+)[\"']", re.IGNORECASE),
]

MAX_MARKUP_CHARS = 200_000
STRONG_SCORE = 5  # score at which evidence counts as conclusive


@dataclass
class Identification:
    status: str  # "identified", "ambiguous" or "not_found"
    provider: str | None
    label: str | None
    confidence: float
    site_key: str | None
    evidence: list[str] = field(default_factory=list)
    scores: dict[str, int] = field(default_factory=dict)
    detail: str = ""


def _site_keys(markup: str) -> list[str]:
    keys: list[str] = []
    for source in SITE_KEY_SOURCES:
        for match in source.finditer(markup):
            if match.group(1) not in keys:
                keys.append(match.group(1))
    return keys


def identify_provider(markup: str) -> Identification:
    markup = (markup or "")[:MAX_MARKUP_CHARS]
    if not markup.strip():
        return Identification("not_found", None, None, 0.0, None, detail="No markup was provided")

    scores = {key: 0 for key in SIGNALS}
    evidence: dict[str, list[str]] = {key: [] for key in SIGNALS}

    for provider, signals in SIGNALS.items():
        for signal in signals:
            if signal.pattern.search(markup):
                scores[provider] += signal.weight
                evidence[provider].append(signal.description)

    keys = _site_keys(markup)
    key_owner: dict[str, str] = {}
    for key in keys:
        for provider, fmt in SITE_KEY_FORMATS.items():
            if fmt.match(key):
                key_owner[key] = provider
                scores[provider] += SITE_KEY_WEIGHT
                evidence[provider].append(f"site key matches the {PROVIDERS[provider].label} format")
                break

    ranked = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)
    (top, top_score), (_, runner_up) = ranked[0], ranked[1]

    if top_score == 0:
        return Identification(
            "not_found", None, None, 0.0, keys[0] if keys else None, scores=scores,
            detail="No reCAPTCHA, hCaptcha or Turnstile signals found in the markup",
        )

    total = sum(scores.values())
    confidence = round((top_score / total) * min(top_score / STRONG_SCORE, 1.0), 2)
    site_key = next((k for k, owner in key_owner.items() if owner == top), keys[0] if keys else None)
    label = PROVIDERS[top].label

    if top_score == runner_up:
        return Identification(
            "ambiguous", None, None, confidence, site_key, evidence[top], scores,
            detail="Signals for more than one provider are equally strong",
        )

    return Identification(
        "identified", top, label, confidence, site_key, evidence[top], scores,
        detail=f"Identified as {label} from {len(evidence[top])} signal(s)",
    )
