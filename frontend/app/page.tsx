"use client";

import {
  AlertTriangle,
  FileCheck2,
  Files,
  ShieldAlert,
  Upload,
} from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { StatCard } from "@/components/dashboard/stat-card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { chartTick, chartTooltipStyle, formatDate, riskColor } from "@/lib/utils";
import { api } from "@/services/api";
import type { DashboardStatistics } from "@/types";

const PIE_COLORS = ["#8b5cf6", "#38bdf8", "#f472b6", "#34d399"];

export default function DashboardPage() {
  const [stats, setStats] = useState<DashboardStatistics | null>(null);
  const [health, setHealth] = useState<{
    cnn_model_available: boolean;
    risk_model_available: boolean;
  } | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    Promise.all([api.dashboard(), api.health()])
      .then(([dashboard, h]) => {
        setStats(dashboard);
        setHealth(h);
      })
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load"));
  }, []);

  const typeData = Object.entries(stats?.by_document_type || {}).map(([name, value]) => ({
    name: name.replace("_", " "),
    value,
  }));
  const riskData = Object.entries(stats?.by_risk_category || {}).map(([name, value]) => ({
    name,
    value,
  }));

  return (
    <div className="mx-auto max-w-7xl space-y-6">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div className="animate-fade-up">
          <p className="text-sm font-medium text-violet-600">Document Intelligence</p>
          <h1 className="mt-1 text-3xl font-semibold tracking-tight text-slate-900">
            Analysis <span className="glow-text">Dashboard</span>
          </h1>
          <p className="mt-2 max-w-2xl text-sm text-[var(--muted)]">
            Monitor screening volume, risk distribution, and recent document analyses.
          </p>
        </div>
        <Button asChild size="lg" className="animate-fade-up stagger-1">
          <Link href="/upload">
            <Upload className="h-4 w-4" />
            Upload Document
          </Link>
        </Button>
      </div>

      {error && (
        <Card className="border-rose-200 bg-rose-50 text-rose-700">{error}</Card>
      )}

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard label="Total Analysed" value={stats?.total_documents ?? "—"} icon={Files} className="stagger-1" />
        <StatCard label="Genuine-Like" value={stats?.genuine_like ?? "—"} icon={FileCheck2} tone="emerald" className="stagger-2" />
        <StatCard label="Suspicious" value={stats?.suspicious ?? "—"} icon={AlertTriangle} tone="amber" className="stagger-3" />
        <StatCard label="High-Risk" value={stats?.high_risk ?? "—"} icon={ShieldAlert} tone="rose" className="stagger-4" />
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="animate-fade-up lg:col-span-2">
          <CardHeader>
            <div>
              <CardTitle>Analysis Activity</CardTitle>
              <CardDescription>Uploads over the last 14 days</CardDescription>
            </div>
          </CardHeader>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={stats?.activity || []}>
                <defs>
                  <linearGradient id="activityFill" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor="#7c3aed" stopOpacity={0.28} />
                    <stop offset="100%" stopColor="#7c3aed" stopOpacity={0} />
                  </linearGradient>
                </defs>
                <CartesianGrid stroke="#ece8f5" vertical={false} />
                <XAxis dataKey="date" tick={chartTick} tickFormatter={(v) => String(v).slice(5)} />
                <YAxis allowDecimals={false} tick={chartTick} />
                <Tooltip contentStyle={chartTooltipStyle} />
                <Area type="monotone" dataKey="count" stroke="#7c3aed" fill="url(#activityFill)" strokeWidth={2} />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card className="animate-fade-up stagger-2">
          <CardHeader>
            <div>
              <CardTitle>Model Status</CardTitle>
              <CardDescription>Trained artifact availability</CardDescription>
            </div>
          </CardHeader>
          <div className="space-y-3 text-sm">
            <StatusRow
              label="CNN Tampering Model"
              ok={!!health?.cnn_model_available}
            />
            <StatusRow
              label="Random Forest Risk Model"
              ok={!!health?.risk_model_available}
            />
            <p className="pt-2 text-xs leading-relaxed text-[var(--muted)]">
              If a model is unavailable, the API reports that clearly and does not invent predictions.
              Train via the backend scripts documented in README.
            </p>
          </div>
        </Card>
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="animate-fade-up">
          <CardHeader>
            <div>
              <CardTitle>Document Types</CardTitle>
              <CardDescription>Distribution by category</CardDescription>
            </div>
          </CardHeader>
          <div className="h-56">
            {typeData.length === 0 ? (
              <EmptyChart />
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie data={typeData} dataKey="value" nameKey="name" innerRadius={48} outerRadius={78} paddingAngle={3}>
                    {typeData.map((_, i) => (
                      <Cell key={i} fill={PIE_COLORS[i % PIE_COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip contentStyle={chartTooltipStyle} />
                </PieChart>
              </ResponsiveContainer>
            )}
          </div>
        </Card>

        <Card className="animate-fade-up stagger-1">
          <CardHeader>
            <div>
              <CardTitle>Risk Classification</CardTitle>
              <CardDescription>Screening outcomes</CardDescription>
            </div>
          </CardHeader>
          <div className="h-56">
            {riskData.length === 0 ? (
              <EmptyChart />
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={riskData}>
                  <CartesianGrid stroke="#ece8f5" vertical={false} />
                  <XAxis dataKey="name" tick={chartTick} />
                  <YAxis allowDecimals={false} tick={chartTick} />
                  <Tooltip contentStyle={chartTooltipStyle} />
                  <Bar dataKey="value" fill="#7c3aed" radius={[8, 8, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            )}
          </div>
        </Card>

        <Card className="animate-fade-up stagger-2">
          <CardHeader>
            <div>
              <CardTitle>Recent Analysis</CardTitle>
              <CardDescription>Latest screened documents</CardDescription>
            </div>
          </CardHeader>
          <div className="space-y-3">
            {(stats?.recent || []).length === 0 && (
              <p className="text-sm text-[var(--muted)]">No analyses yet. Upload a document to begin.</p>
            )}
            {(stats?.recent || []).map((item) => (
              <Link
                key={item.id}
                href={`/results/${item.id}`}
                className="block rounded-xl border border-violet-100 bg-[#faf8ff] p-3 transition hover:border-violet-300 hover:bg-violet-50"
              >
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <p className="text-sm font-medium text-slate-900">{item.original_filename}</p>
                    <p className="mt-1 text-xs text-[var(--muted)]">
                      {item.document_type} · {formatDate(item.upload_date)}
                    </p>
                  </div>
                  <Badge className={riskColor(item.risk_category)}>
                    {item.risk_category || item.processing_status}
                  </Badge>
                </div>
              </Link>
            ))}
          </div>
        </Card>
      </div>
    </div>
  );
}

function StatusRow({ label, ok }: { label: string; ok: boolean }) {
  return (
    <div className="flex items-center justify-between rounded-xl border border-violet-100 bg-[#faf8ff] px-3 py-2.5 text-slate-800">
      <span>{label}</span>
      <Badge className={ok ? riskColor("Low Risk") : "border-violet-200 text-violet-700 bg-violet-50"}>
        {ok ? "Loaded" : "Model Not Available"}
      </Badge>
    </div>
  );
}

function EmptyChart() {
  return (
    <div className="flex h-full items-center justify-center text-sm text-[var(--muted)]">
      No data yet
    </div>
  );
}
