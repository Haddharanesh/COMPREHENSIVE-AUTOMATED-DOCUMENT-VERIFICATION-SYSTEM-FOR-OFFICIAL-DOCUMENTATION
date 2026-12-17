"""OCR extraction results model."""

from sqlalchemy import ForeignKey, Integer, Text
from sqlalchemy.dialects.sqlite import JSON as SQLITE_JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import JSON

from app.core.database import Base


class OCRResult(Base):
    __tablename__ = "ocr_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    document_id: Mapped[int] = mapped_column(
        ForeignKey("documents.id"), unique=True, nullable=False, index=True
    )
    extracted_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    extracted_fields = mapped_column(JSON().with_variant(SQLITE_JSON(), "sqlite"), default=dict)
    validation_results = mapped_column(JSON().with_variant(SQLITE_JSON(), "sqlite"), default=dict)
    bounding_boxes = mapped_column(JSON().with_variant(SQLITE_JSON(), "sqlite"), default=list)

    document = relationship("Document", back_populates="ocr_result")
