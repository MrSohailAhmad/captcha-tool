import io
import random

import pytest

from app.generator import ALPHABET, render_captcha
from app.solvers.crnn_solver import MODEL_PATH, CRNNSolver


def _png(img) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


@pytest.mark.skipif(not MODEL_PATH.exists(), reason="models/crnn.pt not trained yet")
def test_crnn_accuracy_on_fresh_synthetic_set():
    rng = random.Random(99)
    solver = CRNNSolver()
    n, correct = 100, 0
    for _ in range(n):
        label = "".join(rng.choice(ALPHABET) for _ in range(6))
        result = solver.solve(_png(render_captcha(label, rng)))
        correct += result.text == label
    assert correct / n >= 0.90


@pytest.mark.skipif(not MODEL_PATH.exists(), reason="models/crnn.pt not trained yet")
def test_solve_returns_structured_result():
    img = render_captcha("H3KP2M", random.Random(3))
    result = CRNNSolver().solve(_png(img))
    assert result.method.startswith("custom-crnn")
    assert 0.0 <= result.confidence <= 1.0
    assert result.duration_ms >= 0
    assert result.cost_usd == 0.0
