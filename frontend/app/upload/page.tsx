"use client";

import { FileImage, Loader2, UploadCloud, X } from "lucide-react";
import { useRouter } from "next/navigation";
import { DragEvent, useMemo, useState } from "react";

import { Button } from "@/components/ui/button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { cn } from "@/lib/utils";
import { api } from "@/services/api";
import type { DocumentType } from "@/types";

const TYPES: { id: DocumentType; label: string; hint: string }[] = [
  { id: "aadhaar", label: "Aadhaar Card", hint: "Front required; back optional" },
  { id: "pan", label: "PAN Card", hint: "Single-side card image" },
  { id: "driving_license", label: "Driving License", hint: "Front required; back optional" },
];

const ACCEPT = ".jpg,.jpeg,.png,.pdf";
const MAX_MB = 15;

export default function UploadPage() {
  const router = useRouter();
  const [documentType, setDocumentType] = useState<DocumentType>("aadhaar");
  const [front, setFront] = useState<File | null>(null);
  const [back, setBack] = useState<File | null>(null);
  const [progress, setProgress] = useState(0);
  const [status, setStatus] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [dragOver, setDragOver] = useState(false);

  const frontPreview = useMemo(
    () => (front && front.type.startsWith("image/") ? URL.createObjectURL(front) : null),
    [front]
  );

  function validate(file: File) {
    const ext = file.name.split(".").pop()?.toLowerCase();
    if (!ext || !["jpg", "jpeg", "png", "pdf"].includes(ext)) {
      throw new Error("Only JPG, JPEG, PNG, and PDF are supported");
    }
    if (file.size > MAX_MB * 1024 * 1024) {
      throw new Error(`File must be under ${MAX_MB}MB`);
    }
  }

  function onDrop(e: DragEvent) {
    e.preventDefault();
    setDragOver(false);
    const file = e.dataTransfer.files?.[0];
    if (!file) return;
    try {
      validate(file);
      setFront(file);
      setError("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Invalid file");
    }
  }

  async function onAnalyze() {
    if (!front) {
      setError("Please select a front document image");
      return;
    }
    setLoading(true);
    setError("");
    setProgress(12);
    setStatus("Uploading securely…");
    try {
      const uploaded = await api.upload(documentType, front, back);
      setProgress(45);
      setStatus("Running image processing, OCR, and risk screening…");
      await api.analyze(uploaded.id, undefined, false);
      const result = await api.waitForAnalysis(uploaded.id, (statusValue) => {
        if (statusValue === "queued") {
          setProgress(55);
          setStatus("Queued for analysis…");
        } else if (statusValue === "processing") {
          setProgress(75);
          setStatus("Analysing document…");
        }
      });
      setProgress(100);
      setStatus("Analysis complete");
      router.push(`/results/${result.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload/analysis failed");
      setProgress(0);
      setStatus("");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <div className="animate-fade-up">
        <p className="text-sm font-medium text-violet-600">Ingestion</p>
        <h1 className="mt-1 text-3xl font-semibold text-slate-900">Upload Document</h1>
        <p className="mt-2 text-sm text-[var(--muted)]">
          Files stay in private local storage. Nothing is sent to external OCR/AI services.
        </p>
      </div>

      <Card className="animate-fade-up stagger-1">
        <CardHeader>
          <div>
            <CardTitle>Document category</CardTitle>
            <CardDescription>Select the identity document type before upload</CardDescription>
          </div>
        </CardHeader>
        <div className="grid gap-3 md:grid-cols-3">
          {TYPES.map((t) => (
            <button
              key={t.id}
              type="button"
              onClick={() => setDocumentType(t.id)}
              className={cn(
                "rounded-2xl border p-4 text-left transition",
                documentType === t.id
                  ? "border-violet-300 bg-violet-50"
                  : "border-violet-100 bg-white hover:border-violet-200"
              )}
            >
              <p className="font-medium text-slate-900">{t.label}</p>
              <p className="mt-1 text-xs text-[var(--muted)]">{t.hint}</p>
            </button>
          ))}
        </div>
      </Card>

      <Card className="animate-fade-up stagger-2">
        <CardHeader>
          <div>
            <CardTitle>Front image / PDF</CardTitle>
            <CardDescription>Drag and drop or browse · JPG, JPEG, PNG, PDF · max {MAX_MB}MB</CardDescription>
          </div>
        </CardHeader>

        <div
          onDragOver={(e) => {
            e.preventDefault();
            setDragOver(true);
          }}
          onDragLeave={() => setDragOver(false)}
          onDrop={onDrop}
          className={cn(
            "flex min-h-48 flex-col items-center justify-center rounded-2xl border border-dashed px-6 py-10 text-center transition",
            dragOver ? "border-violet-400 bg-violet-50" : "border-violet-200 bg-[#faf8ff]"
          )}
        >
          <UploadCloud className="mb-3 h-10 w-10 text-violet-600" />
          <p className="text-sm text-slate-800">Drop document here</p>
          <p className="mt-1 text-xs text-[var(--muted)]">or</p>
          <label className="mt-3 cursor-pointer">
            <span className="rounded-xl border border-violet-200 bg-white px-4 py-2 text-sm text-violet-800 hover:bg-violet-50">
              Browse files
            </span>
            <input
              type="file"
              accept={ACCEPT}
              className="hidden"
              onChange={(e) => {
                const file = e.target.files?.[0];
                if (!file) return;
                try {
                  validate(file);
                  setFront(file);
                  setError("");
                } catch (err) {
                  setError(err instanceof Error ? err.message : "Invalid file");
                }
              }}
            />
          </label>
        </div>

        {front && (
          <div className="mt-4 flex flex-wrap items-start gap-4">
            <div className="flex items-center gap-3 rounded-xl border border-violet-100 bg-violet-50 px-3 py-2 text-sm text-slate-800">
              <FileImage className="h-4 w-4 text-violet-600" />
              <span>{front.name}</span>
              <button type="button" onClick={() => setFront(null)} className="text-slate-500 hover:text-slate-800">
                <X className="h-4 w-4" />
              </button>
            </div>
            {frontPreview && (
              // eslint-disable-next-line @next/next/no-img-element
              <img
                src={frontPreview}
                alt="Document preview"
                className="max-h-56 rounded-xl border border-violet-100 object-contain"
              />
            )}
          </div>
        )}

        {(documentType === "aadhaar" || documentType === "driving_license") && (
          <div className="mt-6">
            <p className="mb-2 text-sm font-medium">Back image (optional)</p>
            <input
              type="file"
              accept={ACCEPT}
              onChange={(e) => {
                const file = e.target.files?.[0];
                if (!file) return;
                try {
                  validate(file);
                  setBack(file);
                  setError("");
                } catch (err) {
                  setError(err instanceof Error ? err.message : "Invalid file");
                }
              }}
              className="block w-full text-sm text-slate-700 file:mr-3 file:rounded-lg file:border-0 file:bg-violet-600 file:px-3 file:py-2 file:text-white"
            />
            {back && <p className="mt-2 text-xs text-[var(--muted)]">Selected: {back.name}</p>}
          </div>
        )}

        {(loading || progress > 0) && (
          <div className="mt-6 space-y-2">
            <div className="flex items-center justify-between text-xs text-[var(--muted)]">
              <span>{status}</span>
              <span>{progress}%</span>
            </div>
            <Progress value={progress} />
          </div>
        )}

        {error && (
          <p className="mt-4 rounded-xl border border-rose-200 bg-rose-50 px-3 py-2 text-sm text-rose-700">
            {error}
          </p>
        )}

        <div className="mt-6 flex justify-end">
          <Button size="lg" disabled={loading || !front} onClick={onAnalyze}>
            {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <UploadCloud className="h-4 w-4" />}
            {loading ? "Analysing…" : "Upload & Analyse"}
          </Button>
        </div>
      </Card>
    </div>
  );
}
