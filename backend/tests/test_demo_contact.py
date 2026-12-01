from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_demo_pages_render_each_provider():
    assert client.get("/demo").status_code == 200
    for provider in ("recaptcha", "hcaptcha", "turnstile"):
        r = client.get(f"/demo/{provider}")
        assert r.status_code == 200
        assert "Contact Us" in r.text
        assert "data-sitekey" in r.text


def test_demo_page_unknown_provider_is_404():
    assert client.get("/demo/nope").status_code == 404


def test_contact_submit_rejects_missing_token():
    r = client.post("/api/contact/submit", json={"provider": "recaptcha", "token": ""})
    body = r.json()
    assert r.status_code == 200
    assert body["ok"] is False
    assert body["status"] == "token_missing"
