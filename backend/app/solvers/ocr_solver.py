"""Custom solver: classical computer vision preprocessing + Tesseract OCR.

Several preprocessing variants are tried and the most confident reading wins.
Confidence is the mean Tesseract word confidence, scaled to 0-1.
"""

import time

import cv2
import numpy as np
import pytesseract

from app.solvers.base import SolveResult

ALLOWED = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
MIN_LEN, MAX_LEN = 4, 8


def _decode(image_bytes: bytes) -> np.ndarray | None:
    arr = np.frombuffer(image_bytes, dtype=np.uint8)
    return cv2.imdecode(arr, cv2.IMREAD_COLOR)


def _variants(bgr: np.ndarray):
    """Yield binarised images from several cleanup strategies.

    Text strokes are usually darker than the background and the distracting
    lines, so fixed darkness thresholds are tried alongside Otsu.
    """
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    for scale in (3,):
        big = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
        blur = cv2.medianBlur(big, 3)
        _, otsu = cv2.threshold(blur, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        yield "otsu", otsu
        for level in (70, 100, 130):
            _, fixed = cv2.threshold(blur, level, 255, cv2.THRESH_BINARY)
            yield f"fixed-{level}", fixed
            # Thin dark strokes: open the inverted mask (ink as foreground), then flip back
            ink = 255 - fixed
            cleaned = cv2.morphologyEx(ink, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
            yield f"fixed-{level}-open", 255 - cleaned


def _read(img: np.ndarray, psm: int) -> tuple[str, float]:
    config = f"--psm {psm} -c tessedit_char_whitelist={ALLOWED}"
    data = pytesseract.image_to_data(img, config=config, output_type=pytesseract.Output.DICT)
    chars, confs = [], []
    for text, conf in zip(data["text"], data["conf"]):
        text = text.strip()
        if text and float(conf) >= 0:
            chars.append(text)
            confs.append(float(conf))
    text = "".join(chars).upper().replace(" ", "")
    text = "".join(c for c in text if c in ALLOWED)
    conf = (sum(confs) / len(confs) / 100.0) if confs else 0.0
    return text, conf


class OCRSolver:
    name = "custom-ocr"

    def solve(self, image_bytes: bytes) -> SolveResult:
        started = time.perf_counter()
        bgr = _decode(image_bytes)
        if bgr is None:
            raise ValueError("Could not decode image")

        best_text, best_conf = "", 0.0
        for _, variant in _variants(bgr):
            for psm in (7, 8):
                text, conf = _read(variant, psm)
                if not (MIN_LEN <= len(text) <= MAX_LEN):
                    continue
                if conf > best_conf:
                    best_text, best_conf = text, conf

        duration_ms = (time.perf_counter() - started) * 1000
        return SolveResult(
            text=best_text,
            confidence=round(best_conf, 3),
            method=self.name,
            duration_ms=round(duration_ms, 1),
            cost_usd=0.0,
        )
