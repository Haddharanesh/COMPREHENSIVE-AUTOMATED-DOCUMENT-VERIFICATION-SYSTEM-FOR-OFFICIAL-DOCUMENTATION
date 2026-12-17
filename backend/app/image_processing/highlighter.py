"""Draw OCR and suspicious-region highlights for human review."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List

import cv2
import numpy as np


class RegionHighlighter:
    """Overlay OCR boxes and ELA hotspots onto the document image."""

    def create(
        self,
        source_path: Path,
        output_path: Path,
        bounding_boxes: List[Dict[str, Any]] | None = None,
        ela_path: Path | None = None,
    ) -> Dict[str, Any]:
        data = np.fromfile(str(source_path), dtype=np.uint8)
        image = cv2.imdecode(data, cv2.IMREAD_COLOR)
        if image is None:
            raise RuntimeError("Unable to load image for highlighting")

        overlay = image.copy()
        ocr_count = 0
        hotspot_count = 0

        # OCR field regions (violet boxes)
        for box in bounding_boxes or []:
            bbox = box.get("bbox") or []
            if len(bbox) < 4:
                continue
            pts = np.array(bbox, dtype=np.int32)
            cv2.polylines(overlay, [pts], True, (180, 60, 160), 2)
            conf = box.get("confidence")
            label = str(box.get("text") or "")[:28]
            x = int(min(p[0] for p in bbox))
            y = max(12, int(min(p[1] for p in bbox)) - 6)
            caption = label if conf is None else f"{label} ({float(conf):.2f})"
            cv2.putText(
                overlay,
                caption,
                (x, y),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.4,
                (120, 40, 140),
                1,
                cv2.LINE_AA,
            )
            ocr_count += 1

        # Suspicious ELA hotspots (amber rectangles)
        if ela_path and Path(ela_path).exists():
            ela_data = np.fromfile(str(ela_path), dtype=np.uint8)
            ela_img = cv2.imdecode(ela_data, cv2.IMREAD_COLOR)
            if ela_img is not None:
                if ela_img.shape[:2] != image.shape[:2]:
                    ela_img = cv2.resize(ela_img, (image.shape[1], image.shape[0]))
                gray = cv2.cvtColor(ela_img, cv2.COLOR_BGR2GRAY)
                # High-energy regions from heatmap luminance
                _, mask = cv2.threshold(gray, 140, 255, cv2.THRESH_BINARY)
                mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))
                contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
                area_min = (image.shape[0] * image.shape[1]) * 0.002
                for contour in contours:
                    if cv2.contourArea(contour) < area_min:
                        continue
                    x, y, w, h = cv2.boundingRect(contour)
                    cv2.rectangle(overlay, (x, y), (x + w, y + h), (0, 165, 255), 2)
                    cv2.putText(
                        overlay,
                        "suspect",
                        (x, max(14, y - 6)),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.45,
                        (0, 140, 255),
                        1,
                        cv2.LINE_AA,
                    )
                    hotspot_count += 1

        blended = cv2.addWeighted(overlay, 0.85, image, 0.15, 0)
        # Legend strip
        cv2.rectangle(blended, (8, 8), (250, 52), (255, 255, 255), -1)
        cv2.putText(blended, "Violet: OCR regions", (16, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (160, 50, 140), 1)
        cv2.putText(blended, "Amber: suspicious zones", (16, 46), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 140, 255), 1)

        output_path.parent.mkdir(parents=True, exist_ok=True)
        ok, encoded = cv2.imencode(".png", blended)
        if not ok:
            raise RuntimeError("Failed to encode highlight image")
        encoded.tofile(str(output_path))

        return {
            "highlight_path": str(output_path),
            "ocr_regions": ocr_count,
            "suspicious_regions": hotspot_count,
            "note": "Highlighted regions support human review and are not definitive forgery proof.",
        }
