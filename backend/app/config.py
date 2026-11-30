from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BACKEND_DIR / "data"
SAMPLES_DIR = DATA_DIR / "samples"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", extra="ignore")

    # Solver
    ocr_confidence_threshold: float = 0.60
    max_upload_bytes: int = 2 * 1024 * 1024

    # Provider keys (public test keys are listed in .env.example)
    recaptcha_site_key: str = ""
    recaptcha_secret_key: str = ""
    hcaptcha_site_key: str = ""
    hcaptcha_secret_key: str = ""
    turnstile_site_key: str = ""
    turnstile_secret_key: str = ""

    # Networking
    provider_timeout_seconds: float = 5.0

    # Storage
    database_path: str = str(DATA_DIR / "captcha.db")


@lru_cache
def get_settings() -> Settings:
    return Settings()
