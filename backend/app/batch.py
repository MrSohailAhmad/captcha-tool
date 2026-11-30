"""Batch accuracy evaluation over a labelled set of CAPTCHA images.

The set is either generated on the fly (fresh seeds, so it is unseen by the
model) or supplied as a ZIP of images whose file names carry the label, for
example `K7M2QX.png` or `K7M2QX_003.png`.
"""

import io
import random
import re
import time
import zipfile
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import PurePosixPath

from app.detector import detect
from app.generator import ALPHABET, add_distortion, render_captcha
from app.solvers.base import Solver

MAX_BATCH = 500
MAX_ZIP_BYTES = 20 * 1024 * 1024
MAX_MISSES = 8
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp"}
LABEL_RE = re.compile(r"^([A-Za-z0-9]+)")


@dataclass
class Item:
    name: str
    label: str
    image: bytes


def _png(img) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def generated_items(count: int, length: int = 6, distortion: bool = False, seed: int | None = None) -> list[Item]:
    rng = random.Random(seed)
    items = []
    for i in range(count):
        label = "".join(rng.choice(ALPHABET) for _ in range(length))
        img = render_captcha(label, rng)
        if distortion:
            img = add_distortion(img, rng)
        items.append(Item(name=f"generated-{i:03d}", label=label, image=_png(img)))
    return items


def zip_items(data: bytes) -> tuple[list[Item], list[str]]:
    """Read labelled images from a ZIP. Returns (items, skipped file names)."""
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as exc:
        raise ValueError("File is not a valid ZIP archive") from exc

    items: list[Item] = []
    skipped: list[str] = []
    budget = MAX_ZIP_BYTES
    for info in archive.infolist():
        path = PurePosixPath(info.filename)
        if info.is_dir() or path.name.startswith(".") or "__MACOSX" in path.parts:
            continue
        match = LABEL_RE.match(path.stem)
        if path.suffix.lower() not in IMAGE_SUFFIXES or not match:
            skipped.append(path.name)
            continue
        # Guard against zip bombs: count uncompressed size against a budget.
        budget -= info.file_size
        if budget < 0:
            raise ValueError("Archive contents are too large")
        if len(items) >= MAX_BATCH:
            raise ValueError(f"Archive has more than {MAX_BATCH} images")
        items.append(Item(name=path.name, label=match.group(1).upper(), image=archive.read(info)))

    if not items:
        raise ValueError("No labelled images found. Name each image after its answer, e.g. K7M2QX.png")
    return items, skipped


def _char_matches(expected: str, predicted: str) -> int:
    return sum(a == b for a, b in zip(expected, predicted))


def evaluate(items: Iterable[Item], solver: Solver) -> dict:
    """Run the detector and solver on every item.

    `accuracy` is the solver alone (every image is solved). `pipeline_accuracy`
    also requires the detector to accept the image, which is what /api/solve does.
    """
    started = time.perf_counter()
    total = correct = pipeline_correct = rejected = chars_total = chars_correct = 0
    durations: list[float] = []
    methods: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    bands: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    reject_reasons: dict[str, int] = defaultdict(int)
    misses: list[dict] = []

    for item in items:
        total += 1
        chars_total += len(item.label)
        challenge_type, reason = detect(item.image)
        accepted = challenge_type == "text"
        if not accepted:
            rejected += 1
            reject_reasons[reason.split(";")[0]] += 1

        try:
            result = solver.solve(item.image)
        except ValueError as exc:
            if len(misses) < MAX_MISSES:
                misses.append({"name": item.name, "expected": item.label, "predicted": None,
                               "confidence": None, "reason": str(exc)})
            continue

        ok = result.text == item.label
        correct += ok
        pipeline_correct += ok and accepted
        chars_correct += _char_matches(item.label, result.text)
        durations.append(result.duration_ms)
        methods[result.method][0] += 1
        methods[result.method][1] += ok
        band = f"{min(int(result.confidence * 10), 9) / 10:.1f}"
        bands[band][0] += 1
        bands[band][1] += ok
        if (not ok or not accepted) and len(misses) < MAX_MISSES:
            misses.append({
                "name": item.name,
                "expected": item.label,
                "predicted": result.text,
                "confidence": result.confidence,
                "reason": None if accepted else f"Detector rejected: {reason}",
            })

    durations.sort()
    p95 = durations[min(len(durations) - 1, int(0.95 * len(durations)))] if durations else 0.0

    def ratio(a: int, b: int) -> float:
        return round(a / b, 4) if b else 0.0

    return {
        "total": total,
        "correct": correct,
        "accuracy": ratio(correct, total),
        "pipeline_correct": pipeline_correct,
        "pipeline_accuracy": ratio(pipeline_correct, total),
        "detector_rejected": rejected,
        "reject_reasons": dict(sorted(reject_reasons.items(), key=lambda kv: -kv[1])),
        "char_accuracy": ratio(chars_correct, chars_total),
        "avg_duration_ms": round(sum(durations) / len(durations), 1) if durations else 0.0,
        "p95_duration_ms": round(p95, 1),
        "total_duration_ms": round((time.perf_counter() - started) * 1000, 1),
        "cost_usd": 0.0,
        "by_method": {m: {"total": t, "correct": c} for m, (t, c) in methods.items()},
        "calibration": [
            {"band": b, "total": t, "correct": c} for b, (t, c) in sorted(bands.items())
        ],
        "misses": misses,
    }
