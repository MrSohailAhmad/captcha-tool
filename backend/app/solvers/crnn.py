"""Small CRNN (CNN + BiLSTM + CTC) for text CAPTCHAs.

Shared by the training script and the solver so preprocessing matches exactly.
"""

import io

import numpy as np
import torch
from PIL import Image
from torch import nn

from app.generator import ALPHABET

IMG_H, IMG_W = 64, 160
CHARSET = ALPHABET  # blank index is 0, characters start at 1
CHAR_TO_IDX = {c: i + 1 for i, c in enumerate(CHARSET)}
NUM_CLASSES = len(CHARSET) + 1


class CRNN(nn.Module):
    def __init__(self) -> None:
        super().__init__()

        def block(cin: int, cout: int, pool: tuple[int, int] | None) -> list[nn.Module]:
            layers: list[nn.Module] = [nn.Conv2d(cin, cout, 3, padding=1), nn.BatchNorm2d(cout), nn.ReLU()]
            if pool:
                layers.append(nn.MaxPool2d(pool))
            return layers

        self.cnn = nn.Sequential(
            *block(1, 32, (2, 2)),      # 32 x 80
            *block(32, 64, (2, 2)),     # 16 x 40
            *block(64, 128, None),
            *block(128, 128, (2, 1)),   # 8 x 40
            *block(128, 256, None),
            *block(256, 256, (2, 1)),   # 4 x 40
            nn.Conv2d(256, 256, (4, 1)),  # 1 x 40
            nn.ReLU(),
        )
        self.rnn = nn.LSTM(256, 128, bidirectional=True, batch_first=True)
        self.fc = nn.Linear(256, NUM_CLASSES)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        feats = self.cnn(x)                # N, C, 1, T
        feats = feats.squeeze(2).permute(0, 2, 1)  # N, T, C
        seq, _ = self.rnn(feats)
        return self.fc(seq)                # N, T, classes


def preprocess_pil(img: Image.Image) -> np.ndarray:
    """Grayscale, resize to model input, scale to [0, 1]. Returns (1, H, W) float32."""
    gray = img.convert("L").resize((IMG_W, IMG_H), Image.BILINEAR)
    arr = np.asarray(gray, dtype=np.float32) / 255.0
    return arr[None, :, :]


def preprocess_bytes(image_bytes: bytes) -> np.ndarray:
    return preprocess_pil(Image.open(io.BytesIO(image_bytes)))


def ctc_greedy_decode(log_probs: torch.Tensor) -> tuple[str, float]:
    """Greedy CTC decode for a single sequence. Returns (text, confidence).

    Confidence is the geometric-mean probability of the emitted characters,
    so a single doubtful character lowers the score noticeably.
    """
    probs = log_probs.exp()
    best = probs.argmax(dim=-1).tolist()
    best_p = probs.max(dim=-1).values.tolist()
    chars, picked = [], []
    prev = 0
    for idx, p in zip(best, best_p):
        if idx != 0 and idx != prev:
            chars.append(CHARSET[idx - 1])
            picked.append(p)
        prev = idx
    if not picked:
        return "", 0.0
    geo = float(np.exp(np.mean(np.log(np.clip(picked, 1e-9, 1.0)))))
    return "".join(chars), geo
