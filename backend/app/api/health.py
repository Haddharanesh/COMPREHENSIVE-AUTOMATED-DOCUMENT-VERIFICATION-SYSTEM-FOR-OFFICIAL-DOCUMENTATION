"""Health check endpoint."""

from fastapi import APIRouter

from app.core.config import settings
from app.ml.cnn_model import TamperingCNN
from app.ml.risk_classifier import RiskClassifier

router = APIRouter()


@router.get("/health")
def health():
    cnn = TamperingCNN(settings.models_dir)
    risk = RiskClassifier(settings.models_dir)
    return {
        "status": "healthy",
        "cnn_model_available": cnn.available,
        "risk_model_available": risk.available,
        "disclaimer": (
            "Preliminary AI-assisted screening only — not official document verification."
        ),
    }
