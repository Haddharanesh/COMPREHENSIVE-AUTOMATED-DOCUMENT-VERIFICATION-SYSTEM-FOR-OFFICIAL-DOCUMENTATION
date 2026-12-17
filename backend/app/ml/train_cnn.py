"""Train CNN tampering classifier on labelled genuine/manipulated images.

Usage:
  python -m app.ml.train_cnn \\
    --genuine-dir datasets/genuine \\
    --manipulated-dir datasets/manipulated \\
    --output-dir trained_models
"""

from __future__ import annotations

import argparse
import json
import random
from pathlib import Path

import numpy as np


def main() -> None:
    parser = argparse.ArgumentParser(description="Train document tampering CNN")
    parser.add_argument("--genuine-dir", type=Path, required=True)
    parser.add_argument("--manipulated-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, default=Path("trained_models"))
    parser.add_argument("--epochs", type=int, default=10)
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    import torch
    import torch.nn as nn
    from PIL import Image
    from sklearn.metrics import (
        classification_report,
        confusion_matrix,
        f1_score,
        precision_score,
        recall_score,
    )
    from torch.utils.data import DataLoader, Dataset
    from torchvision import transforms

    from app.ml.cnn_model import METRICS_FILENAME, MODEL_FILENAME, TamperingCNN

    random.seed(args.seed)
    np.random.seed(args.seed)
    torch.manual_seed(args.seed)

    exts = {".jpg", ".jpeg", ".png"}
    genuine = [p for p in args.genuine_dir.rglob("*") if p.suffix.lower() in exts]
    manipulated = [p for p in args.manipulated_dir.rglob("*") if p.suffix.lower() in exts]
    if len(genuine) < 5 or len(manipulated) < 5:
        raise SystemExit(
            "Need at least 5 images in each of genuine and manipulated directories. "
            f"Found genuine={len(genuine)}, manipulated={len(manipulated)}."
        )

    samples = [(p, 0) for p in genuine] + [(p, 1) for p in manipulated]
    random.shuffle(samples)
    split = int(len(samples) * 0.8)
    train_samples, test_samples = samples[:split], samples[split:]

    transform = transforms.Compose(
        [
            transforms.Resize((224, 224)),
            transforms.ToTensor(),
            transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
        ]
    )

    class DocDataset(Dataset):
        def __init__(self, items):
            self.items = items

        def __len__(self):
            return len(self.items)

        def __getitem__(self, idx):
            path, label = self.items[idx]
            img = Image.open(path).convert("RGB")
            return transform(img), label

    train_loader = DataLoader(DocDataset(train_samples), batch_size=args.batch_size, shuffle=True)
    test_loader = DataLoader(DocDataset(test_samples), batch_size=args.batch_size)

    device = "cuda" if torch.cuda.is_available() else "cpu"
    model = TamperingCNN(args.output_dir)._build_model().to(device)
    criterion = nn.CrossEntropyLoss()
    optimizer = torch.optim.Adam(model.parameters(), lr=1e-3)

    for epoch in range(args.epochs):
        model.train()
        total_loss = 0.0
        for xb, yb in train_loader:
            xb, yb = xb.to(device), yb.to(device)
            optimizer.zero_grad()
            logits = model(xb)
            loss = criterion(logits, yb)
            loss.backward()
            optimizer.step()
            total_loss += float(loss.item())
        print(f"Epoch {epoch + 1}/{args.epochs} loss={total_loss / max(len(train_loader), 1):.4f}")

    model.eval()
    y_true, y_pred = [], []
    with torch.no_grad():
        for xb, yb in test_loader:
            xb = xb.to(device)
            preds = torch.argmax(model(xb), dim=1).cpu().numpy().tolist()
            y_pred.extend(preds)
            y_true.extend(yb.numpy().tolist())

    metrics = {
        "precision": float(precision_score(y_true, y_pred, average="weighted", zero_division=0)),
        "recall": float(recall_score(y_true, y_pred, average="weighted", zero_division=0)),
        "f1_score": float(f1_score(y_true, y_pred, average="weighted", zero_division=0)),
        "confusion_matrix": confusion_matrix(y_true, y_pred).tolist(),
        "classification_report": classification_report(
            y_true, y_pred, target_names=["genuine_like", "manipulated_like"], zero_division=0
        ),
        "train_size": len(train_samples),
        "test_size": len(test_samples),
        "epochs": args.epochs,
    }

    args.output_dir.mkdir(parents=True, exist_ok=True)
    torch.save(model.state_dict(), args.output_dir / MODEL_FILENAME)
    (args.output_dir / METRICS_FILENAME).write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    print(f"Saved model to {args.output_dir / MODEL_FILENAME}")
    print(json.dumps({k: metrics[k] for k in ('precision', 'recall', 'f1_score', 'confusion_matrix')}, indent=2))


if __name__ == "__main__":
    main()
