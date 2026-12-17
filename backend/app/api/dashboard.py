"""Dashboard statistics endpoint."""

from collections import defaultdict
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.document import Document
from app.models.risk_assessment import RiskAssessment
from app.models.user import User
from app.schemas.document import DashboardStatistics, DocumentHistoryItem

router = APIRouter()


@router.get("/statistics", response_model=DashboardStatistics)
def statistics(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    docs = (
        db.query(Document)
        .filter(Document.user_id == user.id)
        .order_by(Document.upload_date.desc())
        .all()
    )

    by_type: dict[str, int] = defaultdict(int)
    by_risk: dict[str, int] = defaultdict(int)
    genuine_like = suspicious = high_risk = 0

    for doc in docs:
        by_type[doc.document_type] += 1
        risk = doc.risk_assessment.risk_category if doc.risk_assessment else None
        if risk:
            by_risk[risk] += 1
            if risk == "Low Risk":
                genuine_like += 1
            elif risk == "Medium Risk":
                suspicious += 1
            elif risk == "High Risk":
                high_risk += 1

    # Activity for last 14 days
    today = datetime.now(timezone.utc).date()
    activity_map = {(today - timedelta(days=i)).isoformat(): 0 for i in range(13, -1, -1)}
    for doc in docs:
        d = doc.upload_date
        if d.tzinfo is None:
            d = d.replace(tzinfo=timezone.utc)
        key = d.date().isoformat()
        if key in activity_map:
            activity_map[key] += 1
    activity = [{"date": k, "count": v} for k, v in activity_map.items()]

    recent = []
    for doc in docs[:8]:
        recent.append(
            DocumentHistoryItem(
                id=doc.id,
                document_type=doc.document_type,
                original_filename=doc.original_filename,
                upload_date=doc.upload_date,
                processing_status=doc.processing_status,
                risk_category=doc.risk_assessment.risk_category if doc.risk_assessment else None,
                model_confidence=doc.risk_assessment.model_confidence if doc.risk_assessment else None,
            )
        )

    return DashboardStatistics(
        total_documents=len(docs),
        genuine_like=genuine_like,
        suspicious=suspicious,
        high_risk=high_risk,
        by_document_type=dict(by_type),
        by_risk_category=dict(by_risk),
        activity=activity,
        recent=recent,
    )
