import io
import zipfile

from fastapi.testclient import TestClient

from app.batch import generated_items
from app.main import app

client = TestClient(app)


def _zip(files: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name, data in files.items():
            z.writestr(name, data)
    return buf.getvalue()


def test_generated_batch_report_shape_and_accuracy():
    body = client.post("/api/batch/generate", json={"count": 20, "seed": 3}).json()
    assert body["source"] == "generated"
    assert body["total"] == 20
    assert body["accuracy"] >= 0.9  # solver fit to our own generator
    assert 0 <= body["pipeline_accuracy"] <= body["accuracy"]
    assert sum(b["total"] for b in body["calibration"]) == 20


def test_generated_batch_is_reproducible_with_seed():
    a = client.post("/api/batch/generate", json={"count": 5, "seed": 11}).json()
    b = client.post("/api/batch/generate", json={"count": 5, "seed": 11}).json()
    assert a["correct"] == b["correct"]
    assert a["misses"] == b["misses"]


def test_batch_limits_are_enforced():
    assert client.post("/api/batch/generate", json={"count": 0}).status_code == 422
    assert client.post("/api/batch/generate", json={"count": 501}).status_code == 422


def test_uploaded_zip_uses_file_names_as_labels():
    items = generated_items(3, seed=5)
    files = {f"set/{it.label}_{i}.png": it.image for i, it in enumerate(items)}
    files["README.txt"] = b"not an image"
    r = client.post("/api/batch/upload", files={"file": ("set.zip", _zip(files), "application/zip")})
    body = r.json()
    assert r.status_code == 200
    assert body["source"] == "upload"
    assert body["total"] == 3
    assert "README.txt" in body["skipped"]


def test_upload_rejects_bad_archives():
    r = client.post("/api/batch/upload", files={"file": ("x.zip", b"not a zip", "application/zip")})
    assert r.status_code == 422
    r = client.post("/api/batch/upload", files={"file": ("x.zip", _zip({"notes.txt": b"hi"}), "application/zip")})
    assert r.status_code == 422
