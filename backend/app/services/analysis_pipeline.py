"""End-to-end document analysis pipeline."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Dict, Optional

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import mask_sensitive
from app.document_analysis.feature_analysis import FeatureAnalyzer
from app.document_analysis.validation import FieldValidator
from app.image_processing.ela import ErrorLevelAnalyzer
from app.image_processing.highlighter import RegionHighlighter
from app.image_processing.preprocessor import ImagePreprocessor
from app.ml.cnn_model import TamperingCNN
from app.ml.risk_classifier import RiskClassifier
from app.models.document import Document
from app.models.image_analysis import ImageAnalysis
from app.models.ocr_result import OCRResult
from app.models.risk_assessment import RiskAssessment
from app.ocr.extractor import OCRExtractor

logger = logging.getLogger(__name__)


class AnalysisPipeline:
    def __init__(self):
        self.preprocessor = ImagePreprocessor()
        self.ela = ErrorLevelAnalyzer()
        self.highlighter = RegionHighlighter()
        self.features = FeatureAnalyzer()
        self.validator = FieldValidator()
        self.ocr = OCRExtractor(
            languages=[x.strip() for x in settings.ocr_languages.split(",") if x.strip()],
            use_gpu=settings.use_gpu,
        )
        self.cnn = TamperingCNN(settings.models_dir)
        self.risk = RiskClassifier(settings.models_dir)

    def run(
        self,
        db: Session,
        document: Document,
        corrected_fields: Optional[Dict[str, Any]] = None,
    ) -> Document:
        document.processing_status = "processing"
        document.error_message = None
        db.commit()

        try:
            source = Path(document.file_path)
            processed_path = settings.processed_dir / f"{document.id}_processed.png"
            ela_path = settings.processed_dir / f"{document.id}_ela.png"
            ocr_path = settings.processed_dir / f"{document.id}_ocr.png"

            logger.info("Preprocessing document_id=%s", document.id)
            preprocess_meta = self.preprocessor.process(source, processed_path)
            document.processed_path = str(processed_path)

            # EasyOCR works on the colour/original page, not the thresholded preview.
            ocr_image = self.preprocessor.resize_keep_aspect(self.preprocessor.load_image(source))
            self.preprocessor.save_image(ocr_image, ocr_path)

            logger.info("Running ELA document_id=%s", document.id)
            ela_results = self.ela.analyze(source, ela_path)
            document.ela_path = str(ela_path)

            logger.info("Running OCR document_id=%s", document.id)
            ocr_raw = self.ocr.extract(ocr_path, document.document_type)
            fields = ocr_raw.get("extracted_fields", {})
            if corrected_fields:
                for key, value in corrected_fields.items():
                    if key in fields:
                        fields[key] = {
                            "value": value,
                            "status": "ok" if value not in (None, "") else "missing",
                            "corrected": True,
                        }
                    else:
                        fields[key] = {
                            "value": value,
                            "status": "ok" if value not in (None, "") else "missing",
                            "corrected": True,
                        }

            validation = self.validator.validate(document.document_type, fields)

            logger.info("Feature analysis document_id=%s", document.id)
            feature_results = self.features.analyze(
                ocr_path, ocr_raw.get("bounding_boxes") or []
            )

            highlight_path = settings.processed_dir / f"{document.id}_highlight.png"
            logger.info("Creating review highlights document_id=%s", document.id)
            highlight_meta = self.highlighter.create(
                ocr_path,
                highlight_path,
                bounding_boxes=ocr_raw.get("bounding_boxes") or [],
                ela_path=ela_path,
            )
            ela_results = {**ela_results, "highlight": highlight_meta}

            logger.info("CNN prediction document_id=%s", document.id)
            cnn_results = self.cnn.predict(source)

            analysis_bundle = {
                "features": feature_results,
                "ela": ela_results,
                "cnn": cnn_results,
                "validation": validation,
                "fields": fields,
                "preprocess": preprocess_meta,
            }
            risk_results = self.risk.predict(analysis_bundle)

            # Persist OCR (mask sensitive numbers in stored display helpers only at API layer)
            ocr_row = document.ocr_result or OCRResult(document_id=document.id)
            ocr_row.extracted_text = ocr_raw.get("extracted_text") or ""
            ocr_row.extracted_fields = fields
            ocr_row.validation_results = validation
            ocr_row.bounding_boxes = ocr_raw.get("bounding_boxes") or []
            if document.ocr_result is None:
                db.add(ocr_row)

            img_row = document.image_analysis or ImageAnalysis(document_id=document.id)
            img_row.font_analysis = feature_results.get("font_analysis", {})
            img_row.layout_analysis = feature_results.get("layout_analysis", {})
            img_row.colour_analysis = feature_results.get("colour_analysis", {})
            img_row.texture_analysis = feature_results.get("texture_analysis", {})
            img_row.ela_results = ela_results
            img_row.cnn_results = cnn_results
            if document.image_analysis is None:
                db.add(img_row)

            risk_row = document.risk_assessment or RiskAssessment(document_id=document.id)
            risk_row.risk_category = risk_results["risk_category"]
            risk_row.model_confidence = risk_results.get("model_confidence")
            risk_row.model_available = 1 if risk_results.get("model_available") else 0
            risk_row.feature_scores = risk_results.get("feature_scores") or {}
            risk_row.findings = risk_results.get("findings") or {}
            risk_row.explanation = risk_results.get("explanation")
            risk_row.recommendations = risk_results.get("recommendations")
            if document.risk_assessment is None:
                db.add(risk_row)

            document.processing_status = "completed"
            db.commit()
            db.refresh(document)
            logger.info(
                "Completed analysis document_id=%s risk=%s",
                document.id,
                risk_results["risk_category"],
            )
            return document
        except Exception as exc:  # noqa: BLE001
            logger.exception("Analysis failed for document_id=%s", document.id)
            document.processing_status = "failed"
            document.error_message = str(exc)
            db.commit()
            raise

    @staticmethod
    def mask_fields_for_response(fields: Dict[str, Any]) -> Dict[str, Any]:
        sensitive_keys = {"aadhaar_number", "pan_number", "license_number"}
        masked = {}
        for key, meta in (fields or {}).items():
            if isinstance(meta, dict):
                item = dict(meta)
                if key in sensitive_keys and item.get("value"):
                    item["value"] = mask_sensitive(str(item["value"]))
                    item["masked"] = True
                masked[key] = item
            else:
                masked[key] = meta
        return masked
