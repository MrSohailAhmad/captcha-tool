"""Primary custom solver: the trained CRNN. Falls back to Tesseract when unsure."""

import threading
import time
from pathlib import Path

import torch

from app.solvers.base import SolveResult
from app.solvers.crnn import CRNN, ctc_greedy_decode, preprocess_bytes
from app.solvers.ocr_solver import OCRSolver

MODEL_PATH = Path(__file__).resolve().parents[2] / "models" / "crnn.pt"
FALLBACK_THRESHOLD = 0.60


class CRNNSolver:
    name = "custom-crnn"

    def __init__(self, model_path: Path = MODEL_PATH) -> None:
        self.model_path = model_path
        self._model: CRNN | None = None
        self._lock = threading.Lock()
        self._fallback = OCRSolver()

    @property
    def available(self) -> bool:
        return self.model_path.exists()

    def _load(self) -> CRNN:
        with self._lock:
            if self._model is None:
                model = CRNN()
                model.load_state_dict(torch.load(self.model_path, map_location="cpu"))
                model.eval()
                self._model = model
        return self._model

    @torch.no_grad()
    def solve(self, image_bytes: bytes) -> SolveResult:
        started = time.perf_counter()
        model = self._load()
        x = torch.from_numpy(preprocess_bytes(image_bytes)).unsqueeze(0)
        log_probs = model(x).log_softmax(-1)[0]
        text, confidence = ctc_greedy_decode(log_probs)
        method = self.name

        if confidence < FALLBACK_THRESHOLD:
            fallback = self._fallback.solve(image_bytes)
            if fallback.confidence > confidence:
                text, confidence = fallback.text, fallback.confidence
                method = f"{self.name}+{fallback.method}"

        duration_ms = (time.perf_counter() - started) * 1000
        return SolveResult(
            text=text,
            confidence=round(confidence, 3),
            method=method,
            duration_ms=round(duration_ms, 1),
            cost_usd=0.0,
        )
