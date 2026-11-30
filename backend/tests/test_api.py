from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health():
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_config_lists_three_providers():
    body = client.get("/api/config").json()
    keys = {p["key"] for p in body["providers"]}
    assert keys == {"recaptcha", "hcaptcha", "turnstile"}


def test_generate_and_solve_sample_flow():
    sample = client.post("/api/samples").json()
    assert client.get(sample["image_url"]).status_code == 200
    r = client.post("/api/solve", data={"sample_id": sample["sample_id"]})
    assert r.status_code == 200
    body = r.json()
    assert body["challenge_type"] in ("text", "unsupported")
    assert body["expected"]


def test_unsupported_upload_is_rejected_with_reason():
    import io
    import numpy as np
    from PIL import Image

    arr = (np.random.default_rng(1).integers(0, 255, (120, 120, 3))).astype("uint8")
    buf = io.BytesIO()
    Image.fromarray(arr).save(buf, format="PNG")
    r = client.post("/api/solve", files={"file": ("noise.png", buf.getvalue(), "image/png")})
    body = r.json()
    assert body["status"] == "unsupported"
    assert body["reason"]


def test_bad_sample_id_is_rejected():
    r = client.post("/api/solve", data={"sample_id": "../../etc/passwd"})
    assert r.status_code == 400


def test_verify_missing_token():
    r = client.post("/api/verify", json={"provider": "recaptcha", "token": ""})
    assert r.status_code == 200
    assert r.json()["status"] == "token_missing"


def test_stats_shape():
    body = client.get("/api/stats").json()
    for key in ("total", "success", "failure", "success_rate", "avg_duration_ms", "by_method"):
        assert key in body
