"""Decides whether an uploaded image is a text CAPTCHA the solver supports.

Heuristics: a text CAPTCHA is a wide image with a handful of separate
character-sized blobs. Photos and grid challenges fail one of these checks.
"""

import cv2
import numpy as np

from app.solvers.ocr_solver import _decode

MIN_ASPECT, MAX_ASPECT = 1.5, 6.0
MIN_BLOBS, MAX_BLOBS = 3, 12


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
    _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    count, _, stats, _ = cv2.connectedComponentsWithStats(binary, connectivity=8)

    # Skip the background component and very small specks (noise)
    min_area = max(20, int(0.0008 * w * h))
    blobs = [s for s in stats[1:] if s[cv2.CC_STAT_AREA] >= min_area]
    if not (MIN_BLOBS <= len(blobs) <= MAX_BLOBS):
        return "unsupported", f"Found {len(blobs)} character-like regions; expected {MIN_BLOBS}-{MAX_BLOBS}"

    # Text blobs should be similar in height. Photos and grids are not.
    heights = np.array([s[cv2.CC_STAT_HEIGHT] for s in blobs], dtype=float)
    if heights.std() / heights.mean() > 0.6:
        return "unsupported", "Character regions have inconsistent sizes"

    return "text", "Single-line text CAPTCHA"
