"""Drive contact forms with Playwright: detect the CAPTCHA, fill the form, complete
the widget, submit, and report the outcome with a screenshot.

SCOPE: for candidate-owned test pages only (the /demo forms served by this backend,
or sites you control), using provider TEST keys. It completes the provider's own
test widget; it does not defeat or bypass anti-bot protection on third-party sites.

Usage (backend folder, with the API running):
    .venv/bin/python scripts/run_forms.py                      # the three local /demo forms
    .venv/bin/python scripts/run_forms.py --sites data/demo_sites.csv
    .venv/bin/python scripts/run_forms.py --headed             # watch it run

Sites CSV columns: url,provider,name,email,message  (provider optional; it is detected)
"""

import argparse
import csv
import json
import sys
import time
from pathlib import Path
from urllib.parse import urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from playwright.sync_api import Frame, Page, TimeoutError as PWTimeout, sync_playwright  # noqa: E402

from app import stats  # noqa: E402
from app.identify import identify_provider  # noqa: E402

import os
BASE = os.environ.get("API_BASE", "http://127.0.0.1:8000")
SHOTS = Path(__file__).resolve().parent.parent / "data" / "form_runs"
FILL = {"name": "Test User", "email": "test@example.com", "message": "Automated test submission."}

DEFAULT_SITES = [
    {"url": f"{BASE}/demo/recaptcha", "provider": "recaptcha"},
    {"url": f"{BASE}/demo/hcaptcha", "provider": "hcaptcha"},
    {"url": f"{BASE}/demo/turnstile", "provider": "turnstile"},
]


# Hosts we treat as candidate-owned, where filling and submitting is allowed.
OWNED_SUFFIXES = (".localhost", ".test")
OWNED_HOSTS = {"localhost", "127.0.0.1", "::1", "[::1]"}


def is_owned_host(url: str) -> bool:
    host = (urlparse(url).hostname or "").lower()
    return host in OWNED_HOSTS or any(host.endswith(s) for s in OWNED_SUFFIXES)


def expected_provider(captcha_text: str) -> str:
    """Map a CSV 'Captcha' value to a provider key (or '' for none/unknown)."""
    t = (captcha_text or "").lower()
    if "recaptcha" in t:
        return "recaptcha"
    if "hcaptcha" in t:
        return "hcaptcha"
    if "turnstile" in t:
        return "turnstile"
    return ""


def load_sites(path: str | None) -> list[dict]:
    """Read a sites CSV. Supports the simple columns (url,provider,name,...) and the
    assessment format (Company,Website,City,State,Category,Platform,Captcha,Contact Page)."""
    if not path:
        return DEFAULT_SITES
    sites = []
    with open(path, newline="") as fh:
        for row in csv.DictReader(fh):
            url = row.get("url") or row.get("Contact Page") or row.get("Website") or ""
            url = url.strip()
            if not url:
                continue
            sites.append({
                "url": url,
                "provider": row.get("provider", "").strip(),
                "expected": expected_provider(row.get("Captcha", "") or row.get("provider", "")),
                "company": (row.get("Company") or row.get("name") or "").strip(),
                "name": row.get("name", "").strip(),
                "email": row.get("email", "").strip(),
                "message": row.get("message", "").strip(),
            })
    return sites


def fill_form(page: Page, site: dict) -> None:
    for field in ("name", "email", "message"):
        value = site.get(field) or FILL[field]
        box = page.locator(f'[name="{field}"]')
        if box.count():
            box.first.fill(value)


def complete_widget(page: Page, provider: str) -> bool:
    """Complete the provider's TEST widget. Returns True once a token is present."""
    if provider == "turnstile":
        # Test key issues a token automatically; just wait for it.
        return wait_for_token(page)

    # reCAPTCHA / hCaptcha test keys: tick the checkbox inside the anchor iframe.
    # Both providers render several iframes; the checkbox is in the "anchor"/"checkbox" one.
    if provider == "recaptcha":
        needle, selectors = "api2/anchor", ("#recaptcha-anchor", "div[role=checkbox]")
    else:
        needle, selectors = "frame=checkbox", ("#checkbox", "div[role=checkbox]")
    frame = wait_for_frame(page, needle, timeout=15.0)
    if frame is None:
        return False
    # The checkbox can need a moment to become clickable; click, wait, and retry once.
    for attempt in range(2):
        for selector in selectors:
            box = frame.locator(selector)
            if box.count():
                try:
                    box.first.click(timeout=5000)
                except PWTimeout:
                    continue
                break
        if wait_for_token(page, timeout=10.0):
            return True
    return False


def wait_for_frame(page: Page, needle: str, timeout: float = 10.0) -> Frame | None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        for frame in page.frames:
            if needle in (frame.url or ""):
                return frame
        page.wait_for_timeout(200)
    return None


def wait_for_token(page: Page, timeout: float = 15.0) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        token = page.evaluate(
            """() => window.__captchaToken
                 || (document.querySelector('[name$=\\"-response\\"]') || {}).value || '' """
        )
        if token:
            return True
        page.wait_for_timeout(300)
    return False


def run_site(page: Page, site: dict) -> dict:
    url = site["url"]
    started = time.time()
    owned = is_owned_host(url)
    result = {"url": url, "company": site.get("company", ""), "expected": site.get("expected", ""),
              "provider": site.get("provider") or "", "detected": "", "match": None, "owned": owned,
              "captcha_passed": False, "submitted": False, "status": "", "message": "", "ms": 0, "screenshot": ""}
    try:
        page.goto(url, wait_until="domcontentloaded", timeout=20000)
        page.wait_for_timeout(2500)  # let the widget script load and render

        detection = identify_provider(page.content())
        result["detected"] = detection.provider or detection.status
        provider = site.get("provider") or detection.provider
        if result["expected"]:
            result["match"] = result["expected"] == detection.provider

        # Read-only on sites we do not own: identify the CAPTCHA, never fill or submit.
        if not owned:
            result["status"] = "detected_only" if detection.provider else "no_captcha_detected"
            return result

        if not provider:
            result["status"] = "no_captcha_detected"
            return result

        fill_form(page, site)
        result["captcha_passed"] = complete_widget(page, provider)

        page.locator('button[type="submit"], #submit').first.click()
        row = page.locator("#result")
        try:
            row.wait_for(state="visible", timeout=8000)
            result["status"] = row.get_attribute("data-status") or ""
            result["message"] = (row.text_content() or "").strip()
            result["submitted"] = True
        except PWTimeout:
            result["status"] = "no_response"
    except Exception as exc:  # noqa: BLE001 - report, do not crash the batch
        result["status"] = f"error: {type(exc).__name__}: {exc}"[:200]
    finally:
        SHOTS.mkdir(parents=True, exist_ok=True)
        shot = SHOTS / f"{result['detected'] or 'site'}-{int(started)}.png"
        try:
            page.screenshot(path=str(shot), full_page=True)
            result["screenshot"] = str(shot.relative_to(SHOTS.parent.parent))
            result["shot_name"] = shot.name
        except Exception:
            pass
        result["ms"] = round((time.time() - started) * 1000)
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--sites", help="CSV of sites (url,provider,name,email,message)")
    parser.add_argument("--headed", action="store_true", help="show the browser")
    parser.add_argument("--json", action="store_true", help="print results as JSON")
    args = parser.parse_args()

    sites = load_sites(args.sites)
    # Test keys issue a constant token; clear the used-token store so each run submits cleanly.
    stats.init_db()
    stats.clear_used_tokens()
    results = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=not args.headed)
        page = browser.new_page()
        for site in sites:
            results.append(run_site(page, site))
        browser.close()

    # Persist the latest run so the dashboard can show it.
    SHOTS.mkdir(parents=True, exist_ok=True)
    (SHOTS / "latest.json").write_text(json.dumps({"ran_at": time.time(), "runs": results}, indent=2))

    if args.json:
        print(json.dumps(results, indent=2))
        return

    print(f"\nForm automation — {len(results)} site(s)\n" + "-" * 68)
    for r in results:
        mark = "PASS" if r["captcha_passed"] and r["status"] == "success" else "----"
        print(f"[{mark}] {r['url']}")
        print(f"       detected={r['detected']}  captcha_passed={r['captcha_passed']}  "
              f"submitted={r['submitted']}  status={r['status']}  {r['ms']}ms")
        if r["screenshot"]:
            print(f"       screenshot: {r['screenshot']}")
    passed = sum(r["captcha_passed"] and r["status"] == "success" for r in results)
    print("-" * 68 + f"\n{passed}/{len(results)} forms submitted with the CAPTCHA completed\n")


if __name__ == "__main__":
    main()
