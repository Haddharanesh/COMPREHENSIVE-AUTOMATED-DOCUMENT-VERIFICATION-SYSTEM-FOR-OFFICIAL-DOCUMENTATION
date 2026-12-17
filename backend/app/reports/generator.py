"""JSON and PDF analysis report generation."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.core.config import settings
from app.core.security import mask_sensitive
from app.models.document import Document
from app.services.analysis_pipeline import AnalysisPipeline


DISCLAIMER = (
    "This system provides preliminary AI-assisted screening and does not "
    "officially verify government-issued documents. Model confidence is not a "
    "verified probability of authenticity. Always perform manual review."
)


class ReportGenerator:
    def build_json(self, document: Document) -> Dict[str, Any]:
        fields = {}
        validation = {}
        if document.ocr_result:
            fields = AnalysisPipeline.mask_fields_for_response(
                document.ocr_result.extracted_fields or {}
            )
            validation = document.ocr_result.validation_results or {}

        image = {}
        if document.image_analysis:
            image = {
                "font_analysis": document.image_analysis.font_analysis,
                "layout_analysis": document.image_analysis.layout_analysis,
                "colour_analysis": document.image_analysis.colour_analysis,
                "texture_analysis": document.image_analysis.texture_analysis,
                "ela_results": document.image_analysis.ela_results,
                "cnn_results": document.image_analysis.cnn_results,
            }

        risk = {}
        if document.risk_assessment:
            risk = {
                "risk_category": document.risk_assessment.risk_category,
                "model_confidence": document.risk_assessment.model_confidence,
                "model_available": bool(document.risk_assessment.model_available),
                "feature_scores": document.risk_assessment.feature_scores,
                "findings": document.risk_assessment.findings,
                "explanation": document.risk_assessment.explanation,
                "recommendations": document.risk_assessment.recommendations,
            }

        return {
            "document_information": {
                "analysis_id": document.id,
                "document_type": document.document_type,
                "uploaded_filename": document.original_filename,
                "analysis_datetime": (
                    document.risk_assessment.created_at.isoformat()
                    if document.risk_assessment
                    else document.upload_date.isoformat()
                ),
                "processing_status": document.processing_status,
            },
            "ocr_results": {
                "extracted_fields": fields,
                "validation_results": validation,
                "extracted_text_preview": (document.ocr_result.extracted_text or "")[:2000]
                if document.ocr_result
                else "",
            },
            "image_analysis": image,
            "tampering_analysis": {
                "ela": image.get("ela_results"),
                "cnn": image.get("cnn_results"),
            },
            "risk_classification": risk,
            "final_result": {
                "category": risk.get("risk_category", "Unknown"),
                "explanation": risk.get("explanation"),
                "recommendations": risk.get("recommendations"),
            },
            "disclaimer": DISCLAIMER,
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }

    def save_json(self, document: Document) -> Path:
        payload = self.build_json(document)
        path = settings.reports_dir / f"report_{document.id}.json"
        path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        return path

    def save_pdf(self, document: Document) -> Path:
        payload = self.build_json(document)
        path = settings.reports_dir / f"report_{document.id}.pdf"

        styles = getSampleStyleSheet()
        title_style = ParagraphStyle(
            "TitleCustom",
            parent=styles["Heading1"],
            textColor=colors.HexColor("#7C3AED"),
            spaceAfter=12,
        )
        body = ParagraphStyle("BodyCustom", parent=styles["BodyText"], leading=14, spaceAfter=6)
        small = ParagraphStyle("Small", parent=styles["BodyText"], fontSize=8, textColor=colors.grey)

        doc = SimpleDocTemplate(str(path), pagesize=A4, title=f"Analysis Report {document.id}")
        story = []
        story.append(Paragraph("Document Analysis Report", title_style))
        story.append(Paragraph(DISCLAIMER, small))
        story.append(Spacer(1, 0.2 * inch))

        info = payload["document_information"]
        info_table = Table(
            [
                ["Analysis ID", str(info["analysis_id"])],
                ["Document Type", str(info["document_type"])],
                ["Filename", str(info["uploaded_filename"])],
                ["Date/Time", str(info["analysis_datetime"])],
                ["Status", str(info["processing_status"])],
            ],
            colWidths=[2.2 * inch, 4.3 * inch],
        )
        info_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#1F1635")),
                    ("TEXTCOLOR", (0, 0), (0, -1), colors.whitesmoke),
                    ("GRID", (0, 0), (-1, -1), 0.25, colors.grey),
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ]
            )
        )
        story.append(info_table)
        story.append(Spacer(1, 0.25 * inch))

        risk = payload.get("risk_classification") or {}
        story.append(Paragraph("Risk Classification", styles["Heading2"]))
        story.append(
            Paragraph(
                f"<b>{risk.get('risk_category', 'N/A')}</b> | "
                f"Model available: {risk.get('model_available')} | "
                f"Confidence: {risk.get('model_confidence')}",
                body,
            )
        )
        story.append(Paragraph(str(risk.get("explanation") or ""), body))
        story.append(Paragraph(str(risk.get("recommendations") or ""), body))

        story.append(Paragraph("OCR Extracted Fields (masked)", styles["Heading2"]))
        fields = (payload.get("ocr_results") or {}).get("extracted_fields") or {}
        for key, meta in fields.items():
            val = meta.get("value") if isinstance(meta, dict) else meta
            status = meta.get("status") if isinstance(meta, dict) else ""
            story.append(Paragraph(f"<b>{key}</b>: {val} ({status})", body))

        story.append(Paragraph("Validation", styles["Heading2"]))
        validation = (payload.get("ocr_results") or {}).get("validation_results") or {}
        for warning in validation.get("warnings") or []:
            story.append(Paragraph(f"• {warning}", body))
        if not validation.get("warnings"):
            story.append(Paragraph("No validation warnings.", body))

        story.append(Paragraph("Visual Anomaly Indicators", styles["Heading2"]))
        image = payload.get("image_analysis") or {}
        for section in ("font_analysis", "layout_analysis", "colour_analysis", "texture_analysis"):
            block = image.get(section) or {}
            story.append(
                Paragraph(
                    f"<b>{section}</b> score={block.get('score')} — "
                    + "; ".join(block.get("findings") or []),
                    body,
                )
            )

        ela = (image.get("ela_results") or {})
        cnn = (image.get("cnn_results") or {})
        story.append(Paragraph("Tampering Analysis", styles["Heading2"]))
        story.append(
            Paragraph(
                f"ELA anomaly score={ela.get('anomaly_score')}; "
                + "; ".join(ela.get("findings") or []),
                body,
            )
        )
        story.append(
            Paragraph(
                f"CNN status={cnn.get('status')}; prediction={cnn.get('prediction')}; "
                f"confidence={cnn.get('confidence')}",
                body,
            )
        )

        story.append(Spacer(1, 0.3 * inch))
        story.append(Paragraph(DISCLAIMER, small))
        doc.build(story)
        return path
