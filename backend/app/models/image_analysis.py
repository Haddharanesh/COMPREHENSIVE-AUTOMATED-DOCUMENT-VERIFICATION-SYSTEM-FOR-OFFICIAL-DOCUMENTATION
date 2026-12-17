"""Visual / tampering analysis results model."""

from sqlalchemy import ForeignKey, Integer
from sqlalchemy.dialects.sqlite import JSON as SQLITE_JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import JSON

from app.core.database import Base


class ImageAnalysis(Base):
    __tablename__ = "image_analysis"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    document_id: Mapped[int] = mapped_column(
        ForeignKey("documents.id"), unique=True, nullable=False, index=True
    )
    font_analysis = mapped_column(JSON().with_variant(SQLITE_JSON(), "sqlite"), default=dict)
    layout_analysis = mapped_column(JSON().with_variant(SQLITE_JSON(), "sqlite"), default=dict)
    colour_analysis = mapped_column(JSON().with_variant(SQLITE_JSON(), "sqlite"), default=dict)
    texture_analysis = mapped_column(JSON().with_variant(SQLITE_JSON(), "sqlite"), default=dict)
    ela_results = mapped_column(JSON().with_variant(SQLITE_JSON(), "sqlite"), default=dict)
    cnn_results = mapped_column(JSON().with_variant(SQLITE_JSON(), "sqlite"), default=dict)

    document = relationship("Document", back_populates="image_analysis")
