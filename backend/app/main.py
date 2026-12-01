import json
import os
import re
import subprocess
import sys
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from pydantic import BaseModel, Field

from app import batch, demo_forms, stats
from app.config import BACKEND_DIR, SAMPLES_DIR, get_settings
from app.detector import detect
from app.generator import generate_sample, load_label
from app.identify import MAX_MARKUP_CHARS, identify_provider
from app.solvers.crnn_solver import CRNNSolver
from app.solvers.ocr_solver import OCRSolver
from app.verify.providers import PROVIDERS
from app.verify.token_guard import verify_token

@asynccontextmanager
async def lifespan(_: FastAPI):
    stats.init_db()
    yield


app = FastAPI(title="CAPTCHA Solving & Verification Tool", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

_crnn = CRNNSolver()
solver = _crnn if _crnn.available else OCRSolver()
SAMPLE_ID_RE = re.compile(r"^[0-9a-f]{12}$")




class VerifyRequest(BaseModel):
    provider: str
    token: str | None = None


class ContactRequest(BaseModel):
    provider: str
    token: str | None = None
    name: str = Field(default="", max_length=200)
    email: str = Field(default="", max_length=200)
    message: str = Field(default="", max_length=5000)


class IdentifyRequest(BaseModel):
    markup: str = Field(default="", max_length=MAX_MARKUP_CHARS)


class BatchRequest(BaseModel):
    count: int = Field(default=100, ge=1, le=batch.MAX_BATCH)
    length: int = Field(default=6, ge=4, le=8)
    distortion: bool = False
    seed: int | None = None


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/config")
def config() -> dict:
    settings = get_settings()
    providers = []
    for p in PROVIDERS.values():
        site_key = getattr(settings, p.site_key_env.lower(), "")
        providers.append(
            {
                "key": p.key,
                "label": p.label,
                "script_url": p.script_url,
                "site_key": site_key,
                "configured": bool(site_key and getattr(settings, p.secret_key_env.lower(), "")),
            }
        )
    return {"providers": providers}


@app.post("/api/samples")
def new_sample() -> dict:
    sample = generate_sample()
    return {"sample_id": sample.sample_id, "image_url": f"/api/samples/{sample.sample_id}.png"}


@app.get("/api/samples/{sample_id}.png")
def get_sample_image(sample_id: str) -> FileResponse:
    if not SAMPLE_ID_RE.match(sample_id):
        raise HTTPException(status_code=404)
    path = SAMPLES_DIR / f"{sample_id}.png"
    if not path.exists():
        raise HTTPException(status_code=404)
    return FileResponse(path, media_type="image/png")


@app.post("/api/solve")
async def solve(
    file: UploadFile | None = File(default=None),
    sample_id: str | None = Form(default=None),
) -> dict:
    settings = get_settings()

    if sample_id:
        if not SAMPLE_ID_RE.match(sample_id):
            raise HTTPException(status_code=400, detail="Invalid sample id")
        path = SAMPLES_DIR / f"{sample_id}.png"
        if not path.exists():
            raise HTTPException(status_code=404, detail="Unknown sample")
        image_bytes = path.read_bytes()
        expected = load_label(sample_id)
    elif file is not None:
        image_bytes = await file.read(settings.max_upload_bytes + 1)
        if len(image_bytes) > settings.max_upload_bytes:
            raise HTTPException(status_code=413, detail="File too large")
        expected = None
    else:
        raise HTTPException(status_code=400, detail="Provide a file or sample_id")

    challenge_type, reason = detect(image_bytes)
    if challenge_type != "text":
        stats.record_attempt(
            kind="solve", outcome="failure", detail=reason,
            challenge_type=challenge_type, method=None,
        )
        return {
            "status": "unsupported",
            "challenge_type": challenge_type,
            "reason": reason,
            "text": None,
            "confidence": None,
            "method": None,
            "duration_ms": 0,
            "cost_usd": 0,
            "expected": expected,
            "correct": None,
        }

    try:
        result = solver.solve(image_bytes)
    except ValueError as exc:
        stats.record_attempt(kind="solve", outcome="failure", detail=str(exc), challenge_type="text")
        raise HTTPException(status_code=422, detail=str(exc))

    low_confidence = result.confidence < settings.ocr_confidence_threshold or not result.text
    correct = None if expected is None else result.text == expected
    if low_confidence:
        status = "low_confidence"
    else:
        status = "solved"
    success = status == "solved" and (correct is None or correct)
    outcome = "success" if success else "failure"

    stats.record_attempt(
        kind="solve",
        outcome=outcome,
        detail=f"expected={expected}" if expected else "",
        challenge_type=challenge_type,
        method=result.method,
        confidence=result.confidence,
        duration_ms=result.duration_ms,
        cost_usd=result.cost_usd,
    )
    return {
        "status": status,
        "challenge_type": challenge_type,
        "reason": reason,
        "text": result.text,
        "confidence": result.confidence,
        "method": result.method,
        "duration_ms": result.duration_ms,
        "cost_usd": result.cost_usd,
        "expected": expected,
        "correct": correct,
    }


@app.post("/api/verify")
def verify(body: VerifyRequest) -> dict:
    outcome = verify_token(body.provider, body.token)
    stats.record_attempt(
        kind="verify",
        outcome="success" if outcome.status == "success" else "failure",
        detail=outcome.status,
        provider=outcome.provider,
        duration_ms=outcome.duration_ms,
    )
    return {
        "status": outcome.status,
        "provider": outcome.provider,
        "detail": outcome.detail,
        "duration_ms": outcome.duration_ms,
        "hostname": outcome.hostnames,
    }


@app.post("/api/identify")
def identify(body: IdentifyRequest) -> dict:
    """Identify the CAPTCHA provider from widget markup the caller already has. Nothing is fetched."""
    result = identify_provider(body.markup)
    return {
        "status": result.status,
        "provider": result.provider,
        "label": result.label,
        "confidence": result.confidence,
        "site_key": result.site_key,
        "evidence": result.evidence,
        "scores": result.scores,
        "detail": result.detail,
    }


@app.post("/api/batch/generate")
def batch_generate(body: BatchRequest) -> dict:
    """Generate a fresh labelled set and report solver accuracy on it."""
    items = batch.generated_items(body.count, body.length, body.distortion, body.seed)
    report = batch.evaluate(items, solver)
    return {"source": "generated", "skipped": [], **report}


@app.post("/api/batch/upload")
def batch_upload(file: UploadFile = File(...)) -> dict:
    """Evaluate a supplied ZIP of images named after their answers (e.g. K7M2QX.png)."""
    data = file.file.read(batch.MAX_ZIP_BYTES + 1)
    if len(data) > batch.MAX_ZIP_BYTES:
        raise HTTPException(status_code=413, detail="Archive too large")
    try:
        items, skipped = batch.zip_items(data)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    report = batch.evaluate(items, solver)
    return {"source": "upload", "skipped": skipped[:20], **report}


@app.get("/demo", response_class=HTMLResponse)
def demo_index() -> str:
    links = "".join(
        f'<a href="/demo/{k}">{PROVIDERS[k].label}</a>' for k in demo_forms.WIDGETS
    )
    return demo_forms.INDEX.format(links=links)


@app.get("/demo/{provider_key}", response_class=HTMLResponse)
def demo_page(provider_key: str) -> str:
    if provider_key not in demo_forms.WIDGETS:
        raise HTTPException(status_code=404, detail="Unknown provider")
    settings = get_settings()
    site_key = getattr(settings, PROVIDERS[provider_key].site_key_env.lower(), "")
    if not site_key:
        raise HTTPException(status_code=503, detail=f"{provider_key} test key is not configured")
    return demo_forms.render_page(provider_key, site_key)


@app.post("/api/contact/submit")
def contact_submit(body: ContactRequest) -> dict:
    """Receive a demo contact form, verify its CAPTCHA token, and report the outcome."""
    outcome = verify_token(body.provider, body.token)
    ok = outcome.status == "success"
    stats.record_attempt(
        kind="contact",
        outcome="success" if ok else "failure",
        detail=outcome.status,
        provider=outcome.provider,
        duration_ms=outcome.duration_ms,
    )
    message = (
        f"Thanks {body.name or 'there'}, your message was received."
        if ok else f"Message rejected: {outcome.detail}"
    )
    return {"ok": ok, "status": outcome.status, "message": message, "provider": outcome.provider}


FORM_RUNS_DIR = BACKEND_DIR / "data" / "form_runs"
SHOT_RE = re.compile(r"^[\w.\-]+\.png$")


@app.get("/api/forms/runs")
def forms_runs() -> dict:
    """Return the most recent Playwright form-automation run, if any."""
    latest = FORM_RUNS_DIR / "latest.json"
    if not latest.exists():
        return {"ran_at": None, "runs": []}
    return json.loads(latest.read_text())


@app.post("/api/forms/run")
def forms_run(request: Request) -> dict:
    """Run the Playwright form automation against this server's /demo pages and return results."""
    env = dict(os.environ, API_BASE=str(request.base_url).rstrip("/"))
    try:
        proc = subprocess.run(
            [sys.executable, "scripts/run_forms.py", "--json"],
            cwd=BACKEND_DIR, capture_output=True, text=True, timeout=180, env=env,
        )
    except subprocess.TimeoutExpired:
        raise HTTPException(status_code=504, detail="Form run timed out")
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout or "runner failed").strip()[-400:]
        raise HTTPException(status_code=500, detail=detail)
    return {"ran_at": time.time(), "runs": json.loads(proc.stdout)}


@app.post("/api/forms/run-csv")
def forms_run_csv(request: Request, file: UploadFile = File(...)) -> dict:
    """Run automation from an uploaded site-list CSV.

    Fills and submits only on candidate-owned hosts (localhost / .localhost / .test);
    third-party URLs get read-only CAPTCHA detection, never a submission.
    """
    import tempfile

    data = file.file.read(1_000_000)
    with tempfile.NamedTemporaryFile("wb", suffix=".csv", delete=False) as tmp:
        tmp.write(data)
        tmp_path = tmp.name
    env = dict(os.environ, API_BASE=str(request.base_url).rstrip("/"))
    try:
        proc = subprocess.run(
            [sys.executable, "scripts/run_forms.py", "--sites", tmp_path, "--json"],
            cwd=BACKEND_DIR, capture_output=True, text=True, timeout=600, env=env,
        )
    except subprocess.TimeoutExpired:
        raise HTTPException(status_code=504, detail="Run timed out")
    finally:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout or "runner failed").strip()[-400:]
        raise HTTPException(status_code=500, detail=detail)
    return {"ran_at": time.time(), "runs": json.loads(proc.stdout)}


@app.get("/api/forms/sample-csv")
def forms_sample_csv() -> FileResponse:
    path = BACKEND_DIR / "scripts" / "dummy_sites.csv"
    if not path.exists():
        raise HTTPException(status_code=404)
    return FileResponse(path, media_type="text/csv", filename="dummy_sites.csv")


@app.get("/api/forms/screenshot/{name}")
def forms_screenshot(name: str) -> FileResponse:
    if not SHOT_RE.match(name):
        raise HTTPException(status_code=404)
    path = FORM_RUNS_DIR / name
    if not path.exists():
        raise HTTPException(status_code=404)
    return FileResponse(path, media_type="image/png")


@app.get("/api/stats")
def get_stats() -> dict:
    return stats.aggregate()


@app.get("/api/attempts")
def get_attempts(limit: int = 25) -> dict:
    return {"attempts": stats.recent_attempts(min(max(limit, 1), 200))}
