"use client";

import {
  FileSearch,
  History,
  LayoutDashboard,
  LogOut,
  ShieldAlert,
  Target,
  Upload,
} from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";

import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { clearToken } from "@/services/api";

const links = [
  { href: "/", label: "Dashboard", icon: LayoutDashboard },
  { href: "/upload", label: "Upload", icon: Upload },
  { href: "/history", label: "History", icon: History },
  { href: "/outcomes", label: "Outcomes", icon: Target },
];

export function Sidebar() {
  const pathname = usePathname();
  const router = useRouter();

  return (
    <aside className="glass sticky top-0 flex h-screen w-64 shrink-0 flex-col border-r border-violet-100 p-5">
      <div className="mb-8">
        <div className="mb-2 flex items-center gap-2 text-violet-600">
          <ShieldAlert className="h-5 w-5" />
          <span className="text-xs uppercase tracking-[0.2em]">Zendha</span>
        </div>
        <h1 className="text-xl font-semibold leading-tight text-slate-900">
          <span className="glow-text">DocIntel</span>
        </h1>
        <p className="mt-1 text-xs text-[var(--muted)]">
          AI document screening
        </p>
      </div>

      <nav className="flex flex-1 flex-col gap-1">
        {links.map(({ href, label, icon: Icon }) => {
          const active = pathname === href;
          return (
            <Link
              key={href}
              href={href}
              className={cn(
                "flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm transition",
                active
                  ? "border border-violet-200 bg-violet-50 text-violet-800"
                  : "text-slate-600 hover:bg-violet-50/70 hover:text-violet-800"
              )}
            >
              <Icon className="h-4 w-4" />
              {label}
            </Link>
          );
        })}
      </nav>

      <div className="mt-auto space-y-3 border-t border-violet-100 pt-4">
        <div className="rounded-xl border border-amber-200 bg-amber-50 p-3 text-[11px] leading-relaxed text-amber-900">
          <div className="mb-1 flex items-center gap-1.5 font-medium text-amber-800">
            <FileSearch className="h-3.5 w-3.5" />
            Screening only
          </div>
          Preliminary AI indicators — not official government verification.
        </div>
        <Button
          variant="secondary"
          className="w-full"
          onClick={() => {
            clearToken();
            router.push("/login");
          }}
        >
          <LogOut className="h-4 w-4" />
          Sign out
        </Button>
      </div>
    </aside>
  );
}
