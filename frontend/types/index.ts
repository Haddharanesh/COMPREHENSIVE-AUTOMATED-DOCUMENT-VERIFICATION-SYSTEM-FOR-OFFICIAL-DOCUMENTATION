export type DocumentType = "aadhaar" | "pan" | "driving_license";

export interface User {
  id: number;
  name: string;
  email: string;
  created_at: string;
}

export interface DocumentHistoryItem {
  id: number;
  document_type: string;
  original_filename: string;
  upload_date: string;
  processing_status: string;
  risk_category?: string | null;
  model_confidence?: number | null;
}

export interface DashboardStatistics {
  total_documents: number;
  genuine_like: number;
  suspicious: number;
  high_risk: number;
  by_document_type: Record<string, number>;
  by_risk_category: Record<string, number>;
  activity: { date: string; count: number }[];
  recent: DocumentHistoryItem[];
}

export interface FieldMeta {
  value?: string | null;
  status?: string;
  corrected?: boolean;
  masked?: boolean;
}

export interface DocumentDetail {
  id: number;
  document_type: string;
  original_filename: string;
  upload_date: string;
  processing_status: string;
  error_message?: string | null;
  has_back_image: boolean;
  preview_available: boolean;
  processed_available: boolean;
  ela_available: boolean;
  highlight_available?: boolean;
  ocr?: {
    extracted_text: string;
    extracted_fields: Record<string, FieldMeta>;
    validation_results: {
      checks?: { check: string; passed: boolean; message: string }[];
      warnings?: string[];
      anomaly_score?: number;
      note?: string;
    };
    bounding_boxes: unknown[];
  } | null;
  image_analysis?: {
    font_analysis: Record<string, unknown>;
    layout_analysis: Record<string, unknown>;
    colour_analysis: Record<string, unknown>;
    texture_analysis: Record<string, unknown>;
    ela_results: Record<string, unknown>;
    cnn_results: Record<string, unknown>;
  } | null;
  risk_assessment?: {
    risk_category: string;
    model_confidence?: number | null;
    model_available: boolean;
    feature_scores: Record<string, number>;
    findings: {
      warning_indicators?: string[];
      elevated_features?: string[];
    };
    explanation?: string | null;
    recommendations?: string | null;
    created_at?: string | null;
  } | null;
  disclaimer: string;
}
