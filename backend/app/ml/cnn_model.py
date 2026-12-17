"""CNN-based document image classification (PyTorch)."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any, Dict, Optional

import numpy as np

logger = logging.getLogger(__name__)

MODEL_FILENAME = "cnn_tampering.pt"
METRICS_FILENAME = "cnn_metrics.json"


class TamperingCNN:
    """Lightweight CNN for genuine vs manipulated document classification."""

    def __init__(self, models_dir: Path):
        self.models_dir = Path(models_dir)
        self.model_path = self.models_dir / MODEL_FILENAME
        self.metrics_path = self.models_dir / METRICS_FILENAME
        self._model = None
        self._device = "cpu"
        self._available = False
        self._load()

    @property
    def available(self) -> bool:
        return self._available

    def _build_model(self):
        import torch
        import torch.nn as nn

        class DocCNN(nn.Module):
            def __init__(self):
                super().__init__()
                self.features = nn.Sequential(
                    nn.Conv2d(3, 32, 3, padding=1),
                    nn.ReLU(inplace=True),
                    nn.MaxPool2d(2),
                    nn.Conv2d(32, 64, 3, padding=1),
                    nn.ReLU(inplace=True),
                    nn.MaxPool2d(2),
                    nn.Conv2d(64, 128, 3, padding=1),
                    nn.ReLU(inplace=True),
                    nn.AdaptiveAvgPool2d((4, 4)),
                )
                self.classifier = nn.Sequential(
                    nn.Flatten(),
                    nn.Linear(128 * 4 * 4, 128),
                    nn.ReLU(inplace=True),
                    nn.Dropout(0.3),
                    nn.Linear(128, 2),
                )

            def forward(self, x):
                return self.classifier(self.features(x))

        return DocCNN()

    def _load(self) -> None:
        if not self.model_path.exists():
            logger.info("CNN model not found at %s — placeholder status active", self.model_path)
            self._available = False
            return
        try:
            import torch

            self._device = "cuda" if torch.cuda.is_available() else "cpu"
            model = self._build_model()
            state = torch.load(self.model_path, map_location=self._device, weights_only=True)
            model.load_state_dict(state)
            model.to(self._device)
            model.eval()
            self._model = model
            self._available = True
            logger.info("CNN model loaded from %s", self.model_path)
        except Exception as exc:  # noqa: BLE001
            logger.error("Failed to load CNN model: %s", exc)
            self._available = False
            self._model = None

    def predict(self, image_path: Path) -> Dict[str, Any]:
        if not self._available or self._model is None:
            return {
                "status": "Model Not Available",
                "available": False,
                "prediction": None,
                "confidence": None,
                "class_probabilities": None,
                "metrics": self.get_metrics(),
                "instructions": (
                    "Train the CNN using: python -m app.ml.train_cnn "
                    "--genuine-dir datasets/genuine --manipulated-dir datasets/manipulated"
                ),
            }

        import torch
        from PIL import Image
        from torchvision import transforms

        transform = transforms.Compose(
            [
                transforms.Resize((224, 224)),
                transforms.ToTensor(),
                transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
            ]
        )
        image = Image.open(image_path).convert("RGB")
        tensor = transform(image).unsqueeze(0).to(self._device)

        with torch.no_grad():
            logits = self._model(tensor)
            probs = torch.softmax(logits, dim=1).cpu().numpy()[0]

        # Class 0 = genuine-like, Class 1 = manipulated-like
        pred_idx = int(np.argmax(probs))
        label = "manipulated_like" if pred_idx == 1 else "genuine_like"
        return {
            "status": "ok",
            "available": True,
            "prediction": label,
            "confidence": round(float(probs[pred_idx]), 4),
            "class_probabilities": {
                "genuine_like": round(float(probs[0]), 4),
                "manipulated_like": round(float(probs[1]), 4),
            },
            "metrics": self.get_metrics(),
            "note": "Model confidence is not a verified probability of authenticity.",
        }

    def get_metrics(self) -> Optional[Dict[str, Any]]:
        if not self.metrics_path.exists():
            return None
        try:
            return json.loads(self.metrics_path.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            return None
