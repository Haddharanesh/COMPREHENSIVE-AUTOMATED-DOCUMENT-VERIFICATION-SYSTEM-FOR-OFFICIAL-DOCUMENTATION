"""Document upload, analysis, history, and report endpoints."""

from __future__ import annotations

import logging
import threading
from pathlib import Path
from typing import Optional

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    Form,
    HTTPException,
    UploadFile,
    status,
)
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import SessionLocal, get_db
from app.core.deps import get_current_user
from app.models.document import Document
from app.models.user import User
from app.reports.generator import ReportGenerator
from app.schemas.document import (
    AnalyzeRequest,
    DocumentDetail,
    DocumentHistoryItem,
    DocumentHistoryResponse,
    DocumentUploadResponse,
    FieldCorrectionRequest,
    ImageAnalysisOut,
    OCRFieldsOut,
    RiskAssessmentOut,
)
from app.services.analysis_pipeline import AnalysisPipeline
from app.services.file_service import FileService

router = APIRouter()
logger = logging.getLogger(__name__)
file_service = FileService()
pipeline = AnalysisPipeline()
reports = ReportGenerator()
_analysis_lock = threading.Lock()

ALLOWED_TYPES = {"aadhaar", "pan", "driving_license"}


def _owned_document(db: Session, user: User, document_id: int) -> Document:
    doc = (
        db.query(Document)
        .filter(Document.id == document_id, Document.user_id == user.id)
        .first()
    )
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    return doc


def _serialize_detail(doc: Document) -> DocumentDetail:
    ocr_out = None
    if doc.ocr_result:
        ocr_out = OCRFieldsOut(
            extracted_text=doc.ocr_result.extracted_text or "",
            extracted_fields=AnalysisPipeline.mask_fields_for_response(
                doc.ocr_result.extracted_fields or {}
            ),
            validation_results=doc.ocr_result.validation_results or {},
            bounding_boxes=doc.ocr_result.bounding_boxes or [],
        )

    image_out = None
    if doc.image_analysis:
        image_out = ImageAnalysisOut(
            font_analysis=doc.image_analysis.font_analysis or {},
            layout_analysis=doc.image_analysis.layout_analysis or {},
            colour_analysis=doc.image_analysis.colour_analysis or {},
            texture_analysis=doc.image_analysis.texture_analysis or {},
            ela_results=doc.image_analysis.ela_results or {},
            cnn_results=doc.image_analysis.cnn_results or {},
        )

    risk_out = None
    if doc.risk_assessment:
        risk_out = RiskAssessmentOut(
            risk_category=doc.risk_assessment.risk_category,
            model_confidence=doc.risk_assessment.model_confidence,
            model_available=bool(doc.risk_assessment.model_available),
            feature_scores=doc.risk_assessment.feature_scores or {},
            findings=doc.risk_assessment.findings or {},
            explanation=doc.risk_assessment.explanation,
            recommendations=doc.risk_assessment.recommendations,
            created_at=doc.risk_assessment.created_at,
        )

    return DocumentDetail(
        id=doc.id,
        document_type=doc.document_type,
        original_filename=doc.original_filename,
        upload_date=doc.upload_date,
        processing_status=doc.processing_status,
        error_message=doc.error_message,
        has_back_image=bool(doc.back_file_path),
        preview_available=Path(doc.file_path).exists() if doc.file_path else False,
        processed_available=bool(doc.processed_path and Path(doc.processed_path).exists()),
        ela_available=bool(doc.ela_path and Path(doc.ela_path).exists()),
        highlight_available=(settings.processed_dir / f"{doc.id}_highlight.png").exists(),
        ocr=ocr_out,
        image_analysis=image_out,
        risk_assessment=risk_out,
    )


def _run_analysis_job(document_id: int, corrected_fields: Optional[dict] = None) -> None:
    db = SessionLocal()
    try:
        doc = db.query(Document).filter(Document.id == document_id).first()
        if not doc:
            return
        with _analysis_lock:
            pipeline.run(db, doc, corrected_fields=corrected_fields)
            reports.save_json(doc)
            reports.save_pdf(doc)
    except Exception:  # noqa: BLE001
        logger.exception("Background analysis failed document_id=%s", document_id)
    finally:
        db.close()


@router.post("/upload", response_model=DocumentUploadResponse)
async def upload_document(
    document_type: str = Form(...),
    file: UploadFile = File(...),
    back_file: Optional[UploadFile] = File(None),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    doc_type = document_type.strip().lower()
    if doc_type not in ALLOWED_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"document_type must be one of: {', '.join(sorted(ALLOWED_TYPES))}",
        )

    original_name, _ext, path = await file_service.save_upload(file, user.id, side="front")
    back_path = None
    if back_file is not None and back_file.filename:
        _, _, back_path_obj = await file_service.save_upload(back_file, user.id, side="back")
        back_path = str(back_path_obj)

    doc = Document(
        user_id=user.id,
        document_type=doc_type,
        original_filename=original_name,
        file_path=str(path),
        back_file_path=back_path,
        processing_status="uploaded",
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)

    return DocumentUploadResponse(
        id=doc.id,
        document_type=doc.document_type,
        original_filename=doc.original_filename,
        processing_status=doc.processing_status,
        upload_date=doc.upload_date,
        has_back_image=bool(back_path),
    )


@router.post("/analyze", response_model=DocumentDetail)
def analyze_document(
    payload: AnalyzeRequest,
    background_tasks: BackgroundTasks,
    sync: bool = False,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    doc = _owned_document(db, user, payload.document_id)
    if sync:
        with _analysis_lock:
            pipeline.run(db, doc, corrected_fields=payload.corrected_fields)
            reports.save_json(doc)
            reports.save_pdf(doc)
        db.refresh(doc)
        return _serialize_detail(doc)

    doc.processing_status = "queued"
    db.commit()
    background_tasks.add_task(_run_analysis_job, doc.id, payload.corrected_fields)
    db.refresh(doc)
    return _serialize_detail(doc)


@router.get("/history", response_model=DocumentHistoryResponse)
def history(
    skip: int = 0,
    limit: int = 50,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    q = (
        db.query(Document)
        .filter(Document.user_id == user.id)
        .order_by(Document.upload_date.desc())
    )
    total = q.count()
    docs = q.offset(skip).limit(min(limit, 100)).all()
    items = [
        DocumentHistoryItem(
            id=d.id,
            document_type=d.document_type,
            original_filename=d.original_filename,
            upload_date=d.upload_date,
            processing_status=d.processing_status,
            risk_category=d.risk_assessment.risk_category if d.risk_assessment else None,
            model_confidence=d.risk_assessment.model_confidence if d.risk_assessment else None,
        )
        for d in docs
    ]
    return DocumentHistoryResponse(total=total, items=items)


@router.get("/{document_id}", response_model=DocumentDetail)
def get_document(
    document_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    doc = _owned_document(db, user, document_id)
    return _serialize_detail(doc)


@router.patch("/{document_id}/fields", response_model=DocumentDetail)
def correct_fields(
    document_id: int,
    payload: FieldCorrectionRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    doc = _owned_document(db, user, document_id)
    doc.processing_status = "queued"
    db.commit()
    background_tasks.add_task(_run_analysis_job, doc.id, payload.fields)
    db.refresh(doc)
    return _serialize_detail(doc)


@router.get("/{document_id}/report")
def get_report_json(
    document_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    doc = _owned_document(db, user, document_id)
    if doc.processing_status != "completed":
        raise HTTPException(status_code=400, detail="Analysis not completed")
    return reports.build_json(doc)


@router.get("/{document_id}/report/pdf")
def get_report_pdf(
    document_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    doc = _owned_document(db, user, document_id)
    if doc.processing_status != "completed":
        raise HTTPException(status_code=400, detail="Analysis not completed")
    path = reports.save_pdf(doc)
    return FileResponse(
        path,
        media_type="application/pdf",
        filename=f"analysis_report_{document_id}.pdf",
    )


@router.get("/{document_id}/image/{kind}")
def get_private_image(
    document_id: int,
    kind: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Serve original/processed/ELA images only to the owning authenticated user."""
    doc = _owned_document(db, user, document_id)
    mapping = {
        "original": doc.file_path,
        "processed": doc.processed_path,
        "ela": doc.ela_path,
        "back": doc.back_file_path,
        "highlight": str(settings.processed_dir / f"{doc.id}_highlight.png"),
    }
    if kind not in mapping:
        raise HTTPException(
            status_code=400,
            detail="kind must be original|processed|ela|back|highlight",
        )
    path = mapping[kind]
    if not path or not Path(path).exists():
        raise HTTPException(status_code=404, detail="Image not available")
    return FileResponse(path)


@router.delete("/{document_id}")
def delete_document(
    document_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    doc = _owned_document(db, user, document_id)
    file_service.delete_path(doc.file_path)
    file_service.delete_path(doc.back_file_path)
    file_service.delete_path(doc.processed_path)
    file_service.delete_path(doc.ela_path)
    file_service.delete_path(str(settings.processed_dir / f"{doc.id}_ocr.png"))
    file_service.delete_path(str(settings.processed_dir / f"{doc.id}_highlight.png"))
    for report_path in (
        settings.reports_dir / f"report_{doc.id}.json",
        settings.reports_dir / f"report_{doc.id}.pdf",
    ):
        file_service.delete_path(str(report_path))
    db.delete(doc)
    db.commit()
    return {"status": "deleted", "id": document_id}
