"""Official siteverify endpoints for the supported CAPTCHA providers."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Provider:
    key: str
    label: str
    verify_url: str
    script_url: str
    site_key_env: str
    secret_key_env: str


PROVIDERS: dict[str, Provider] = {
    "recaptcha": Provider(
        key="recaptcha",
        label="Google reCAPTCHA",
        verify_url="https://www.google.com/recaptcha/api/siteverify",
        script_url="https://www.google.com/recaptcha/api.js?render=explicit",
        site_key_env="RECAPTCHA_SITE_KEY",
        secret_key_env="RECAPTCHA_SECRET_KEY",
    ),
    "hcaptcha": Provider(
        key="hcaptcha",
        label="hCaptcha",
        verify_url="https://api.hcaptcha.com/siteverify",
        script_url="https://js.hcaptcha.com/1/api.js?render=explicit",
        site_key_env="HCAPTCHA_SITE_KEY",
        secret_key_env="HCAPTCHA_SECRET_KEY",
    ),
    "turnstile": Provider(
        key="turnstile",
        label="Cloudflare Turnstile",
        verify_url="https://challenges.cloudflare.com/turnstile/v0/siteverify",
        script_url="https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit",
        site_key_env="TURNSTILE_SITE_KEY",
        secret_key_env="TURNSTILE_SECRET_KEY",
    ),
}
