"use client";

import { useEffect, useState } from "react";

import { api } from "@/services/api";

export function ProtectedImage({
  documentId,
  kind,
  alt,
  className,
}: {
  documentId: number;
  kind: "original" | "processed" | "ela" | "back" | "highlight";
  alt: string;
  className?: string;
}) {
  const [src, setSrc] = useState<string | null>(null);
  const [error, setError] = useState(false);

  useEffect(() => {
    let objectUrl: string | null = null;
    let cancelled = false;
    api
      .fetchProtectedBlob(api.imageUrl(documentId, kind))
      .then((blob) => {
        if (cancelled) return;
        objectUrl = URL.createObjectURL(blob);
        setSrc(objectUrl);
      })
      .catch(() => {
        if (!cancelled) setError(true);
      });
    return () => {
      cancelled = true;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [documentId, kind]);

  if (error) {
    return (
      <div className="flex h-48 items-center justify-center rounded-xl border border-violet-100 bg-[#faf8ff] text-sm text-[var(--muted)]">
        Image unavailable
      </div>
    );
  }

  if (!src) {
    return (
      <div className="flex h-48 items-center justify-center rounded-xl border border-violet-100 bg-[#faf8ff] text-sm text-[var(--muted)]">
        Loading…
      </div>
    );
  }

  return (
    // eslint-disable-next-line @next/next/no-img-element
    <img src={src} alt={alt} className={className} />
  );
}
