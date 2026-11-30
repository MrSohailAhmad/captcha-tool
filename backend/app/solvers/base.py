from dataclasses import dataclass
from typing import Protocol


@dataclass
class SolveResult:
    text: str
    confidence: float  # 0.0 - 1.0
    method: str
    duration_ms: float
    cost_usd: float = 0.0


class Solver(Protocol):
    name: str

    def solve(self, image_bytes: bytes) -> SolveResult: ...
