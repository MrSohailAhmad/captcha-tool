"""Train the custom CRNN solver on synthetic CAPTCHAs.

Run from the backend folder:
    .venv/bin/python scripts/train_crnn.py --train 40000 --epochs 20

Writes models/crnn.pt. Labels come from the generator, so no real CAPTCHA
data is used.
"""

import argparse
import random
import sys
import time
from pathlib import Path

import numpy as np
import torch
from torch import nn

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.generator import ALPHABET, add_distortion, render_captcha  # noqa: E402
from app.solvers.crnn import CHAR_TO_IDX, CRNN, ctc_greedy_decode, preprocess_pil  # noqa: E402

MODEL_PATH = Path(__file__).resolve().parent.parent / "models" / "crnn.pt"
MIN_LEN, MAX_LEN = 4, 7


def make_dataset(n: int, rng: random.Random) -> tuple[np.ndarray, list[str]]:
    images, labels = [], []
    for _ in range(n):
        length = rng.randint(MIN_LEN, MAX_LEN)
        label = "".join(rng.choice(ALPHABET) for _ in range(length))
        img = render_captcha(label, rng)
        if rng.random() < 0.5:
            img = add_distortion(img, rng)
        images.append((preprocess_pil(img) * 255).astype(np.uint8))
        labels.append(label)
    return np.stack(images), labels


def batches(images: np.ndarray, labels: list[str], batch_size: int, shuffle: bool, rng: random.Random):
    idx = list(range(len(labels)))
    if shuffle:
        rng.shuffle(idx)
    for start in range(0, len(idx), batch_size):
        chunk = idx[start:start + batch_size]
        x = torch.from_numpy(images[chunk].astype(np.float32) / 255.0)
        targets = [CHAR_TO_IDX[c] for i in chunk for c in labels[i]]
        target_lengths = [len(labels[i]) for i in chunk]
        yield x, torch.tensor(targets, dtype=torch.long), torch.tensor(target_lengths, dtype=torch.long)


@torch.no_grad()
def evaluate(model: CRNN, images: np.ndarray, labels: list[str], device: torch.device) -> float:
    model.eval()
    correct = 0
    for start in range(0, len(labels), 256):
        x = torch.from_numpy(images[start:start + 256].astype(np.float32) / 255.0).to(device)
        logits = model(x).log_softmax(-1).cpu()
        for i in range(logits.shape[0]):
            text, _ = ctc_greedy_decode(logits[i])
            correct += text == labels[start + i]
    return correct / len(labels)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--train", type=int, default=40000)
    parser.add_argument("--val", type=int, default=1000)
    parser.add_argument("--epochs", type=int, default=20)
    parser.add_argument("--batch", type=int, default=64)
    parser.add_argument("--lr", type=float, default=1e-3)
    parser.add_argument("--seed", type=int, default=1234)
    args = parser.parse_args()

    rng = random.Random(args.seed)
    torch.manual_seed(args.seed)
    device = torch.device("mps" if torch.backends.mps.is_available() else "cpu")
    print(f"device: {device}")

    t0 = time.time()
    train_x, train_y = make_dataset(args.train, rng)
    val_x, val_y = make_dataset(args.val, random.Random(args.seed + 1))
    print(f"dataset ready in {time.time() - t0:.1f}s (train={len(train_y)}, val={len(val_y)})")

    model = CRNN().to(device)
    optimizer = torch.optim.Adam(model.parameters(), lr=args.lr)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=args.epochs)
    ctc = nn.CTCLoss(blank=0, zero_infinity=True)

    best = -1.0
    MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    for epoch in range(1, args.epochs + 1):
        model.train()
        epoch_start = time.time()
        total_loss, steps = 0.0, 0
        for x, targets, target_lengths in batches(train_x, train_y, args.batch, True, rng):
            x, targets = x.to(device), targets.to(device)
            logits = model(x).log_softmax(-1)              # N, T, C
            input_lengths = torch.full((logits.size(0),), logits.size(1), dtype=torch.long)
            loss = ctc(logits.permute(1, 0, 2), targets, input_lengths, target_lengths)
            optimizer.zero_grad()
            loss.backward()
            nn.utils.clip_grad_norm_(model.parameters(), 5.0)
            optimizer.step()
            total_loss += loss.item()
            steps += 1
        scheduler.step()

        acc = evaluate(model, val_x, val_y, device)
        print(f"epoch {epoch:2d} loss={total_loss / steps:.4f} val_exact={acc:.2%} "
              f"({time.time() - epoch_start:.0f}s)", flush=True)
        if acc > best:
            best = acc
            torch.save(model.state_dict(), MODEL_PATH)

    print(f"best val exact-match: {best:.2%}; saved to {MODEL_PATH}")


if __name__ == "__main__":
    main()
