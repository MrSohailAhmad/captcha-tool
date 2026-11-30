"""Server-side verification of provider tokens.

Flow: missing check -> local reuse check -> provider siteverify -> record token.
Raw tokens and secret keys are never logged; only a short hash prefix is kept.
"""

import hashlib
import time
from dataclasses import dataclass

import httpx

from app import stats
from app.config import get_settings
from app.verify.providers import PROVIDERS


@dataclass
class VerifyOutcome:
    status: str  # success | token_missing | invalid | expired_or_reused | reused | provider_unreachable | not_configured
    provider: str
    detail: str
    duration_ms: float = 0.0
    hostnames: str | None = None


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def verify_token(provider_key: str, token: str | None, remote_ip: str | None = None) -> VerifyOutcome:
    started = time.perf_counter()

    def done(status: str, detail: str, hostnames: str | None = None) -> VerifyOutcome:
        ms = round((time.perf_counter() - started) * 1000, 1)
        return VerifyOutcome(status, provider_key, detail, ms, hostnames)

    provider = PROVIDERS.get(provider_key)
    if provider is None:
        return done("invalid", f"Unknown provider '{provider_key}'")

    token = (token or "").strip()
    if not token:
        return done("token_missing", "No token was submitted")

    settings = get_settings()
    secret = getattr(settings, provider.secret_key_env.lower(), "")
    if not secret:
        return done("not_configured", f"{provider.secret_key_env} is not set")

    token_hash = _hash(token)
    if stats.token_seen(token_hash):
        return done("reused", "This token was already verified")

    payload = {"secret": secret, "response": token}
    if remote_ip:
        payload["remoteip"] = remote_ip

    try:
        with httpx.Client(timeout=settings.provider_timeout_seconds) as client:
            resp = client.post(provider.verify_url, data=payload)
            resp.raise_for_status()
            body = resp.json()
    except (httpx.HTTPError, ValueError):
        return done("provider_unreachable", "Could not reach the provider's verify endpoint")

    if body.get("success"):
        stats.mark_token_used(token_hash, provider_key)
        return done("success", "Token is valid", body.get("hostname"))

    codes = body.get("error-codes", [])
    if "timeout-or-duplicate" in codes:
        return done("expired_or_reused", "Token expired or was already used at the provider")
    if "invalid-input-response" in codes or "invalid-input-secret" in codes:
        return done("invalid", f"Provider rejected the token ({', '.join(codes)})")
    return done("invalid", f"Provider rejected the token ({', '.join(codes) or 'no reason given'})")
