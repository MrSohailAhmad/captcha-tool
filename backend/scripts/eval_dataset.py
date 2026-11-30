"""Measure solver accuracy on freshly generated synthetic CAPTCHAs.

Same evaluation as the UI's batch view (app/batch.py). Run from the backend folder:
    .venv/bin/python scripts/eval_dataset.py --n 200 [--stress]
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.batch import evaluate, generated_items  # noqa: E402
from app.solvers.crnn_solver import CRNNSolver  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--n", type=int, default=200)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--length", type=int, default=6)
    parser.add_argument("--stress", action="store_true", help="add blur and extra strokes")
    args = parser.parse_args()

    items = generated_items(args.n, args.length, args.stress, args.seed)
    r = evaluate(items, CRNNSolver())

    print(f"Samples:          {r['total']}")
    print(f"Solver accuracy:  {r['accuracy']:.1%}  (every image solved)")
    print(f"Pipeline acc:     {r['pipeline_accuracy']:.1%}  (detector must accept, as /api/solve does)")
    print(f"Detector reject:  {r['detector_rejected']}  {r['reject_reasons']}")
    print(f"Character acc:    {r['char_accuracy']:.1%}")
    print(f"Avg time / solve: {r['avg_duration_ms']:.1f} ms  (p95 {r['p95_duration_ms']:.1f} ms)")
    print("Confidence calibration (band -> count, accuracy):")
    for b in r["calibration"]:
        print(f"  {b['band']}: n={b['total']:4d}  acc={b['correct'] / b['total']:.1%}")
    if r["misses"]:
        print("Sample misses (expected, predicted, confidence):")
        for m in r["misses"]:
            print("  ", (m["expected"], m["predicted"], m["confidence"]))
    print(f"Total eval time: {r['total_duration_ms'] / 1000:.1f}s")


if __name__ == "__main__":
    main()
