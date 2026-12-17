"""Error Level Analysis (ELA) for compression anomaly visualization."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Dict, Tuple

import cv2
import numpy as np
from PIL import Image

logger = logging.getLogger(__name__)


class ErrorLevelAnalyzer:
    """Compute ELA heatmap indicating unusual JPEG compression differences."""

    def __init__(self, jpeg_quality: int = 90, scale: int = 15):
        self.jpeg_quality = jpeg_quality
        self.scale = scale

    def analyze(self, source_path: Path, output_path: Path) -> Dict[str, Any]:
        image = Image.open(source_path).convert("RGB")
        # Re-encode at consistent quality
        import io

        buffer = io.BytesIO()
        image.save(buffer, format="JPEG", quality=self.jpeg_quality)
        buffer.seek(0)
        recompressed = Image.open(buffer).convert("RGB")

        original_arr = np.asarray(image, dtype=np.float32)
        recompressed_arr = np.asarray(recompressed, dtype=np.float32)
        diff = np.abs(original_arr - recompressed_arr)
        ela = np.clip(diff * self.scale, 0, 255).astype(np.uint8)

        # Grayscale intensity for scoring
        gray = cv2.cvtColor(ela, cv2.COLOR_RGB2GRAY)
        mean_diff = float(np.mean(gray))
        std_diff = float(np.std(gray))
        max_diff = float(np.max(gray))
        high_energy_ratio = float(np.mean(gray > 40))

        # Heatmap visualization (JET colormap)
        heatmap = cv2.applyColorMap(gray, cv2.COLORMAP_JET)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        ok, encoded = cv2.imencode(".png", heatmap)
        if not ok:
            raise RuntimeError("Failed to encode ELA heatmap")
        encoded.tofile(str(output_path))

        # Heuristic anomaly score in [0, 1] — indicator only
        score = min(1.0, (mean_diff / 25.0) * 0.4 + high_energy_ratio * 0.6)

        findings = []
        if high_energy_ratio > 0.08:
            findings.append(
                "Elevated local compression differences detected — possible image editing indicator."
            )
        if std_diff > 20:
            findings.append("High variance in error levels across regions.")
        if not findings:
            findings.append("No strong compression anomalies detected by ELA.")

        return {
            "ela_path": str(output_path),
            "jpeg_quality": self.jpeg_quality,
            "mean_difference": round(mean_diff, 3),
            "std_difference": round(std_diff, 3),
            "max_difference": round(max_diff, 3),
            "high_energy_ratio": round(high_energy_ratio, 4),
            "anomaly_score": round(score, 4),
            "findings": findings,
            "note": (
                "ELA highlights unusual compression differences. It is a visual anomaly "
                "indicator, not definitive proof of forgery."
            ),
        }
