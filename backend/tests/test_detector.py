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


# Regression tests for the false rejections found by the batch evaluation:
# touching characters and distortion strokes used to fail the blob-count and height checks.

def test_generated_sets_are_accepted_including_distortion():
    from app.batch import generated_items

    for kwargs in ({"length": 6}, {"length": 6, "distortion": True}, {"length": 8, "distortion": True}):
        items = generated_items(60, seed=123, **kwargs)
        accepted = sum(detect(it.image)[0] == "text" for it in items)
        assert accepted >= 58, (kwargs, accepted)


def _wide_photo(seed: int) -> Image.Image:
    small = np.random.default_rng(seed).integers(0, 255, (6, 16, 3), dtype=np.uint8)
    return Image.fromarray(small).resize((320, 120), Image.BICUBIC)


def _image_grid(cols: int, rows: int) -> Image.Image:
    rng = np.random.default_rng(cols * rows)
    img = Image.new("RGB", (cols * 100, rows * 100), "white")
    for c in range(cols):
        for r in range(rows):
            tile = Image.fromarray(rng.integers(0, 255, (4, 4, 3), dtype=np.uint8)).resize((96, 96), Image.BICUBIC)
            img.paste(tile, (c * 100 + 2, r * 100 + 2))
    return img


def test_photo_grid_and_blank_images_are_unsupported():
    cases = {
        "wide noise": Image.fromarray(np.random.default_rng(2).integers(0, 255, (90, 250, 3), dtype=np.uint8)),
        "wide photo": _wide_photo(3),
        "4x2 image grid": _image_grid(4, 2),  # wide enough to pass the aspect check
        "blank": Image.new("RGB", (250, 90), "white"),
        "black": Image.new("RGB", (250, 90), "black"),
    }
    for name, img in cases.items():
        kind, reason = detect(_png(img))
        assert kind == "unsupported", name
        assert reason
