"use client";

import { useCallback, useEffect, useState } from "react";

import { api } from "@/services/api";
import type { DocumentDetail } from "@/types";

export function useDocument(id: number, pollMs = 2500) {
  const [doc, setDoc] = useState<DocumentDetail | null>(null);
  const [error, setError] = useState("");

  const reload = useCallback(async () => {
    try {
      const data = await api.getDocument(id);
      setDoc(data);
      setError("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load document");
    }
  }, [id]);

  useEffect(() => {
    if (!Number.isFinite(id)) return;
    reload();
  }, [id, reload]);

  useEffect(() => {
    if (!doc) return;
    if (!["queued", "processing"].includes(doc.processing_status)) return;
    const timer = setInterval(reload, pollMs);
    return () => clearInterval(timer);
  }, [doc, pollMs, reload]);

  return { doc, error, reload };
}
