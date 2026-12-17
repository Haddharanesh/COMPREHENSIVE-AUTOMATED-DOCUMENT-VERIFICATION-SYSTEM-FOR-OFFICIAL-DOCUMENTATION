"""Initial schema

Revision ID: 001
Revises:
Create Date: 2026-03-17
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    op.create_table(
        "documents",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("document_type", sa.String(50), nullable=False),
        sa.Column("original_filename", sa.String(255), nullable=False),
        sa.Column("file_path", sa.Text(), nullable=False),
        sa.Column("back_file_path", sa.Text(), nullable=True),
        sa.Column("processed_path", sa.Text(), nullable=True),
        sa.Column("ela_path", sa.Text(), nullable=True),
        sa.Column("upload_date", sa.DateTime(timezone=True), nullable=False),
        sa.Column("processing_status", sa.String(50), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
    )
    op.create_index("ix_documents_user_id", "documents", ["user_id"])
    op.create_index("ix_documents_document_type", "documents", ["document_type"])
    op.create_index("ix_documents_processing_status", "documents", ["processing_status"])

    op.create_table(
        "ocr_results",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("document_id", sa.Integer(), sa.ForeignKey("documents.id"), nullable=False),
        sa.Column("extracted_text", sa.Text(), nullable=False),
        sa.Column("extracted_fields", sa.JSON(), nullable=True),
        sa.Column("validation_results", sa.JSON(), nullable=True),
        sa.Column("bounding_boxes", sa.JSON(), nullable=True),
    )
    op.create_index("ix_ocr_results_document_id", "ocr_results", ["document_id"], unique=True)

    op.create_table(
        "image_analysis",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("document_id", sa.Integer(), sa.ForeignKey("documents.id"), nullable=False),
        sa.Column("font_analysis", sa.JSON(), nullable=True),
        sa.Column("layout_analysis", sa.JSON(), nullable=True),
        sa.Column("colour_analysis", sa.JSON(), nullable=True),
        sa.Column("texture_analysis", sa.JSON(), nullable=True),
        sa.Column("ela_results", sa.JSON(), nullable=True),
        sa.Column("cnn_results", sa.JSON(), nullable=True),
    )
    op.create_index("ix_image_analysis_document_id", "image_analysis", ["document_id"], unique=True)

    op.create_table(
        "risk_assessments",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("document_id", sa.Integer(), sa.ForeignKey("documents.id"), nullable=False),
        sa.Column("risk_category", sa.String(50), nullable=False),
        sa.Column("model_confidence", sa.Float(), nullable=True),
        sa.Column("model_available", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("feature_scores", sa.JSON(), nullable=True),
        sa.Column("findings", sa.JSON(), nullable=True),
        sa.Column("explanation", sa.String(2000), nullable=True),
        sa.Column("recommendations", sa.String(2000), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_risk_assessments_document_id", "risk_assessments", ["document_id"], unique=True)
    op.create_index("ix_risk_assessments_risk_category", "risk_assessments", ["risk_category"])


def downgrade() -> None:
    op.drop_table("risk_assessments")
    op.drop_table("image_analysis")
    op.drop_table("ocr_results")
    op.drop_table("documents")
    op.drop_table("users")
