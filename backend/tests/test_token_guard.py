import httpx

from app import stats
from app.verify import token_guard


class FakeResponse:
    def __init__(self, body):
        self._body = body

    def raise_for_status(self):
        return None

    def json(self):
        return self._body


def _patch_provider(monkeypatch, body=None, exc=None):
    calls = []

    def fake_post(self, url, data=None, **kwargs):
        calls.append((url, data))
        if exc:
            raise exc
        return FakeResponse(body)

    monkeypatch.setattr(httpx.Client, "post", fake_post)
    return calls


def _set_keys(monkeypatch):
    monkeypatch.setenv("RECAPTCHA_SECRET_KEY", "test-secret")
    monkeypatch.setenv("RECAPTCHA_SITE_KEY", "test-site")
    from app.config import get_settings
    get_settings.cache_clear()


def test_missing_token_never_calls_provider(monkeypatch):
    _set_keys(monkeypatch)
    calls = _patch_provider(monkeypatch, body={"success": True})
    out = token_guard.verify_token("recaptcha", "")
    assert out.status == "token_missing"
    assert calls == []


def test_valid_token_then_reuse_is_detected(monkeypatch):
    _set_keys(monkeypatch)
    _patch_provider(monkeypatch, body={"success": True, "hostname": "localhost"})
    first = token_guard.verify_token("recaptcha", "tok-123")
    second = token_guard.verify_token("recaptcha", "tok-123")
    assert first.status == "success"
    assert first.hostnames == "localhost"
    assert second.status == "reused"


def test_provider_timeout_or_duplicate_maps_to_expired(monkeypatch):
    _set_keys(monkeypatch)
    _patch_provider(monkeypatch, body={"success": False, "error-codes": ["timeout-or-duplicate"]})
    out = token_guard.verify_token("recaptcha", "old-token")
    assert out.status == "expired_or_reused"


def test_invalid_token_is_reported(monkeypatch):
    _set_keys(monkeypatch)
    _patch_provider(monkeypatch, body={"success": False, "error-codes": ["invalid-input-response"]})
    out = token_guard.verify_token("recaptcha", "garbage")
    assert out.status == "invalid"
    assert not stats.token_seen(token_guard._hash("garbage"))


def test_unreachable_provider_is_handled(monkeypatch):
    _set_keys(monkeypatch)
    _patch_provider(monkeypatch, exc=httpx.ConnectTimeout("boom"))
    out = token_guard.verify_token("recaptcha", "tok")
    assert out.status == "provider_unreachable"


def test_secret_is_never_stored_in_attempt_log(monkeypatch):
    _set_keys(monkeypatch)
    _patch_provider(monkeypatch, body={"success": True})
    token_guard.verify_token("recaptcha", "tok-secret-check")
    rows = stats.recent_attempts()
    assert all("test-secret" not in str(r) for r in rows)
    assert all("tok-secret-check" not in str(r) for r in rows)


def test_unconfigured_provider_reports_clearly(monkeypatch):
    monkeypatch.setenv("RECAPTCHA_SECRET_KEY", "")
    from app.config import get_settings
    get_settings.cache_clear()
    out = token_guard.verify_token("recaptcha", "tok")
    assert out.status == "not_configured"
