import io
import random

import numpy as np
from PIL import Image

from app.detector import detect
from app.generator import render_captcha


def _png(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_text_captcha_is_supported():
    img = render_captcha("K7MNPQ", random.Random(5))
    kind, _ = detect(_png(img))
    assert kind == "text"


def test_noise_image_is_unsupported():
    rng = np.random.default_rng(0)
    noise = Image.fromarray(rng.integers(0, 255, (120, 120, 3), dtype=np.uint8))
    kind, reason = detect(_png(noise))
    assert kind == "unsupported"
    assert reason


def test_unreadable_bytes_are_unsupported():
    kind, reason = detect(b"not an image")
    assert kind == "unsupported"
    assert "readable" in reason
