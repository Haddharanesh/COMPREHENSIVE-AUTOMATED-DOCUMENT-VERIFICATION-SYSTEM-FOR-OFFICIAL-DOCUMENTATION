"use client";

import {
  AlertTriangle,
  CheckCircle2,
  Download,
  FileJson,
  RefreshCw,
} from "lucide-react";
import { useParams } from "next/navigation";
import { useEffect, useMemo, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { ProtectedImage } from "@/components/results/protected-image";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Progress } from "@/components/ui/progress";
import { chartTick, chartTooltipStyle, formatDate, riskColor } from "@/lib/utils";
import { api } from "@/services/api";
import type { DocumentDetail, FieldMeta } from "@/types";

export default function ResultsPage() {
  const params = useParams<{ id: string }>();
  const id = Number(params.id);
  const [doc, setDoc] = useState<DocumentDetail | null>(null);
  const [error, setError] = useState("");
  const [editing, setEditing] = useState<Record<string, string>>({});
  const [saving, setSaving] = useState(false);

  async function load() {
    try {
      const data = await api.getDocument(id);
      setDoc(data);
      const fields = data.ocr?.extracted_fields || {};
      const draft: Record<string, string> = {};
      Object.entries(fields).forEach(([k, v]) => {
        draft[k] = (v as FieldMeta)?.value || "";
      });
      setEditing(draft);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load results");
    }
  }

  useEffect(() => {
    if (!Number.isFinite(id)) return;
    load();
    const timer = setInterval(() => {
      if (doc?.processing_status === "queued" || doc?.processing_status === "processing") {
        load();
      }
    }, 2500);
    return () => clearInterval(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id, doc?.processing_status]);

  const featureChart = useMemo(() => {
    const scores = doc?.risk_assessment?.feature_scores || {};
    return Object.entries(scores).map(([name, value]) => ({
      name: name.replace(/_/g, " "),
      value: Number(value),
    }));
  }, [doc]);

  async function downloadPdf() {
    const blob = await api.fetchProtectedBlob(api.reportPdfUrl(id));
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `analysis_report_${id}.pdf`;
    a.click();
    URL.revokeObjectURL(url);
  }

  async function downloadJson() {
    const data = await api.reportJson(id);
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `analysis_report_${id}.json`;
    a.click();
    URL.revokeObjectURL(url);
  }

  async function reanalyze() {
    setSaving(true);
    try {
      await api.analyze(id, editing, false);
      const updated = await api.waitForAnalysis(id);
      setDoc(updated);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Re-analysis failed");
    } finally {
      setSaving(false);
    }
  }

  if (error) {
    return <Card className="border-rose-200 bg-rose-50 text-rose-700">{error}</Card>;
  }

  if (!doc) {
    return <div className="text-sm text-[var(--muted)]">Loading analysis…</div>;
  }

  const risk = doc.risk_assessment;
  const cnn = (doc.image_analysis?.cnn_results || {}) as Record<string, unknown>;
  const ela = (doc.image_analysis?.ela_results || {}) as Record<string, unknown>;
  const validation = doc.ocr?.validation_results;

  return (
    <div className="mx-auto max-w-7xl space-y-6">
      <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
        <div>
          <p className="text-sm font-medium text-violet-600">Analysis #{doc.id}</p>
          <h1 className="mt-1 text-3xl font-semibold text-slate-900">{doc.original_filename}</h1>
          <p className="mt-2 text-sm text-[var(--muted)]">
            {doc.document_type.replace("_", " ")} · {formatDate(doc.upload_date)} · {doc.processing_status}
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button variant="secondary" onClick={downloadJson} disabled={doc.processing_status !== "completed"}>
            <FileJson className="h-4 w-4" /> JSON
          </Button>
          <Button variant="secondary" onClick={downloadPdf} disabled={doc.processing_status !== "completed"}>
            <Download className="h-4 w-4" /> PDF
          </Button>
          <Button onClick={reanalyze} disabled={saving}>
            <RefreshCw className={`h-4 w-4 ${saving ? "animate-spin" : ""}`} />
            Re-run with corrections
          </Button>
        </div>
      </div>

      <Card className="border-amber-200 bg-amber-50 text-sm text-amber-900">
        {doc.disclaimer}
      </Card>

      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-1">
          <CardHeader>
            <div>
              <CardTitle>Overall Risk</CardTitle>
              <CardDescription>Preliminary screening result</CardDescription>
            </div>
          </CardHeader>
          <Badge className={`${riskColor(risk?.risk_category)} mb-4 text-sm`}>
            {risk?.risk_category || "Pending"}
          </Badge>
          <p className="text-sm leading-relaxed text-slate-700">{risk?.explanation}</p>
          <p className="mt-3 text-sm text-[var(--muted)]">{risk?.recommendations}</p>
          <div className="mt-4 space-y-2 text-sm">
            <div className="flex justify-between">
              <span className="text-[var(--muted)]">Model available</span>
              <span>{risk?.model_available ? "Yes" : "Model Not Available"}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-[var(--muted)]">Confidence</span>
              <span>
                {risk?.model_confidence != null
                  ? `${Math.round(risk.model_confidence * 100)}%`
                  : "—"}
              </span>
            </div>
            {risk?.model_confidence != null && (
              <Progress value={risk.model_confidence * 100} />
            )}
          </div>
        </Card>

        <Card className="lg:col-span-2">
          <CardHeader>
            <div>
              <CardTitle>Feature Score Breakdown</CardTitle>
              <CardDescription>Combined visual and validation indicators</CardDescription>
            </div>
          </CardHeader>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={featureChart} layout="vertical" margin={{ left: 24 }}>
                <CartesianGrid stroke="#ece8f5" horizontal={false} />
                <XAxis type="number" domain={[0, 1]} tick={chartTick} />
                <YAxis
                  type="category"
                  dataKey="name"
                  width={130}
                  tick={chartTick}
                />
                <Tooltip contentStyle={chartTooltipStyle} />
                <Bar dataKey="value" fill="#7c3aed" radius={[0, 8, 8, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <div>
            <CardTitle>Highlighted Review Regions</CardTitle>
            <CardDescription>
              Violet boxes mark OCR text regions; amber boxes mark suspicious compression zones
            </CardDescription>
          </div>
        </CardHeader>
        {doc.highlight_available ? (
          <ProtectedImage
            documentId={id}
            kind="highlight"
            alt="Highlighted document regions"
            className="max-h-[420px] w-full rounded-xl border border-violet-100 object-contain"
          />
        ) : (
          <p className="text-sm text-[var(--muted)]">
            Highlight overlay will appear after analysis completes.
          </p>
        )}
      </Card>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <div>
              <CardTitle>Before / After Preprocessing</CardTitle>
              <CardDescription>Original vs enhanced document image</CardDescription>
            </div>
          </CardHeader>
          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <p className="mb-2 text-xs text-[var(--muted)]">Original</p>
              <ProtectedImage
                documentId={id}
                kind="original"
                alt="Original document"
                className="max-h-64 w-full rounded-xl border border-violet-100 object-contain"
              />
            </div>
            <div>
              <p className="mb-2 text-xs text-[var(--muted)]">Processed</p>
              {doc.processed_available ? (
                <ProtectedImage
                  documentId={id}
                  kind="processed"
                  alt="Processed document"
                  className="max-h-64 w-full rounded-xl border border-violet-100 object-contain"
                />
              ) : (
                <p className="text-sm text-[var(--muted)]">Not ready</p>
              )}
            </div>
          </div>
        </Card>

        <Card>
          <CardHeader>
            <div>
              <CardTitle>ELA Heatmap</CardTitle>
              <CardDescription>Compression difference visualization</CardDescription>
            </div>
          </CardHeader>
          {doc.ela_available ? (
            <ProtectedImage
              documentId={id}
              kind="ela"
              alt="ELA heatmap"
              className="max-h-72 w-full rounded-xl border border-violet-100 object-contain"
            />
          ) : (
            <p className="text-sm text-[var(--muted)]">ELA not available yet</p>
          )}
          <p className="mt-3 text-sm text-[var(--muted)]">
            Anomaly score: {String(ela.anomaly_score ?? "—")} · {String((ela.findings as string[] | undefined)?.[0] || "")}
          </p>
        </Card>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <div>
              <CardTitle>OCR Fields</CardTitle>
              <CardDescription>Correct mistakes then re-run analysis</CardDescription>
            </div>
          </CardHeader>
          <div className="space-y-3">
            {Object.entries(doc.ocr?.extracted_fields || {}).map(([key, meta]) => (
              <div key={key}>
                <div className="mb-1 flex items-center justify-between text-xs">
                  <label className="capitalize text-[var(--muted)]">{key.replace(/_/g, " ")}</label>
                  <Badge
                    className={
                      meta.status === "missing"
                        ? "border-rose-200 bg-rose-50 text-rose-700"
                        : "border-emerald-200 bg-emerald-50 text-emerald-700"
                    }
                  >
                    {meta.status || "ok"}
                  </Badge>
                </div>
                <Input
                  value={editing[key] ?? ""}
                  onChange={(e) => setEditing((prev) => ({ ...prev, [key]: e.target.value }))}
                  placeholder="Unreadable / missing"
                />
              </div>
            ))}
          </div>
        </Card>

        <Card>
          <CardHeader>
            <div>
              <CardTitle>Field Validation Checklist</CardTitle>
              <CardDescription>Format and logic checks only</CardDescription>
            </div>
          </CardHeader>
          <div className="space-y-2">
            {(validation?.checks || []).map((check) => (
              <div
                key={check.check}
                className="flex items-start gap-2 rounded-xl border border-violet-100 bg-[#faf8ff] px-3 py-2 text-sm"
              >
                {check.passed ? (
                  <CheckCircle2 className="mt-0.5 h-4 w-4 text-emerald-600" />
                ) : (
                  <AlertTriangle className="mt-0.5 h-4 w-4 text-amber-600" />
                )}
                <div>
                  <p className="font-medium text-slate-900">{check.check}</p>
                  <p className="text-[var(--muted)]">{check.message}</p>
                </div>
              </div>
            ))}
            {(validation?.checks || []).length === 0 && (
              <p className="text-sm text-[var(--muted)]">No validation results yet</p>
            )}
          </div>
          <p className="mt-4 text-xs text-[var(--muted)]">{validation?.note}</p>
        </Card>
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        {(["font_analysis", "layout_analysis", "colour_analysis", "texture_analysis"] as const).map(
          (section) => {
            const block = (doc.image_analysis?.[section] || {}) as {
              score?: number;
              findings?: string[];
            };
            return (
              <Card key={section}>
                <CardHeader>
                  <div>
                    <CardTitle className="capitalize">{section.replace(/_/g, " ")}</CardTitle>
                    <CardDescription>Visual anomaly indicator</CardDescription>
                  </div>
                </CardHeader>
                <p className="text-2xl font-semibold text-slate-900">{block.score ?? "—"}</p>
                <ul className="mt-3 space-y-1 text-sm text-[var(--muted)]">
                  {(block.findings || []).map((f) => (
                    <li key={f}>• {f}</li>
                  ))}
                </ul>
              </Card>
            );
          }
        )}
        <Card>
          <CardHeader>
            <div>
              <CardTitle>CNN Prediction</CardTitle>
              <CardDescription>Trained model status</CardDescription>
            </div>
          </CardHeader>
          <Badge className="mb-3 border-violet-200 bg-violet-50 text-violet-800">
            {String(cnn.status ?? "unknown")}
          </Badge>
          <div className="space-y-2 text-sm text-slate-700">
            <p>Prediction: {String(cnn.prediction ?? "—")}</p>
            <p>Confidence: {cnn.confidence != null ? String(cnn.confidence) : "—"}</p>
            {typeof cnn.instructions === "string" && (
              <p className="text-xs text-[var(--muted)]">{cnn.instructions}</p>
            )}
          </div>
        </Card>
        <Card>
          <CardHeader>
            <div>
              <CardTitle>Identified Anomalies</CardTitle>
              <CardDescription>Warning indicators</CardDescription>
            </div>
          </CardHeader>
          <ul className="space-y-2 text-sm text-[var(--muted)]">
            {(risk?.findings?.warning_indicators || []).slice(0, 8).map((w) => (
              <li key={w} className="rounded-lg border border-violet-100 bg-[#faf8ff] px-3 py-2 text-slate-700">
                {w}
              </li>
            ))}
            {(risk?.findings?.warning_indicators || []).length === 0 && (
              <li>No elevated warnings recorded.</li>
            )}
          </ul>
        </Card>
      </div>
    </div>
  );
}
