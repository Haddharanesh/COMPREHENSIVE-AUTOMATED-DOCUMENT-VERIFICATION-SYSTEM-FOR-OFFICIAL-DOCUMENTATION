"""EasyOCR-based text extraction with document-type field parsing."""

from __future__ import annotations

import logging
import os
import re
import threading
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

_reader = None
_reader_lock = threading.Lock()


def _easyocr_model_dir() -> Path:
    module_path = os.environ.get("EASYOCR_MODULE_PATH")
    if module_path:
        return Path(module_path) / "model"
    return Path.home() / ".EasyOCR" / "model"


def _models_ready(model_dir: Path) -> bool:
    if not model_dir.exists():
        return False
    weights = list(model_dir.glob("*.pth"))
    return len(weights) >= 2


def _clear_corrupt_downloads(model_dir: Path) -> None:
    if not model_dir.exists():
        return
    for pattern in ("temp.zip", "*.zip", "*.part"):
        for path in model_dir.glob(pattern):
            try:
                path.unlink()
                logger.warning("Removed incomplete EasyOCR download: %s", path.name)
            except OSError as exc:
                logger.warning("Could not remove %s: %s", path, exc)


def _create_reader(languages: List[str], use_gpu: bool):
    import easyocr

    model_dir = _easyocr_model_dir()
    model_dir.mkdir(parents=True, exist_ok=True)
    download_enabled = not _models_ready(model_dir)
    return easyocr.Reader(
        languages,
        gpu=use_gpu,
        verbose=False,
        model_storage_directory=str(model_dir),
        download_enabled=download_enabled,
    )


def get_reader(languages: Optional[List[str]] = None, use_gpu: bool = False):
    """Lazy-load a single shared EasyOCR reader (heavy import)."""
    global _reader
    if _reader is not None:
        return _reader
    with _reader_lock:
        if _reader is not None:
            return _reader
        langs = languages or ["en"]
        try:
            _reader = _create_reader(langs, use_gpu)
            return _reader
        except Exception as first_exc:  # noqa: BLE001
            logger.error("EasyOCR initialization failed: %s", first_exc)
            _clear_corrupt_downloads(_easyocr_model_dir())
            try:
                _reader = _create_reader(langs, use_gpu)
                return _reader
            except Exception as exc:  # noqa: BLE001
                logger.error("EasyOCR initialization retry failed: %s", exc)
                return None


class OCRExtractor:
    """Extract and structure fields from identity documents."""

    AADHAAR_RE = re.compile(r"\b(\d{4}\s?\d{4}\s?\d{4})\b")
    PAN_RE = re.compile(r"\b([A-Z]{5}\d{4}[A-Z])\b")
    DOB_RE = re.compile(
        r"\b(\d{1,2}[-/\.]\d{1,2}[-/\.]\d{2,4}|\d{4})\b"
    )
    DL_RE = re.compile(r"\b([A-Z]{2}[-\s]?\d{2}[-\s]?\d{4}[-\s]?\d{7}|\d{2}/\d{4}/\d{5,10}|[A-Z]{2}\d{13})\b", re.I)

    def __init__(self, languages: Optional[List[str]] = None, use_gpu: bool = False):
        self.languages = languages or ["en"]
        self.use_gpu = use_gpu

    def extract(self, image_path: Path, document_type: str) -> Dict[str, Any]:
        reader = get_reader(self.languages, self.use_gpu)
        if reader is None:
            return {
                "engine": "unavailable",
                "extracted_text": "",
                "extracted_fields": self._empty_fields(document_type),
                "bounding_boxes": [],
                "status": "OCR engine unavailable. Install EasyOCR and model weights.",
                "note": "OCR extraction does not confirm document authenticity.",
            }

        try:
            results = reader.readtext(str(image_path))
        except Exception as exc:  # noqa: BLE001
            logger.exception("OCR failed")
            return {
                "engine": "easyocr",
                "extracted_text": "",
                "extracted_fields": self._empty_fields(document_type),
                "bounding_boxes": [],
                "status": f"OCR failed: {exc}",
                "note": "OCR extraction does not confirm document authenticity.",
            }

        boxes: List[Dict[str, Any]] = []
        lines: List[str] = []
        for bbox, text, conf in results:
            cleaned = (text or "").strip()
            if not cleaned:
                continue
            lines.append(cleaned)
            boxes.append(
                {
                    "text": cleaned,
                    "confidence": round(float(conf), 4),
                    "bbox": [[float(x), float(y)] for x, y in bbox],
                }
            )

        full_text = "\n".join(lines)
        fields = self._parse_fields(document_type, full_text, lines)

        return {
            "engine": "easyocr",
            "extracted_text": full_text,
            "extracted_fields": fields,
            "bounding_boxes": boxes,
            "status": "ok",
            "note": "OCR extraction does not confirm document authenticity.",
        }

    def _empty_fields(self, document_type: str) -> Dict[str, Any]:
        templates = {
            "aadhaar": {
                "name": None,
                "dob_or_yob": None,
                "gender": None,
                "aadhaar_number": None,
            },
            "pan": {
                "name": None,
                "father_name": None,
                "dob": None,
                "pan_number": None,
            },
            "driving_license": {
                "name": None,
                "dob": None,
                "license_number": None,
                "issue_date": None,
                "validity_date": None,
                "address": None,
            },
        }
        base = templates.get(document_type, {})
        return {
            key: {"value": value, "status": "missing" if value is None else "ok"}
            for key, value in base.items()
        }

    def _parse_fields(
        self, document_type: str, full_text: str, lines: List[str]
    ) -> Dict[str, Any]:
        fields = self._empty_fields(document_type)
        upper = full_text.upper()

        if document_type == "aadhaar":
            m = self.AADHAAR_RE.search(full_text.replace("\n", " "))
            if m:
                fields["aadhaar_number"] = {"value": m.group(1).replace(" ", ""), "status": "ok"}
            gender = None
            if re.search(r"\bMALE\b", upper) and not re.search(r"\bFEMALE\b", upper):
                gender = "Male"
            elif re.search(r"\bFEMALE\b", upper):
                gender = "Female"
            elif re.search(r"\bTRANSGENDER\b", upper):
                gender = "Transgender"
            if gender:
                fields["gender"] = {"value": gender, "status": "ok"}
            dob = self._find_dob(full_text)
            if dob:
                fields["dob_or_yob"] = {"value": dob, "status": "ok"}
            name = self._guess_name(lines, skip_keywords=["GOVERNMENT", "AADHAAR", "UIDAI", "INDIA"])
            if name:
                fields["name"] = {"value": name, "status": "ok"}

        elif document_type == "pan":
            m = self.PAN_RE.search(upper)
            if m:
                fields["pan_number"] = {"value": m.group(1), "status": "ok"}
            dob = self._find_dob(full_text)
            if dob:
                fields["dob"] = {"value": dob, "status": "ok"}
            name = self._guess_name(lines, skip_keywords=["INCOME", "TAX", "DEPARTMENT", "GOVT", "PAN"])
            if name:
                fields["name"] = {"value": name, "status": "ok"}
            father = self._find_labeled(lines, ["FATHER", "FATHER'S", "FATHERS"])
            if father:
                fields["father_name"] = {"value": father, "status": "ok"}

        elif document_type == "driving_license":
            m = self.DL_RE.search(upper.replace(" ", ""))
            if not m:
                m = self.DL_RE.search(upper)
            if m:
                fields["license_number"] = {"value": m.group(1).replace(" ", ""), "status": "ok"}
            dates = self.DOB_RE.findall(full_text)
            if dates:
                fields["dob"] = {"value": dates[0], "status": "ok"}
            if len(dates) > 1:
                fields["issue_date"] = {"value": dates[1], "status": "ok"}
            if len(dates) > 2:
                fields["validity_date"] = {"value": dates[2], "status": "ok"}
            name = self._guess_name(
                lines,
                skip_keywords=["DRIVING", "LICENCE", "LICENSE", "TRANSPORT", "INDIA", "UNION"],
            )
            if name:
                fields["name"] = {"value": name, "status": "ok"}
            address = self._find_labeled(lines, ["ADDRESS", "ADD"])
            if address:
                fields["address"] = {"value": address, "status": "ok"}

        for key, meta in fields.items():
            if meta.get("value") in (None, ""):
                fields[key] = {"value": None, "status": "missing"}

        return fields

    def _find_dob(self, text: str) -> Optional[str]:
        # Prefer labeled DOB
        labeled = re.search(
            r"(?:DOB|D\.O\.B|DATE OF BIRTH|YOB|YEAR OF BIRTH)\s*[:\-]?\s*(\d{1,2}[-/\.]\d{1,2}[-/\.]\d{2,4}|\d{4})",
            text,
            re.I,
        )
        if labeled:
            return labeled.group(1)
        m = self.DOB_RE.search(text)
        return m.group(1) if m else None

    def _guess_name(self, lines: List[str], skip_keywords: List[str]) -> Optional[str]:
        for line in lines:
            cleaned = line.strip()
            upper = cleaned.upper()
            if any(k in upper for k in skip_keywords):
                continue
            if re.search(r"\d", cleaned):
                continue
            if len(cleaned) < 3 or len(cleaned) > 60:
                continue
            words = cleaned.split()
            if 1 <= len(words) <= 5 and all(w.replace(".", "").isalpha() for w in words):
                return cleaned.title()
        return None

    def _find_labeled(self, lines: List[str], labels: List[str]) -> Optional[str]:
        for idx, line in enumerate(lines):
            upper = line.upper()
            if any(label in upper for label in labels):
                # Value may be on same or next line
                parts = re.split(r"[:\-]", line, maxsplit=1)
                if len(parts) == 2 and parts[1].strip():
                    return parts[1].strip().title()
                if idx + 1 < len(lines):
                    nxt = lines[idx + 1].strip()
                    if nxt and not any(l in nxt.upper() for l in labels):
                        return nxt.title()
        return None
