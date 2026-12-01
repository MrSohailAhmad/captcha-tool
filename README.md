# CAPTCHA Solving & Verification Tool

A full-stack tool that recognises, solves and verifies CAPTCHAs in an authorised test environment:

1. **Solves synthetic text CAPTCHAs** with a custom CRNN (CNN + BiLSTM + CTC) model, falling back to Tesseract when the model is unsure.
2. **Detects unsupported challenges** and reports why they were rejected.
3. **Identifies the provider** (Google reCAPTCHA, hCaptcha, Cloudflare Turnstile) from widget markup.
4. **Verifies official provider tokens** server-side with the providers' test keys, handling missing, invalid, expired and reused tokens.
5. **Measures accuracy in batches** over a generated set or a supplied ZIP of labelled images.
6. **Automates the contact-form flow** end to end on local test pages: open the page, identify the CAPTCHA, fill the form, complete the widget, submit (Playwright).
7. **Reports** attempts, success rate, timing, challenge type, method and cost in a React dashboard.

**Scope:** only synthetic CAPTCHAs, locally generated samples and official provider test environments. The tool does not contact third-party sites, harvest tokens or automate form submissions. A list of third-party e-commerce contact pages was supplied with the assignment files. It was deliberately not used, because the brief limits testing to synthetic challenges, candidate-owned sites and provider test environments.

| Folder | Contents |
|---|---|
| [`backend/`](backend/README.md) | FastAPI service, solver, detector, verification, tests, training and evaluation scripts |
| [`frontend/`](frontend/README.md) | React + Vite dashboard |

## Quick start

Prerequisites: Python 3.11+, Node.js 18+ (22 recommended), Tesseract (`brew install tesseract`).

```bash
# Terminal 1: backend
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload --port 8000
```

```bash
# Terminal 2: frontend
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. Full setup, environment variables and the API reference are in [backend/README.md](backend/README.md) and [frontend/README.md](frontend/README.md).

## Architecture

```
┌─────────────────────────── Browser ───────────────────────────┐
│ React dashboard (Vite)                                         │
│  Solve │ Verify │ Identify │ Batch │ Results                    │
│          │ provider test widget (public site key only)         │
└──────────┼─────────────────────────────────────────────────────┘
           │ /api (JSON, multipart)
┌──────────▼──────────────── FastAPI backend ───────────────────┐
│ main.py ── request validation, size limits                     │
│   ├─ detector.py ────── text vs unsupported                    │
│   ├─ solvers/                                                  │
│   │   ├─ crnn_solver.py ── CRNN + CTC decode (primary)         │
│   │   └─ ocr_solver.py ─── OpenCV + Tesseract (fallback < 0.60)│
│   ├─ identify.py ────── provider signals from markup           │
│   ├─ batch.py ───────── accuracy over generated set / ZIP      │
│   ├─ generator.py ───── labelled synthetic CAPTCHAs            │
│   ├─ verify/token_guard.py ── missing → reuse → siteverify ────┼──▶ provider siteverify API
│   └─ stats.py ───────── SQLite: attempts, used-token hashes    │     (secret key, server only)
└────────────────────────────────────────────────────────────────┘
```

### Request flows

- **Solve:** image (upload or generated sample) → size check → **detector** (aspect ratio, light background, dark-pixel share, glyph shapes after thin strokes are removed) → **CRNN** → if confidence < 0.60, **Tesseract** is tried and kept only if more confident → status, text, confidence, method, time and cost → attempt recorded.
- **Verify:** the browser renders the provider's widget with the public test site key and receives a token → backend **token guard** rejects a missing token without calling the provider, rejects a token whose SHA-256 hash was already accepted, then calls the provider's siteverify endpoint with the secret key → provider error codes are mapped to `invalid`, `expired_or_reused`, `provider_unreachable` and so on → attempt recorded.
- **Identify:** widget markup (pasted, or read from the live test widget with tokens stripped) → weighted signals per provider (script and iframe hosts, widget classes, response field names, JS API calls, site-key format) → provider, confidence, site key and evidence. Nothing is fetched from the network.
- **Site list (CSV):** upload a CSV (`Company,Website,City,State,Category,Platform,Captcha,Contact Page`). The tool opens each contact page and identifies its CAPTCHA, comparing it with the CSV. It fills and submits **only on candidate-owned hosts** (`localhost`, `.localhost`, `.test`); third-party URLs get read-only detection and are never submitted to. A sample CSV pointing at the local test forms is downloadable in the panel.
- **Form automation:** `scripts/run_forms.py` (Playwright) opens each local `/demo` contact page, identifies the CAPTCHA, fills the fields, completes the provider's **test** widget, submits to `/api/contact/submit`, and saves a screenshot. It runs only against candidate-owned test pages with test keys, never third-party sites.
- **Batch:** a generated set (count, length, distortion, seed) or a ZIP of images named after their answers → each image goes through the detector and solver → solver accuracy, full-pipeline accuracy, character accuracy, timing, confidence calibration and misses.

### Design decisions

- **Custom model instead of a paid API.** A CRNN trained with CTC loss reads the whole string without segmenting characters, and synthetic data gives unlimited labelled examples. Tesseract alone scored 31% on the same images, so it was demoted to a fallback.
- **Confidence** is the geometric mean of the probabilities of the emitted characters, so a single doubtful character lowers the score.
- **Detector before solver.** Images that are not text CAPTCHAs are rejected with a reason instead of returning a meaningless guess.
- **Token safety.** Secret keys stay in `backend/.env` (git-ignored) and are used only server-side. Only SHA-256 hashes of accepted tokens are stored, for reuse detection. Raw tokens and secrets are never logged or persisted.
- **Input limits.** Uploads are capped at 2 MB, batch ZIPs at 20 MB and 500 images (uncompressed size is checked to prevent ZIP bombs), and identify markup at 200,000 characters. Sample IDs are validated against a strict pattern.
- **Storage.** SQLite keeps the setup to a single file with no extra service.

## Cost breakdown

No paid third-party service is used, so the marginal cost per challenge is **$0.00**.

| Component | Provider | Cost | Notes |
|---|---|---|---|
| Text CAPTCHA solving (primary) | Custom CRNN, local | $0 | ~5 ms per solve on a laptop CPU |
| Fallback OCR | Tesseract (open source), local | $0 | Runs only when CRNN confidence < 0.60 |
| Challenge detection, provider identification | Local heuristics | $0 | Under 1 ms per image |
| Token verification | reCAPTCHA, hCaptcha, Turnstile siteverify with test keys | $0 | Test keys are free and always pass |
| Storage | SQLite, local | $0 | |
| Model training | Local GPU (Apple MPS) | $0 | One-off, about 12 minutes |

**Running cost.** The only real cost is compute where the backend is hosted. At about 5 ms per solve, one CPU core handles roughly 200 solves per second. So the infrastructure cost per challenge is a tiny fraction of a cent on any small VM.

**Adding a paid API.** Every attempt already records `cost_usd`, and the dashboard totals it. A paid solving service would plug in as another solver with its per-call price, and the Results panel would show its cost per challenge and in total. With production provider keys, check each provider's current pricing tier, because verification volume can become billable above free tiers.

## Results

Measured with `backend/scripts/eval_dataset.py` on freshly generated samples whose seeds were not used in training.

**Solver alone:**

| Test set | Samples | Exact-match accuracy | Avg solve time |
|---|---|---|---|
| Clean synthetic, 6 characters | 1000 | 99.9% | 4.8 ms |
| Stress: extra blur and dark strokes | 1000 | 99.8% | 4.8 ms |
| Clean synthetic, 7 characters | 500 | 100% | 4.9 ms |

**Full pipeline** (the detector must accept the image first, as `/api/solve` requires):

| Test set | Solver alone | Full pipeline | Detector rejected |
|---|---|---|---|
| Clean synthetic, 6 characters (seed 7, 1000) | 100.0% | 100.0% | 0 |
| Stress: blur and strokes (seed 7, 1000) | 99.7% | 99.4% | 3 |
| Clean synthetic, 7 characters (seed 21, 500) | 99.6% | 99.6% | 0 |

An earlier detector counted separate blobs, so touching characters and distortion strokes made it reject valid samples. Full-pipeline accuracy was then 89.8% clean and 48.1% stress. The current detector's thresholds were tuned on seed 99 and measured above on other seeds. It still rejects noise, photo-like images, image grids and blank images.

**Provider identification** of the live test widgets: reCAPTCHA 100% confidence, hCaptcha 83%, Turnstile 80%. Turnstile is lower because it renders inside a closed shadow root.

These numbers measure fit to this project's generator, not performance on real CAPTCHAs. The stress set uses the same distortion function as training, so it is not fully independent either.

## Tests

```bash
cd backend && source .venv/bin/activate && pytest -q
```

34 tests cover the API, detector, solver, provider identification, batch evaluation and token guard. Provider calls are mocked, so no network access is needed.

## Limitations

- The model is trained only on this project's synthetic generator. Accuracy on real CAPTCHAs is not measured and is out of scope.
- The detector is heuristic: it accepts single-line, dark-on-light text and rejects photos and grids, but it is not a general challenge classifier. Light-on-dark text is rejected.
- Provider identification works from markup the caller supplies. It does not fetch pages.
- Test keys make every token pass, so the `invalid`, `expired` and `reused` provider responses are covered by tests with mocked responses. Reuse detected by the backend itself works live.
