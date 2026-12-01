# Backend

FastAPI service that detects, solves and evaluates synthetic text CAPTCHAs, identifies CAPTCHA providers from widget markup, and verifies official provider tokens server-side.

See the [root README](../README.md) for the architecture, cost breakdown and results.

## Requirements

- Python 3.11+ (tested on 3.13)
- Tesseract OCR, used only as a fallback: `brew install tesseract` (macOS) or `apt install tesseract-ocr` (Linux)

## Setup

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # the providers' public test keys are already filled in
```

A trained model is included at `models/crnn.pt`. To retrain it (about 12 minutes on Apple Silicon):

```bash
python scripts/train_crnn.py --train 30000 --epochs 12
```

## Run

```bash
uvicorn app.main:app --reload --port 8000
```

Interactive API docs are served at http://localhost:8000/docs.

## Environment variables

| Variable | Purpose |
|---|---|
| `RECAPTCHA_SITE_KEY`, `RECAPTCHA_SECRET_KEY` | Google reCAPTCHA keys |
| `HCAPTCHA_SITE_KEY`, `HCAPTCHA_SECRET_KEY` | hCaptcha keys |
| `TURNSTILE_SITE_KEY`, `TURNSTILE_SECRET_KEY` | Cloudflare Turnstile keys |
| `OCR_CONFIDENCE_THRESHOLD` | Minimum confidence for a result to count as solved (default 0.60) |
| `PROVIDER_TIMEOUT_SECONDS` | Timeout for provider siteverify calls (default 5) |
| `DATABASE_PATH` | SQLite file for attempts and used-token hashes (default `data/captcha.db`) |

The keys in `.env.example` are public test keys. Secret keys stay on the server and are never sent to the browser or logged. `.env` is git-ignored.

## API

| Method | Path | Description |
|---|---|---|
| GET | `/api/health` | Liveness check |
| GET | `/api/config` | Provider list, public site keys, configured flag |
| POST | `/api/samples` | Generate a synthetic CAPTCHA with a known label |
| GET | `/api/samples/{id}.png` | Serve a generated sample |
| POST | `/api/solve` | Solve an uploaded image (`file`) or a sample (`sample_id`) |
| POST | `/api/verify` | Verify a provider token `{provider, token}` |
| POST | `/api/identify` | Identify the provider from widget markup `{markup}` (nothing is fetched) |
| POST | `/api/batch/generate` | Accuracy report on a fresh generated set `{count, length, distortion, seed}` |
| POST | `/api/batch/upload` | Accuracy report on a ZIP of images named after their answers (`file`) |
| GET | `/api/stats` | Totals, success rate, timing, cost and breakdowns |
| GET | `/api/attempts?limit=` | Recent attempt log |
| GET | `/demo` | Index of the local test contact forms |
| GET | `/demo/{provider}` | A test "Contact Us" page rendering that provider's test widget |
| POST | `/api/contact/submit` | Receive a demo form, verify its token, return the outcome |
| GET | `/api/forms/runs` | The most recent form-automation run |
| POST | `/api/forms/run` | Run the automation now and return results |
| GET | `/api/forms/screenshot/{name}` | A screenshot from a run |
| POST | `/api/forms/run-csv` | Run automation from an uploaded site-list CSV |
| GET | `/api/forms/sample-csv` | Download the sample site-list CSV |

### Solve statuses

| Status | Meaning |
|---|---|
| `solved` | Text returned with confidence at or above the threshold |
| `low_confidence` | Text returned but below the threshold |
| `unsupported` | Not a supported text CAPTCHA; `reason` explains why |

### Verify statuses

| Status | Meaning |
|---|---|
| `success` | Provider accepted the token |
| `token_missing` | No token sent; the provider is not called |
| `invalid` | Provider rejected the token |
| `expired_or_reused` | Provider reported `timeout-or-duplicate` |
| `reused` | This backend already accepted this token |
| `provider_unreachable` | Network error or timeout calling the provider |
| `not_configured` | The provider's secret key is missing |

### Identify statuses

| Status | Meaning |
|---|---|
| `identified` | One provider clearly scored highest; `confidence`, `site_key` and `evidence` are returned |
| `ambiguous` | Two providers scored equally |
| `not_found` | No provider signals in the markup |

## Form automation (Playwright)

End-to-end automation of the contact-form flow, for **candidate-owned test pages only**
(the `/demo` forms, using provider test keys). The runner opens a page, identifies the
CAPTCHA, fills the form, completes the provider's test widget, submits, and saves a
screenshot. It completes the providers' own test widgets; it does not defeat anti-bot
protection on third-party sites.

```bash
# with the API running on :8000
.venv/bin/python scripts/run_forms.py              # the three local /demo forms
.venv/bin/python scripts/run_forms.py --headed     # watch the browser
.venv/bin/python scripts/run_forms.py --sites scripts/demo_sites.example.csv
```

Screenshots are written to `data/form_runs/`. First-time setup installs the browser:

```bash
.venv/bin/python -m playwright install chromium
```

## Layout

```
app/
├── main.py              routes and request validation
├── detector.py          text vs unsupported (shape, ink and glyph heuristics)
├── generator.py         synthetic CAPTCHA rendering with labels
├── identify.py          provider identification from widget markup
├── batch.py             batch accuracy evaluation (generated set or ZIP)
├── stats.py             SQLite: attempts, used-token hashes, aggregates
├── config.py            settings from environment / .env
├── solvers/
│   ├── crnn.py          CRNN model, preprocessing, CTC decoding
│   ├── crnn_solver.py   primary solver with Tesseract fallback
│   └── ocr_solver.py    OpenCV preprocessing + Tesseract
└── verify/
    ├── providers.py     siteverify endpoints and key names
    └── token_guard.py   missing / reuse / provider check / error mapping
scripts/
├── train_crnn.py        trains the CRNN on generated data
└── eval_dataset.py      command-line accuracy report (same code as /api/batch)
tests/                   pytest suite; provider calls are mocked
```

## Tests

```bash
pytest -q
```

34 tests. They need no network access.

## Evaluation

```bash
python scripts/eval_dataset.py --n 1000            # clean set
python scripts/eval_dataset.py --n 1000 --stress   # blur and extra strokes
```

The script reports solver accuracy, full-pipeline accuracy (the detector must accept the image), character accuracy, timing, detector rejections and confidence calibration.
