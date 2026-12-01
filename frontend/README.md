# Frontend

React 18 + Vite dashboard for the CAPTCHA tool. It talks only to the backend API; provider secret keys never reach the browser.

See the [root README](../README.md) for the architecture and results.

## Requirements

- Node.js 18+ (tested on 22; `.nvmrc` pins 22, so `nvm use` selects it)
- The backend running on port 8000 (see [backend/README.md](../backend/README.md))

## Run

```bash
cd frontend
nvm use                 # optional, picks Node 22
npm install
npm run dev             # http://localhost:5173
```

The dev server proxies `/api` to `http://127.0.0.1:8000`. To use a backend on another port, set `API_TARGET`:

```bash
API_TARGET=http://127.0.0.1:8001 npm run dev
```

## Build

```bash
npm run build           # output in dist/
```

## Panels

| # | Panel | What it does |
|---|---|---|
| 01 | Solve a challenge | Generate a synthetic CAPTCHA or upload an image; shows solved text, confidence, method, time and cost, or why the image is unsupported |
| 02 | Verify an official token | Renders the reCAPTCHA, hCaptcha or Turnstile test widget and sends its token to the backend; edge-case buttons test reused and missing tokens |
| 03 | Identify the provider | Identifies the provider from pasted markup or from the live test widget (tokens are stripped first) |
| 04 | Batch accuracy | Runs the solver over a generated set or an uploaded ZIP and reports accuracy, calibration and misses |
| 05 | Contact-form automation | Runs the Playwright flow over the local test forms and shows pass/fail per form with screenshots |
| 06 | Site list from CSV | Upload a CSV of contact pages; detects each CAPTCHA, fills and submits owned forms, detect-only for third-party |
| 07 | Results & statistics | Totals, success rate, timing, cost, breakdowns and the recent attempt log |

## Layout

```
src/
├── main.jsx
├── App.jsx                 page frame, backend status, panel grid
├── api.js                  fetch wrapper for the backend API
├── styles.css              design tokens (light and dark) and component styles
└── components/
    ├── SolvePanel.jsx
    ├── VerifyPanel.jsx
    ├── IdentifyPanel.jsx
    ├── BatchPanel.jsx
    ├── FormsPanel.jsx
    ├── SiteListPanel.jsx
    ├── StatsPanel.jsx
    └── Icon.jsx            inline SVG icons
```

## Design notes

- Light and dark themes follow the system setting; IBM Plex Sans for text and IBM Plex Mono for data.
- Layout is two columns on desktop and one column below 880px; checked at 375px with no horizontal scrolling.
- Buttons are at least 40px tall (44px on touch screens), focus rings are visible, results are announced to screen readers, and animations stop when reduced motion is requested.
