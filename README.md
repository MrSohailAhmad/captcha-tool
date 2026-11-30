# CAPTCHA Solving & Verification Tool

A small full-stack tool that:

1. Solves **synthetic text CAPTCHAs** with a custom CRNN (CNN + BiLSTM + CTC) model, falling back to Tesseract when the model is unsure.
2. Detects unsupported challenges and reports why they were rejected.
3. Verifies **official provider tokens** (Google reCAPTCHA, hCaptcha, Cloudflare Turnstile) server-side using their test keys.
4. Shows attempts, success and failure counts, timing, challenge type, method, and cost in a React dashboard.

Scope: only synthetic CAPTCHAs, locally generated samples, and official provider test environments. It does not touch third-party sites, harvest tokens, or automate form submissions.

## Stack

- **Backend:** Python 3.13, FastAPI, PyTorch (CRNN), OpenCV, Tesseract (fallback), httpx, SQLite
- **Frontend:** React 18 + Vite

## Setup

### Prerequisites

- Python 3.11+ (tested on 3.13)
- Node.js 18+ (tested on 22)
- Tesseract OCR: `brew install tesseract` (macOS) or `apt install tesseract-ocr` (Linux)

### Backend

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # provider test keys are already filled in
```

Train the custom solver (about 12 minutes on Apple Silicon MPS; writes `backend/models/crnn.pt`):

```bash
python scripts/train_crnn.py --train 30000 --epochs 12
```

A trained model is included in `backend/models/`, so this step is optional.

Run the API:

```bash
uvicorn app.main:app --reload --port 8000
```

### Frontend

```bash
cd frontend
npm install
npm run dev                   # http://localhost:5173
```

Open http://localhost:5173. The Vite dev server proxies `/api` to port 8000.

## Environment variables

| Variable | Purpose |
|---|---|
| `RECAPTCHA_SITE_KEY`, `RECAPTCHA_SECRET_KEY` | Google reCAPTCHA keys |
| `HCAPTCHA_SITE_KEY`, `HCAPTCHA_SECRET_KEY` | hCaptcha keys |
| `TURNSTILE_SITE_KEY`, `TURNSTILE_SECRET_KEY` | Cloudflare Turnstile keys |
| `OCR_CONFIDENCE_THRESHOLD` | Minimum confidence before a result counts as solved (default 0.60) |
| `PROVIDER_TIMEOUT_SECONDS` | Timeout for provider siteverify calls (default 5) |
| `DATABASE_PATH` | SQLite file for attempts and used tokens (default `backend/data/captcha.db`) |

The keys in `.env.example` are the providers' public test keys. Secret keys stay on the server and are never sent to the browser or logged.

## API

| Method | Path | Description |
|---|---|---|
| GET | `/api/health` | Liveness check |
| GET | `/api/config` | Provider list, public site keys, configured flag |
| POST | `/api/samples` | Generate a synthetic CAPTCHA with a known label |
| GET | `/api/samples/{id}.png` | Serve a generated sample |
| POST | `/api/solve` | Solve an uploaded image (`file`) or a sample (`sample_id`) |
| POST | `/api/verify` | Verify a provider token `{provider, token}` |
| GET | `/api/stats` | Aggregate totals, rates, timing, cost, breakdowns |
| GET | `/api/attempts?limit=` | Recent attempt log |

### Solve statuses

- `solved`: text returned with confidence at or above the threshold
- `low_confidence`: text returned but below the threshold
- `unsupported`: not a text CAPTCHA (`reason` explains why)

### Verify statuses

| Status | Meaning |
|---|---|
| `success` | Provider accepted the token |
| `token_missing` | No token sent (provider not called) |
| `invalid` | Provider rejected the token |
| `expired_or_reused` | Provider reports `timeout-or-duplicate` |
| `reused` | This backend already accepted this token |
| `provider_unreachable` | Network error or timeout calling the provider |
| `not_configured` | Secret key for the provider is missing |

## Architecture

```
React UI  ──/api──▶  FastAPI
                     ├── detector.py        text vs unsupported (shape and blob heuristics)
                     ├── solvers/
                     │   ├── crnn_solver.py   primary: trained CRNN, CTC greedy decode
                     │   └── ocr_solver.py    fallback: OpenCV preprocessing + Tesseract
                     ├── verify/
                     │   ├── providers.py     siteverify endpoints and key names
                     │   └── token_guard.py   missing / reuse / provider check / error mapping
                     ├── generator.py       synthetic CAPTCHA rendering with labels
                     └── stats.py           SQLite: attempts, used-token hashes, aggregates
```

### Design notes

- **Solver:** a CRNN is trained on synthetic data with CTC loss, so no labelling is needed. Confidence is the geometric mean of the probabilities of the emitted characters, so one doubtful character lowers the score. Tesseract is tried only when the CRNN falls below 0.60, and its result is used only if it is more confident.
- **Tokens:** the token guard checks for a missing token first, then checks reuse against stored SHA-256 hashes, then calls the provider. Only successful tokens are recorded. Raw tokens and secrets never reach logs or the database.
- **Cost:** the custom solver and the test-key verification cost $0. The stats panel reports cost so a paid API can be added later with its own per-call price.

## Tests

```bash
cd backend
source .venv/bin/activate
pytest -q
```

Provider calls are mocked in the tests, so no network access is needed.

## Evaluating the solver

```bash
cd backend
python scripts/eval_dataset.py --n 500
```

This reports exact-match accuracy, average solve time, and confidence calibration on freshly generated samples.

## Results

Measured with `scripts/eval_dataset.py` on freshly generated samples (seeds not used in training):

| Test set | Samples | Exact-match accuracy | Avg solve time |
|---|---|---|---|
| Clean synthetic, 6 characters | 1000 | 99.9% | 4.8 ms |
| Stress: extra blur and dark strokes | 1000 | 99.8% | 4.8 ms |
| Clean synthetic, 7 characters | 500 | 100% | 4.9 ms |

Development history: the first version used Tesseract alone and scored 31% on the same kind of set. Tesseract is now only the fallback.

These numbers measure fit to this project's generator, not performance on real CAPTCHAs. The stress set uses the same distortion function as training, so it is not fully independent either.

## Limitations

- The model is trained only on this project's synthetic generator (6-character alphanumeric text, with noise and rotation). Accuracy on real CAPTCHAs is not measured and is out of scope.
- The detector is heuristic. It accepts single-line text layouts and rejects photos and grids, but it is not a general challenge classifier.
- Provider verification uses test keys, so every token passes. The `invalid`, `expired`, and `reused` paths are exercised by the tests with mocked responses.
