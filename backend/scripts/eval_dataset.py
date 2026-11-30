"""Measure solver accuracy on freshly generated synthetic CAPTCHAs.

Run from the backend folder:  .venv/bin/python scripts/eval_dataset.py --n 200
"""

import argparse
import io
import random
import sys
import time
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.generator import ALPHABET, add_distortion, render_captcha  # noqa: E402
from app.solvers.crnn_solver import CRNNSolver  # noqa: E402


def to_png(img) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--n", type=int, default=200)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--length", type=int, default=6)
    parser.add_argument("--stress", action="store_true", help="add blur and extra strokes")
    args = parser.parse_args()

    rng = random.Random(args.seed)
    solver = CRNNSolver()
    correct = 0
    durations = []
    bands = defaultdict(lambda: [0, 0])  # confidence band -> [count, correct]
    misses = []

    for _ in range(args.n):
        label = "".join(rng.choice(ALPHABET) for _ in range(args.length))
        img = render_captcha(label, rng)
        if args.stress:
            img = add_distortion(img, rng)
        png = to_png(img)
        result = solver.solve(png)
        durations.append(result.duration_ms)
        ok = result.text == label
        correct += ok
        band = f"{int(result.confidence * 10) / 10:.1f}"
        bands[band][0] += 1
        bands[band][1] += ok
        if not ok and len(misses) < 10:
            misses.append((label, result.text, result.confidence))

    print(f"Samples:          {args.n}")
    print(f"Exact-match acc:  {correct / args.n:.1%}")
    print(f"Avg time / solve: {sum(durations) / len(durations):.1f} ms")
    print("Confidence calibration (band -> count, accuracy):")
    for band in sorted(bands):
        cnt, ok = bands[band]
        print(f"  {band}: n={cnt:4d}  acc={ok / cnt:.1%}")
    if misses:
        print("Sample misses (label, predicted, confidence):")
        for m in misses:
            print("  ", m)


if __name__ == "__main__":
    t0 = time.time()
    main()
    print(f"Total eval time: {time.time() - t0:.1f}s")
