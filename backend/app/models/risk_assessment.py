"""Risk classification results model."""

from datetime import datetime, timezone

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String
from sqlalchemy.dialects.sqlite import JSON as SQLITE_JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import JSON

from app.core.database import Base


class RiskAssessment(Base):
    __tablename__ = "risk_assessments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    document_id: Mapped[int] = mapped_column(
        ForeignKey("documents.id"), unique=True, nullable=False, index=True
    )
    risk_category: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    model_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    model_available: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    feature_scores = mapped_column(JSON().with_variant(SQLITE_JSON(), "sqlite"), default=dict)
    findings = mapped_column(JSON().with_variant(SQLITE_JSON(), "sqlite"), default=dict)
    explanation: Mapped[str | None] = mapped_column(String(2000), nullable=True)
    recommendations: Mapped[str | None] = mapped_column(String(2000), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    document = relationship("Document", back_populates="risk_assessment")
