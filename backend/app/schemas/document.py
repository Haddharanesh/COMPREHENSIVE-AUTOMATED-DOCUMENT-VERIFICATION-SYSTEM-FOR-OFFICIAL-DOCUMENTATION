"""Document API schemas."""

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class DocumentUploadResponse(BaseModel):
    id: int
    document_type: str
    original_filename: str
    processing_status: str
    upload_date: datetime
    has_back_image: bool = False
    message: str = "Document uploaded successfully"


class AnalyzeRequest(BaseModel):
    document_id: int
    corrected_fields: Optional[Dict[str, Any]] = None


class FieldCorrectionRequest(BaseModel):
    fields: Dict[str, Any]


class OCRFieldsOut(BaseModel):
    extracted_text: str = ""
    extracted_fields: Dict[str, Any] = Field(default_factory=dict)
    validation_results: Dict[str, Any] = Field(default_factory=dict)
    bounding_boxes: List[Dict[str, Any]] = Field(default_factory=list)


class ImageAnalysisOut(BaseModel):
    font_analysis: Dict[str, Any] = Field(default_factory=dict)
    layout_analysis: Dict[str, Any] = Field(default_factory=dict)
    colour_analysis: Dict[str, Any] = Field(default_factory=dict)
    texture_analysis: Dict[str, Any] = Field(default_factory=dict)
    ela_results: Dict[str, Any] = Field(default_factory=dict)
    cnn_results: Dict[str, Any] = Field(default_factory=dict)


class RiskAssessmentOut(BaseModel):
    risk_category: str
    model_confidence: Optional[float] = None
    model_available: bool = False
    feature_scores: Dict[str, Any] = Field(default_factory=dict)
    findings: Dict[str, Any] = Field(default_factory=dict)
    explanation: Optional[str] = None
    recommendations: Optional[str] = None
    created_at: Optional[datetime] = None


class DocumentDetail(BaseModel):
    id: int
    document_type: str
    original_filename: str
    upload_date: datetime
    processing_status: str
    error_message: Optional[str] = None
    has_back_image: bool = False
    preview_available: bool = False
    processed_available: bool = False
    ela_available: bool = False
    highlight_available: bool = False
    ocr: Optional[OCRFieldsOut] = None
    image_analysis: Optional[ImageAnalysisOut] = None
    risk_assessment: Optional[RiskAssessmentOut] = None
    disclaimer: str = (
        "This system provides preliminary AI-assisted screening and does not "
        "officially verify government-issued documents."
    )


class DocumentHistoryItem(BaseModel):
    id: int
    document_type: str
    original_filename: str
    upload_date: datetime
    processing_status: str
    risk_category: Optional[str] = None
    model_confidence: Optional[float] = None


class DocumentHistoryResponse(BaseModel):
    total: int
    items: List[DocumentHistoryItem]


class DashboardStatistics(BaseModel):
    total_documents: int
    genuine_like: int
    suspicious: int
    high_risk: int
    by_document_type: Dict[str, int]
    by_risk_category: Dict[str, int]
    activity: List[Dict[str, Any]]
    recent: List[DocumentHistoryItem]
