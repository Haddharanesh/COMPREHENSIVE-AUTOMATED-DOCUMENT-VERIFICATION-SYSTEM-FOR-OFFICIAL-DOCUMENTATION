"""Random Forest risk classification from combined analysis features."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np

logger = logging.getLogger(__name__)

MODEL_FILENAME = "risk_random_forest.joblib"
METRICS_FILENAME = "risk_rf_metrics.json"
FEATURE_NAMES = [
    "font_score",
    "layout_score",
    "colour_score",
    "texture_score",
    "ela_score",
    "cnn_manipulated_prob",
    "ocr_validation_score",
    "missing_field_ratio",
    "format_fail_flag",
    "date_fail_flag",
]


class RiskClassifier:
    """Random Forest risk classifier with honest unavailable state."""

    LABELS = ["Low Risk", "Medium Risk", "High Risk"]

    def __init__(self, models_dir: Path):
        self.models_dir = Path(models_dir)
        self.model_path = self.models_dir / MODEL_FILENAME
        self.metrics_path = self.models_dir / METRICS_FILENAME
        self._model = None
        self._available = False
        self._load()

    @property
    def available(self) -> bool:
        return self._available

    def _load(self) -> None:
        if not self.model_path.exists():
            logger.info("Risk RF model not found at %s", self.model_path)
            self._available = False
            return
        try:
            import joblib

            self._model = joblib.load(self.model_path)
            self._available = True
            logger.info("Risk RF model loaded")
        except Exception as exc:  # noqa: BLE001
            logger.error("Failed to load risk model: %s", exc)
            self._available = False

    @staticmethod
    def build_feature_vector(analysis: Dict[str, Any]) -> Dict[str, float]:
        features = analysis.get("features", {})
        ela = analysis.get("ela", {})
        cnn = analysis.get("cnn", {})
        validation = analysis.get("validation", {})

        fields = analysis.get("fields", {})
        total_fields = max(len(fields), 1)
        missing = sum(
            1
            for v in fields.values()
            if (isinstance(v, dict) and v.get("status") == "missing") or v in (None, "")
        )

        checks = validation.get("checks", [])
        format_fail = any(
            (not c.get("passed")) and str(c.get("check", "")).startswith("format:") for c in checks
        )
        date_fail = any(
            (not c.get("passed")) and str(c.get("check", "")).startswith("date:") for c in checks
        )

        cnn_prob = 0.0
        if cnn.get("available") and cnn.get("class_probabilities"):
            cnn_prob = float(cnn["class_probabilities"].get("manipulated_like", 0.0))

        return {
            "font_score": float(features.get("font_analysis", {}).get("score", 0.0)),
            "layout_score": float(features.get("layout_analysis", {}).get("score", 0.0)),
            "colour_score": float(features.get("colour_analysis", {}).get("score", 0.0)),
            "texture_score": float(features.get("texture_analysis", {}).get("score", 0.0)),
            "ela_score": float(ela.get("anomaly_score", 0.0)),
            "cnn_manipulated_prob": cnn_prob,
            "ocr_validation_score": float(validation.get("anomaly_score", 0.0)),
            "missing_field_ratio": float(missing / total_fields),
            "format_fail_flag": 1.0 if format_fail else 0.0,
            "date_fail_flag": 1.0 if date_fail else 0.0,
        }

    def predict(self, analysis: Dict[str, Any]) -> Dict[str, Any]:
        feature_map = self.build_feature_vector(analysis)
        findings = self._collect_findings(analysis, feature_map)

        if not self._available or self._model is None:
            # Deterministic heuristic fallback clearly labelled — not a trained model prediction
            heuristic_category, heuristic_score = self._heuristic(feature_map)
            return {
                "risk_category": heuristic_category,
                "model_confidence": None,
                "model_available": False,
                "status": "Model Not Available",
                "feature_scores": feature_map,
                "findings": findings,
                "explanation": (
                    f"Trained Random Forest model is not loaded. A transparent heuristic "
                    f"screening labelled the document as {heuristic_category} based on "
                    f"combined visual and validation indicators (composite score "
                    f"{heuristic_score:.2f}). This is not a trained ML prediction."
                ),
                "recommendations": (
                    "Train the risk model with labelled data: "
                    "python -m app.ml.train_risk_classifier. "
                    "Always perform manual review for high-stakes decisions."
                ),
                "metrics": self.get_metrics(),
                "note": "Model confidence is not a verified probability of authenticity.",
            }

        vector = np.array([[feature_map[name] for name in FEATURE_NAMES]], dtype=np.float64)
        pred = self._model.predict(vector)[0]
        proba = None
        confidence = None
        if hasattr(self._model, "predict_proba"):
            proba = self._model.predict_proba(vector)[0]
            confidence = float(np.max(proba))
            category = self.LABELS[int(pred)] if isinstance(pred, (int, np.integer)) else str(pred)
        else:
            category = str(pred)

        # Feature importances if available
        importances = {}
        if hasattr(self._model, "feature_importances_"):
            importances = {
                name: round(float(v), 4)
                for name, v in zip(FEATURE_NAMES, self._model.feature_importances_)
            }

        return {
            "risk_category": category,
            "model_confidence": round(confidence, 4) if confidence is not None else None,
            "model_available": True,
            "status": "ok",
            "class_probabilities": (
                {label: round(float(p), 4) for label, p in zip(self.LABELS, proba)}
                if proba is not None
                else None
            ),
            "feature_scores": feature_map,
            "feature_importances": importances,
            "findings": findings,
            "explanation": self._explain(category, feature_map, findings),
            "recommendations": self._recommendations(category),
            "metrics": self.get_metrics(),
            "note": "Model confidence is not a verified probability of authenticity.",
        }

    def _heuristic(self, features: Dict[str, float]) -> tuple[str, float]:
        weights = {
            "font_score": 0.1,
            "layout_score": 0.1,
            "colour_score": 0.1,
            "texture_score": 0.1,
            "ela_score": 0.2,
            "cnn_manipulated_prob": 0.15,
            "ocr_validation_score": 0.15,
            "missing_field_ratio": 0.05,
            "format_fail_flag": 0.03,
            "date_fail_flag": 0.02,
        }
        score = sum(features.get(k, 0.0) * w for k, w in weights.items())
        if score >= 0.55:
            return "High Risk", score
        if score >= 0.3:
            return "Medium Risk", score
        return "Low Risk", score

    def _collect_findings(self, analysis: Dict[str, Any], features: Dict[str, float]) -> Dict[str, Any]:
        warnings: List[str] = []
        for section in ("font_analysis", "layout_analysis", "colour_analysis", "texture_analysis"):
            warnings.extend(analysis.get("features", {}).get(section, {}).get("findings", []))
        warnings.extend(analysis.get("ela", {}).get("findings", []))
        warnings.extend(analysis.get("validation", {}).get("warnings", []))
        if analysis.get("cnn", {}).get("prediction") == "manipulated_like":
            warnings.append("CNN predicted manipulated-like characteristics.")
        indicators = [k for k, v in features.items() if v >= 0.4]
        return {
            "warning_indicators": warnings,
            "elevated_features": indicators,
        }

    def _explain(self, category: str, features: Dict[str, float], findings: Dict[str, Any]) -> str:
        top = sorted(features.items(), key=lambda x: x[1], reverse=True)[:3]
        top_str = ", ".join(f"{k}={v:.2f}" for k, v in top)
        warn_count = len(findings.get("warning_indicators", []))
        return (
            f"Classified as {category}. Top contributing feature scores: {top_str}. "
            f"{warn_count} warning indicator(s) identified. "
            "This is preliminary AI-assisted screening only."
        )

    def _recommendations(self, category: str) -> str:
        if category == "High Risk":
            return (
                "Escalate for thorough manual verification. Do not rely solely on this "
                "automated screening for acceptance decisions."
            )
        if category == "Medium Risk":
            return (
                "Perform additional manual review of flagged fields and visual anomalies "
                "before proceeding."
            )
        return (
            "Indicators appear lower risk; still apply standard manual checks for "
            "high-stakes use cases."
        )

    def get_metrics(self) -> Optional[Dict[str, Any]]:
        if not self.metrics_path.exists():
            return None
        try:
            return json.loads(self.metrics_path.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            return None
