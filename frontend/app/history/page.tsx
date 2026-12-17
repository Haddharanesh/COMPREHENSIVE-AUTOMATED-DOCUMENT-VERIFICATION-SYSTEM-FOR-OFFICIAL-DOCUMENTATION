"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { formatDate, riskColor } from "@/lib/utils";
import { api } from "@/services/api";
import type { DocumentHistoryItem } from "@/types";

export default function HistoryPage() {
  const [items, setItems] = useState<DocumentHistoryItem[]>([]);
  const [total, setTotal] = useState(0);
  const [error, setError] = useState("");

  async function load() {
    try {
      const data = await api.history();
      setItems(data.items);
      setTotal(data.total);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load history");
    }
  }

  useEffect(() => {
    load();
  }, []);

  async function onDelete(id: number) {
    if (!confirm("Delete this analysis and associated private files?")) return;
    await api.deleteDocument(id);
    await load();
  }

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <div>
        <h1 className="text-3xl font-semibold text-slate-900">Analysis History</h1>
        <p className="mt-2 text-sm text-[var(--muted)]">{total} document(s) in your private workspace</p>
      </div>

      {error && <Card className="border-rose-200 bg-rose-50 text-rose-700">{error}</Card>}

      <Card>
        <CardHeader>
          <div>
            <CardTitle>Recent analyses</CardTitle>
            <CardDescription>Click a row to open the full report</CardDescription>
          </div>
        </CardHeader>
        <div className="overflow-x-auto">
          <table className="w-full min-w-[720px] text-left text-sm">
            <thead className="text-xs uppercase tracking-wide text-[var(--muted)]">
              <tr className="border-b border-violet-100">
                <th className="px-2 py-3 font-medium">ID</th>
                <th className="px-2 py-3 font-medium">Filename</th>
                <th className="px-2 py-3 font-medium">Type</th>
                <th className="px-2 py-3 font-medium">Uploaded</th>
                <th className="px-2 py-3 font-medium">Status</th>
                <th className="px-2 py-3 font-medium">Risk</th>
                <th className="px-2 py-3 font-medium">Actions</th>
              </tr>
            </thead>
            <tbody>
              {items.map((item) => (
                <tr key={item.id} className="border-b border-violet-50 hover:bg-violet-50/60">
                  <td className="px-2 py-3 text-slate-800">#{item.id}</td>
                  <td className="px-2 py-3">
                    <Link href={`/results/${item.id}`} className="text-violet-700 hover:underline">
                      {item.original_filename}
                    </Link>
                  </td>
                  <td className="px-2 py-3 capitalize">{item.document_type.replace("_", " ")}</td>
                  <td className="px-2 py-3 text-[var(--muted)]">{formatDate(item.upload_date)}</td>
                  <td className="px-2 py-3">{item.processing_status}</td>
                  <td className="px-2 py-3">
                    <Badge className={riskColor(item.risk_category)}>
                      {item.risk_category || "—"}
                    </Badge>
                  </td>
                  <td className="px-2 py-3">
                    <div className="flex gap-2">
                      <Button asChild size="sm" variant="secondary">
                        <Link href={`/results/${item.id}`}>Open</Link>
                      </Button>
                      <Button size="sm" variant="danger" onClick={() => onDelete(item.id)}>
                        Delete
                      </Button>
                    </div>
                  </td>
                </tr>
              ))}
              {items.length === 0 && (
                <tr>
                  <td colSpan={7} className="px-2 py-8 text-center text-[var(--muted)]">
                    No documents analysed yet.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
}
