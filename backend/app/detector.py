"""Decides whether an uploaded image is a text CAPTCHA the solver supports.

A text CAPTCHA here is a wide image with a light background and a single row
of dark, similarly sized glyphs. The checks, in order:

1. Shape: the aspect ratio of a text strip.
2. Ink: a light background with a modest share of dark pixels. Noise, photos
   and dark images fail this.
3. Glyphs: after thin distracting strokes are removed, the remaining blobs
   must be character-sized, line-like rather than solid patches, and similar
   in height. Touching characters are allowed: a wide blob counts as several
   characters, so the estimated character count must be 3-12.
"""

import cv2
import numpy as np

from app.solvers.ocr_solver import _decode

MIN_ASPECT, MAX_ASPECT = 1.5, 6.0
MIN_CHARS, MAX_CHARS = 3, 12
MIN_INK, MAX_INK = 0.02, 0.35  # share of dark pixels after binarisation
MIN_BACKGROUND = 150  # median grey level; text CAPTCHAs sit on a light background
MAX_FILL = 0.75  # glyphs are strokes; solid patches (photos, tiles) fill their box
MIN_GLYPH_FILL = 0.15  # below this a blob is a distracting line, not a glyph
MAX_HEIGHT_SPREAD = 0.5  # std/mean of glyph heights
MAX_GLYPH_HEIGHT = 0.9  # a glyph never fills the whole image height


def _glyph_blobs(binary: np.ndarray) -> list[np.ndarray]:
    """Character-sized blobs, after opening away 1-2 px distracting strokes."""
    h, w = binary.shape
    opened = cv2.morphologyEx(binary, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3)))
    _, _, stats, _ = cv2.connectedComponentsWithStats(opened, connectivity=8)
    min_area = max(20, int(0.0015 * w * h))
    return [
        s for s in stats[1:]
        if s[cv2.CC_STAT_AREA] >= min_area
        and s[cv2.CC_STAT_HEIGHT] >= 0.15 * h
        # Thick lines that survive the opening are sparse in their box; glyphs fill at least ~20%.
        and s[cv2.CC_STAT_AREA] / (s[cv2.CC_STAT_WIDTH] * s[cv2.CC_STAT_HEIGHT]) >= MIN_GLYPH_FILL
    ]


def _estimate_chars(blobs: list[np.ndarray], typical_height: float) -> int:
    """Count characters, splitting wide blobs where touching glyphs merged."""
    glyph_width = 0.7 * typical_height
    return sum(max(1, round(s[cv2.CC_STAT_WIDTH] / glyph_width)) for s in blobs)


def detect(image_bytes: bytes) -> tuple[str, str]:
    """Return (challenge_type, reason). challenge_type is 'text' or 'unsupported'."""
    bgr = _decode(image_bytes)
    if bgr is None:
        return "unsupported", "File is not a readable image"

    h, w = bgr.shape[:2]
    aspect = w / h
    if not (MIN_ASPECT <= aspect <= MAX_ASPECT):
        return "unsupported", f"Aspect ratio {aspect:.2f} is not a text CAPTCHA shape"

    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    if np.median(gray) < MIN_BACKGROUND:
        return "unsupported", "Background is not light enough for a text CAPTCHA"

    _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    ink = np.count_nonzero(binary) / binary.size
    if not (MIN_INK <= ink <= MAX_INK):
        return "unsupported", f"Dark pixels cover {ink:.0%} of the image; expected {MIN_INK:.0%}-{MAX_INK:.0%}"

    blobs = _glyph_blobs(binary)
    if not blobs:
        return "unsupported", "No character-like regions found"

    heights = np.array([s[cv2.CC_STAT_HEIGHT] for s in blobs], dtype=float)
    if heights.max() > MAX_GLYPH_HEIGHT * h:
        return "unsupported", "A region fills the full image height, which text glyphs do not"

    # Only large blobs can be solid patches; a glyph clipped at the edge is a thin, dense sliver.
    large = [s for s in blobs if s[cv2.CC_STAT_WIDTH] >= 0.3 * h and s[cv2.CC_STAT_HEIGHT] >= 0.3 * h]
    fill = max((s[cv2.CC_STAT_AREA] / (s[cv2.CC_STAT_WIDTH] * s[cv2.CC_STAT_HEIGHT]) for s in large), default=0)
    if fill > MAX_FILL:
        return "unsupported", "Contains solid regions rather than character strokes"

    # Stroke fragments that survive the opening are much shorter than glyphs; leave them out.
    glyph_heights = heights[heights >= 0.5 * np.median(heights)]
    if glyph_heights.std() / glyph_heights.mean() > MAX_HEIGHT_SPREAD:
        return "unsupported", "Character regions have inconsistent sizes"

    chars = _estimate_chars(blobs, float(np.median(heights)))
    if not (MIN_CHARS <= chars <= MAX_CHARS):
        return "unsupported", f"Found about {chars} characters; expected {MIN_CHARS}-{MAX_CHARS}"

    return "text", "Single-line text CAPTCHA"
