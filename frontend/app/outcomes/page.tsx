import { CheckCircle2 } from "lucide-react";
import Link from "next/link";

import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";

const results = [
  "Accepts scanned images and PDF documents",
  "Extracts key text fields through OCR",
  "Identifies suspicious visual patterns that may indicate editing or tampering",
  "Highlights detected regions on the document for easier human review",
  "Produces a structured report with Low / Medium / High risk levels",
  "Reduces the time and effort required for initial document screening",
];

const deliverables = [
  "A working web-based document upload and analysis interface",
  "An OCR and image-forensics pipeline",
  "A document risk assessment module",
  "A downloadable verification report",
];

export default function OutcomesPage() {
  return (
    <div className="mx-auto max-w-5xl space-y-8 animate-fade-up">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <p className="text-sm font-medium text-violet-600">Project scope</p>
          <h1
            className="mt-2 text-4xl font-semibold tracking-tight text-slate-900"
            style={{ fontFamily: "Georgia, 'Times New Roman', serif" }}
          >
            Expected Outcomes
          </h1>
          <p className="mt-3 max-w-2xl text-sm text-[var(--muted)]">
            DocIntel delivers preliminary AI-assisted screening aligned to these academic review goals.
          </p>
        </div>
        <Button asChild>
          <Link href="/upload">Start analysis</Link>
        </Button>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card className="p-7">
          <h2 className="mb-5 text-lg font-semibold text-violet-800">Expected Results</h2>
          <ul className="space-y-3">
            {results.map((item) => (
              <li key={item} className="flex gap-3 text-sm leading-relaxed text-slate-700">
                <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-violet-600" />
                <span>{item}</span>
              </li>
            ))}
          </ul>
        </Card>

        <Card className="p-7">
          <h2 className="mb-5 text-lg font-semibold text-violet-800">Expected Deliverables</h2>
          <ul className="space-y-3">
            {deliverables.map((item) => (
              <li key={item} className="flex gap-3 text-sm leading-relaxed text-slate-700">
                <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-violet-600" />
                <span>{item}</span>
              </li>
            ))}
          </ul>
        </Card>
      </div>

      <Card className="border-violet-200 bg-violet-50/60 p-6">
        <h3 className="text-base font-semibold text-slate-900">How this maps in the product</h3>
        <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-3 text-sm text-slate-700">
          <div className="rounded-xl border border-violet-100 bg-white p-3">Upload: JPG / PNG / PDF</div>
          <div className="rounded-xl border border-violet-100 bg-white p-3">OCR field extraction + corrections</div>
          <div className="rounded-xl border border-violet-100 bg-white p-3">ELA + visual anomaly scoring</div>
          <div className="rounded-xl border border-violet-100 bg-white p-3">Region highlight overlay for review</div>
          <div className="rounded-xl border border-violet-100 bg-white p-3">Low / Medium / High risk report</div>
          <div className="rounded-xl border border-violet-100 bg-white p-3">Downloadable PDF + JSON report</div>
        </div>
      </Card>
    </div>
  );
}
