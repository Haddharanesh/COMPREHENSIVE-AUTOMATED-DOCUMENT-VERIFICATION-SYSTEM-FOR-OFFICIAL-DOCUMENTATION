import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export function formatDate(value?: string | null) {
  if (!value) return "—";
  try {
    return new Date(value).toLocaleString();
  } catch {
    return value;
  }
}

export function riskColor(category?: string | null) {
  switch (category) {
    case "Low Risk":
      return "text-emerald-700 bg-emerald-50 border-emerald-200";
    case "Medium Risk":
      return "text-amber-700 bg-amber-50 border-amber-200";
    case "High Risk":
      return "text-rose-700 bg-rose-50 border-rose-200";
    default:
      return "text-violet-700 bg-violet-50 border-violet-200";
  }
}

export const chartTooltipStyle = {
  background: "#ffffff",
  border: "1px solid #ddd6fe",
  borderRadius: 12,
  color: "#1f1635",
  boxShadow: "0 8px 20px rgba(124, 58, 237, 0.08)",
};

export const chartTick = { fill: "#6b7280", fontSize: 11 };
