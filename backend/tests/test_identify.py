from fastapi.testclient import TestClient

from app.identify import identify_provider
from app.main import app

client = TestClient(app)

# Snippets built with each provider's published public test site key.
RECAPTCHA = (
    '<script src="https://www.google.com/recaptcha/api.js" async defer></script>'
    '<div class="g-recaptcha" data-sitekey="6LeIxAcTAAAAAJcZVRqyHh71UMIEGNQ_MXjiZKhI"></div>'
)
HCAPTCHA = (
    '<script src="https://js.hcaptcha.com/1/api.js" async defer></script>'
    '<div class="h-captcha" data-sitekey="10000000-ffff-ffff-ffff-000000000001"></div>'
)
TURNSTILE = (
    '<script src="https://challenges.cloudflare.com/turnstile/v0/api.js" async defer></script>'
    '<div class="cf-turnstile" data-sitekey="1x00000000000000000000AA"></div>'
)


def test_identifies_each_provider_from_its_embed_snippet():
    for markup, expected in ((RECAPTCHA, "recaptcha"), (HCAPTCHA, "hcaptcha"), (TURNSTILE, "turnstile")):
        result = identify_provider(markup)
        assert result.status == "identified"
        assert result.provider == expected
        assert result.confidence >= 0.9
        assert result.site_key


def test_rendered_hcaptcha_is_not_mistaken_for_recaptcha():
    # hCaptcha writes a g-recaptcha-response field for compatibility.
    rendered = (
        '<iframe src="https://newassets.hcaptcha.com/captcha/v1/abc/static/hcaptcha.html'
        '#frame=checkbox&sitekey=10000000-ffff-ffff-ffff-000000000001"></iframe>'
        '<textarea name="g-recaptcha-response"></textarea><textarea name="h-captcha-response"></textarea>'
    )
    result = identify_provider(rendered)
    assert result.provider == "hcaptcha"


def test_site_key_alone_is_enough_with_lower_confidence():
    result = identify_provider('<div data-sitekey="1x00000000000000000000AA"></div>')
    assert result.provider == "turnstile"
    assert 0 < result.confidence < 0.9


def test_no_signals_and_empty_markup():
    assert identify_provider("<form><input name=email></form>").status == "not_found"
    assert identify_provider("   ").status == "not_found"


def test_conflicting_signals_are_ambiguous():
    result = identify_provider('<div class="g-recaptcha"></div><div class="h-captcha"></div>')
    assert result.status == "ambiguous"
    assert result.provider is None


def test_identify_endpoint():
    body = client.post("/api/identify", json={"markup": TURNSTILE}).json()
    assert body["provider"] == "turnstile"
    assert body["label"] == "Cloudflare Turnstile"
    assert body["evidence"]


def test_identify_endpoint_rejects_oversized_markup():
    r = client.post("/api/identify", json={"markup": "x" * 200_001})
    assert r.status_code == 422


def test_rendered_turnstile_light_dom_is_identified():
    # What the page can see of a rendered Turnstile widget: its iframe sits in a closed shadow root.
    rendered = (
        '<div><div><div></div><input type="hidden" name="cf-turnstile-response" '
        'id="cf-chl-widget-im0wr_response"></div></div>'
    )
    result = identify_provider(rendered)
    assert result.provider == "turnstile"
    assert result.confidence >= 0.75
