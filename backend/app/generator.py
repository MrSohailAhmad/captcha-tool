"""Generates synthetic text CAPTCHAs with known labels.

Used for the demo samples and for the accuracy evaluation. Images are created
locally, so no third-party challenge is involved.
"""

import json
import random
import string
import uuid
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from app.config import SAMPLES_DIR

# Ambiguous glyphs (0/O, 1/I/L) are left out, as is common for text CAPTCHAs.
ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
WIDTH, HEIGHT = 250, 90


@dataclass
class Sample:
    sample_id: str
    label: str
    path: Path


def _font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    try:
        return ImageFont.load_default(size=size)
    except TypeError:  # Pillow < 10.1 fallback
        return ImageFont.load_default()


def render_captcha(text: str, rng: random.Random) -> Image.Image:
    img = Image.new("RGB", (WIDTH, HEIGHT), (255, 255, 255))
    draw = ImageDraw.Draw(img)

    # Background speckle noise
    for _ in range(180):
        x, y = rng.randrange(WIDTH), rng.randrange(HEIGHT)
        shade = rng.randrange(190, 235)
        draw.point((x, y), fill=(shade, shade, shade))

    # Distracting strokes
    for _ in range(3):
        pts = [(rng.randrange(WIDTH), rng.randrange(HEIGHT)) for _ in range(2)]
        draw.line(pts, fill=(185, 185, 185), width=1)

    # Characters: individually rotated and jittered, then pasted onto the canvas
    x = 14
    for ch in text:
        font = _font(rng.randrange(32, 38))
        glyph = Image.new("RGBA", (48, 56), (0, 0, 0, 0))
        ImageDraw.Draw(glyph).text(
            (8, 4), ch, font=font, fill=(rng.randrange(0, 60), rng.randrange(0, 60), rng.randrange(0, 60), 255)
        )
        glyph = glyph.rotate(rng.uniform(-14, 14), resample=Image.BICUBIC, expand=False)
        y = rng.randrange(12, 22)
        img.paste(glyph, (x, y), glyph)
        x += rng.randrange(30, 35)

    # Foreground strokes that cross the text
    for _ in range(2):
        pts = [(rng.randrange(WIDTH), rng.randrange(HEIGHT)) for _ in range(2)]
        draw.line(pts, fill=(110, 110, 110), width=1)

    return img


def generate_sample(rng: random.Random | None = None, length: int = 6) -> Sample:
    rng = rng or random.Random()
    label = "".join(rng.choice(ALPHABET) for _ in range(length))
    sample_id = uuid.uuid4().hex[:12]

    SAMPLES_DIR.mkdir(parents=True, exist_ok=True)
    path = SAMPLES_DIR / f"{sample_id}.png"
    render_captcha(label, rng).save(path, format="PNG")
    (SAMPLES_DIR / f"{sample_id}.json").write_text(json.dumps({"label": label}))
    return Sample(sample_id=sample_id, label=label, path=path)


def load_label(sample_id: str) -> str | None:
    """Return the ground-truth label for a generated sample, or None if unknown."""
    if not all(c in string.hexdigits.lower() for c in sample_id) or not sample_id:
        return None
    meta = SAMPLES_DIR / f"{sample_id}.json"
    if not meta.exists():
        return None
    return json.loads(meta.read_text())["label"]


def add_distortion(img: Image.Image, rng: random.Random) -> Image.Image:
    """Extra blur and dark strokes. Applied to part of the training data so the
    model does not overfit to the clean rendering style."""
    from PIL import ImageFilter

    img = img.filter(ImageFilter.GaussianBlur(rng.uniform(0.3, 0.9)))
    draw = ImageDraw.Draw(img)
    for _ in range(rng.randrange(3, 8)):
        pts = [(rng.randrange(WIDTH), rng.randrange(HEIGHT)) for _ in range(2)]
        draw.line(pts, fill=(rng.randrange(40, 100),) * 3, width=rng.choice((1, 2)))
    return img
