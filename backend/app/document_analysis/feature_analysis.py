"""Font, layout, colour, and texture visual anomaly indicators."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List

import cv2
import numpy as np


class FeatureAnalyzer:
    """Produce visual anomaly indicators (not definitive forgery proof)."""

    def analyze(self, image_path: Path, bounding_boxes: List[Dict[str, Any]] | None = None) -> Dict[str, Any]:
        data = np.fromfile(str(image_path), dtype=np.uint8)
        image = cv2.imdecode(data, cv2.IMREAD_COLOR)
        if image is None:
            raise RuntimeError("Unable to load image for feature analysis")

        font = self._font_analysis(image, bounding_boxes or [])
        layout = self._layout_analysis(bounding_boxes or [], image.shape)
        colour = self._colour_analysis(image)
        texture = self._texture_analysis(image)

        return {
            "font_analysis": font,
            "layout_analysis": layout,
            "colour_analysis": colour,
            "texture_analysis": texture,
            "disclaimer": (
                "These scores are visual anomaly indicators rather than definitive "
                "proof of forgery."
            ),
        }

    def _font_analysis(self, image: np.ndarray, boxes: List[Dict[str, Any]]) -> Dict[str, Any]:
        findings: List[str] = []
        heights: List[float] = []
        widths: List[float] = []

        for box in boxes:
            bbox = box.get("bbox") or []
            if len(bbox) < 4:
                continue
            ys = [p[1] for p in bbox]
            xs = [p[0] for p in bbox]
            h = max(ys) - min(ys)
            w = max(xs) - min(xs)
            if h > 0:
                heights.append(h)
            if w > 0:
                widths.append(w)

        height_cv = float(np.std(heights) / (np.mean(heights) + 1e-6)) if heights else 0.0
        width_cv = float(np.std(widths) / (np.mean(widths) + 1e-6)) if widths else 0.0

        # Edge density variance as proxy for text-region consistency
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        edges = cv2.Canny(gray, 80, 160)
        h, w = edges.shape
        tile = 64
        densities = []
        for y in range(0, h - tile, tile):
            for x in range(0, w - tile, tile):
                patch = edges[y : y + tile, x : x + tile]
                densities.append(float(np.mean(patch > 0)))
        density_std = float(np.std(densities)) if densities else 0.0

        score = min(1.0, height_cv * 0.5 + width_cv * 0.2 + density_std * 2.0)
        if height_cv > 0.45:
            findings.append("Inconsistent text-region heights detected across OCR boxes.")
        if density_std > 0.12:
            findings.append("Unusual variation in local text/edge density.")
        if not findings:
            findings.append("Text-region metrics appear relatively consistent.")

        return {
            "score": round(score, 4),
            "height_coefficient_of_variation": round(height_cv, 4),
            "width_coefficient_of_variation": round(width_cv, 4),
            "edge_density_std": round(density_std, 4),
            "findings": findings,
        }

    def _layout_analysis(self, boxes: List[Dict[str, Any]], shape: tuple) -> Dict[str, Any]:
        findings: List[str] = []
        h, w = shape[:2]
        left_edges = []
        centers_y = []
        for box in boxes:
            bbox = box.get("bbox") or []
            if len(bbox) < 4:
                continue
            xs = [p[0] for p in bbox]
            ys = [p[1] for p in bbox]
            left_edges.append(min(xs))
            centers_y.append((min(ys) + max(ys)) / 2)

        left_std = float(np.std(left_edges)) if left_edges else 0.0
        # Check roughly sorted vertical spacing
        spacing_cv = 0.0
        if len(centers_y) >= 3:
            centers_y = sorted(centers_y)
            gaps = np.diff(centers_y)
            spacing_cv = float(np.std(gaps) / (np.mean(gaps) + 1e-6))

        alignment_score = min(1.0, (left_std / max(w, 1)) * 4.0 + spacing_cv * 0.3)
        if left_std > w * 0.08:
            findings.append("Text left-edge alignment shows unusual scatter.")
        if spacing_cv > 0.8:
            findings.append("Irregular vertical spacing between text regions.")
        if not findings:
            findings.append("Layout alignment appears within typical variance.")

        return {
            "score": round(alignment_score, 4),
            "left_edge_std": round(left_std, 3),
            "vertical_spacing_cv": round(spacing_cv, 4),
            "text_box_count": len(boxes),
            "findings": findings,
        }

    def _colour_analysis(self, image: np.ndarray) -> Dict[str, Any]:
        findings: List[str] = []
        hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
        lab = cv2.cvtColor(image, cv2.COLOR_BGR2LAB)

        h_std = float(np.std(hsv[:, :, 0]))
        s_std = float(np.std(hsv[:, :, 1]))
        a_std = float(np.std(lab[:, :, 1]))
        b_std = float(np.std(lab[:, :, 2]))

        # Local colour inconsistency via block-wise mean chroma
        h_img, w_img = image.shape[:2]
        tile = 80
        block_means = []
        for y in range(0, h_img - tile, tile):
            for x in range(0, w_img - tile, tile):
                block = hsv[y : y + tile, x : x + tile, 1]
                block_means.append(float(np.mean(block)))
        block_std = float(np.std(block_means)) if block_means else 0.0

        score = min(1.0, (s_std / 80.0) * 0.4 + (block_std / 40.0) * 0.6)
        if block_std > 25:
            findings.append("Inconsistent colour regions across document tiles.")
        if h_std > 45 and s_std > 50:
            findings.append("High hue/saturation variance — possible composite edits.")
        if not findings:
            findings.append("Colour distribution appears relatively uniform.")

        return {
            "score": round(score, 4),
            "hue_std": round(h_std, 3),
            "saturation_std": round(s_std, 3),
            "lab_a_std": round(a_std, 3),
            "lab_b_std": round(b_std, 3),
            "block_saturation_std": round(block_std, 3),
            "findings": findings,
        }

    def _texture_analysis(self, image: np.ndarray) -> Dict[str, Any]:
        findings: List[str] = []
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        # Laplacian variance for local sharpness inconsistencies
        lap = cv2.Laplacian(gray, cv2.CV_64F)
        lap_var = float(lap.var())

        h, w = gray.shape
        tile = 64
        local_vars = []
        for y in range(0, h - tile, tile):
            for x in range(0, w - tile, tile):
                patch = gray[y : y + tile, x : x + tile]
                local_vars.append(float(np.var(patch)))
        local_std = float(np.std(local_vars)) if local_vars else 0.0
        local_mean = float(np.mean(local_vars)) if local_vars else 0.0
        local_cv = local_std / (local_mean + 1e-6)

        score = min(1.0, local_cv * 0.5 + (0.0 if lap_var > 50 else (50 - lap_var) / 100))
        if local_cv > 1.2:
            findings.append("Unusual background texture variation across regions.")
        if lap_var < 20:
            findings.append("Overall texture appears unusually smooth (possible over-processing).")
        if not findings:
            findings.append("Texture patterns appear within expected variation.")

        return {
            "score": round(score, 4),
            "laplacian_variance": round(lap_var, 3),
            "local_variance_cv": round(float(local_cv), 4),
            "findings": findings,
        }
