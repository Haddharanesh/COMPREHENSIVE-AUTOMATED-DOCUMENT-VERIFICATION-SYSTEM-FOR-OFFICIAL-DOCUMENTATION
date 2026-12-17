"""OpenCV / Pillow image preprocessing pipeline."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Dict, Tuple

import cv2
import numpy as np
from PIL import Image

logger = logging.getLogger(__name__)


class ImagePreprocessor:
    """Preprocess document images for OCR and visual analysis."""

    TARGET_MAX_DIM = 1600

    def load_image(self, path: Path) -> np.ndarray:
        data = np.fromfile(str(path), dtype=np.uint8)
        image = cv2.imdecode(data, cv2.IMREAD_COLOR)
        if image is None:
            # Fallback via Pillow for exotic encodings
            pil = Image.open(path).convert("RGB")
            image = cv2.cvtColor(np.array(pil), cv2.COLOR_RGB2BGR)
        return image

    def save_image(self, image: np.ndarray, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        ext = path.suffix.lower() or ".png"
        ok, encoded = cv2.imencode(ext if ext in {".png", ".jpg", ".jpeg"} else ".png", image)
        if not ok:
            raise RuntimeError(f"Failed to encode image for {path}")
        encoded.tofile(str(path))

    def to_grayscale(self, image: np.ndarray) -> np.ndarray:
        if len(image.shape) == 2:
            return image
        return cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

    def remove_noise(self, gray: np.ndarray) -> np.ndarray:
        denoised = cv2.fastNlMeansDenoising(gray, None, h=10, templateWindowSize=7, searchWindowSize=21)
        blurred = cv2.GaussianBlur(denoised, (3, 3), 0)
        return cv2.medianBlur(blurred, 3)

    def enhance(self, gray: np.ndarray) -> np.ndarray:
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        enhanced = clahe.apply(gray)
        # Soft adaptive threshold preview (kept as 8-bit for visualization)
        binary = cv2.adaptiveThreshold(
            enhanced, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 31, 11
        )
        blended = cv2.addWeighted(enhanced, 0.7, binary, 0.3, 0)
        return blended

    def resize_keep_aspect(self, image: np.ndarray, max_dim: int | None = None) -> np.ndarray:
        max_dim = max_dim or self.TARGET_MAX_DIM
        h, w = image.shape[:2]
        longest = max(h, w)
        if longest <= max_dim:
            return image
        scale = max_dim / float(longest)
        new_w = max(1, int(w * scale))
        new_h = max(1, int(h * scale))
        return cv2.resize(image, (new_w, new_h), interpolation=cv2.INTER_AREA)

    def align_document(self, image: np.ndarray) -> Tuple[np.ndarray, Dict[str, Any]]:
        """Attempt document boundary detection and perspective correction."""
        meta: Dict[str, Any] = {"aligned": False, "rotation_degrees": 0.0}
        try:
            gray = self.to_grayscale(image)
            edges = cv2.Canny(gray, 50, 150)
            edges = cv2.dilate(edges, np.ones((3, 3), np.uint8), iterations=1)
            contours, _ = cv2.findContours(edges, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
            contours = sorted(contours, key=cv2.contourArea, reverse=True)[:10]

            document_contour = None
            for contour in contours:
                peri = cv2.arcLength(contour, True)
                approx = cv2.approxPolyDP(contour, 0.02 * peri, True)
                if len(approx) == 4 and cv2.contourArea(approx) > (image.shape[0] * image.shape[1] * 0.15):
                    document_contour = approx
                    break

            if document_contour is None:
                # Fallback: deskew via minAreaRect on largest contour
                if contours:
                    rect = cv2.minAreaRect(contours[0])
                    angle = rect[-1]
                    if angle < -45:
                        angle = 90 + angle
                    if abs(angle) > 0.5 and abs(angle) < 15:
                        rotated = self._rotate(image, angle)
                        meta.update({"aligned": True, "rotation_degrees": float(angle), "method": "deskew"})
                        return rotated, meta
                return image, meta

            pts = document_contour.reshape(4, 2).astype(np.float32)
            ordered = self._order_points(pts)
            warped = self._four_point_transform(image, ordered)
            meta.update({"aligned": True, "method": "perspective"})
            return warped, meta
        except Exception as exc:  # noqa: BLE001
            logger.warning("Document alignment skipped: %s", exc)
            return image, meta

    def process(self, source_path: Path, output_path: Path) -> Dict[str, Any]:
        original = self.load_image(source_path)
        original = self.resize_keep_aspect(original)
        aligned, align_meta = self.align_document(original)
        gray = self.to_grayscale(aligned)
        denoised = self.remove_noise(gray)
        enhanced = self.enhance(denoised)
        # Persist processed as BGR for preview consistency
        processed_bgr = cv2.cvtColor(enhanced, cv2.COLOR_GRAY2BGR)
        self.save_image(processed_bgr, output_path)

        return {
            "processed_path": str(output_path),
            "original_shape": list(original.shape),
            "processed_shape": list(processed_bgr.shape),
            "alignment": align_meta,
            "steps": [
                "resize",
                "align",
                "grayscale",
                "denoise",
                "clahe_enhance",
                "adaptive_threshold_blend",
            ],
        }

    @staticmethod
    def _order_points(pts: np.ndarray) -> np.ndarray:
        rect = np.zeros((4, 2), dtype=np.float32)
        s = pts.sum(axis=1)
        rect[0] = pts[np.argmin(s)]
        rect[2] = pts[np.argmax(s)]
        diff = np.diff(pts, axis=1)
        rect[1] = pts[np.argmin(diff)]
        rect[3] = pts[np.argmax(diff)]
        return rect

    @staticmethod
    def _four_point_transform(image: np.ndarray, pts: np.ndarray) -> np.ndarray:
        (tl, tr, br, bl) = pts
        width_a = np.linalg.norm(br - bl)
        width_b = np.linalg.norm(tr - tl)
        max_width = int(max(width_a, width_b))
        height_a = np.linalg.norm(tr - br)
        height_b = np.linalg.norm(tl - bl)
        max_height = int(max(height_a, height_b))
        dst = np.array(
            [[0, 0], [max_width - 1, 0], [max_width - 1, max_height - 1], [0, max_height - 1]],
            dtype=np.float32,
        )
        matrix = cv2.getPerspectiveTransform(pts, dst)
        return cv2.warpPerspective(image, matrix, (max_width, max_height))

    @staticmethod
    def _rotate(image: np.ndarray, angle: float) -> np.ndarray:
        h, w = image.shape[:2]
        center = (w // 2, h // 2)
        matrix = cv2.getRotationMatrix2D(center, angle, 1.0)
        return cv2.warpAffine(image, matrix, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
