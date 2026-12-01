import csv

from scripts.run_forms import expected_provider, is_owned_host, load_sites


def test_owned_host_gate():
    for url in ("http://localhost:8000/demo/recaptcha", "http://127.0.0.1:5000/", "https://app.localhost/x",
                "https://shop.test/contact"):
        assert is_owned_host(url) is True, url
    for url in ("https://www.pantone.com/contact-us", "https://wilton.com/contact-us/", "http://example.com"):
        assert is_owned_host(url) is False, url


def test_expected_provider_mapping():
    assert expected_provider("reCAPTCHA") == "recaptcha"
    assert expected_provider("invisible reCAPTCHA") == "recaptcha"
    assert expected_provider("hCaptcha") == "hcaptcha"
    assert expected_provider("Cloudflare Turnstile") == "turnstile"
    assert expected_provider("none") == ""
    assert expected_provider("") == ""


def test_load_sites_accepts_assessment_headers(tmp_path):
    p = tmp_path / "sites.csv"
    with open(p, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["Company", "Website", "City", "State", "Category", "Platform", "Captcha", "Contact Page"])
        w.writerow(["Acme", "https://acme.test", "NA", "NA", "General", "X", "reCAPTCHA", "https://acme.test/contact"])
    sites = load_sites(str(p))
    assert len(sites) == 1
    assert sites[0]["company"] == "Acme"
    assert sites[0]["expected"] == "recaptcha"
    assert sites[0]["url"] == "https://acme.test/contact"
