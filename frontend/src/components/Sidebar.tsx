"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Activity,
  BarChart3,
  BookOpen,
  FileText,
  Inbox,
  LayoutDashboard,
  Settings,
  ShieldCheck,
} from "lucide-react";

const NAV_ITEMS = [
  { href: "/", label: "Overview", icon: LayoutDashboard },
  { href: "/knowledge", label: "Knowledge Brain", icon: BookOpen },
  { href: "/inbox", label: "Inbox Agent", icon: Inbox },
  { href: "/meetings", label: "Meeting to Scope", icon: FileText },
  { href: "/evaluations", label: "Evaluations", icon: BarChart3 },
  { href: "/audit", label: "Activity & Audit", icon: Activity },
  { href: "/settings", label: "Settings", icon: Settings },
];

export function Sidebar() {
  const pathname = usePathname();

  return (
    <aside className="w-64 shrink-0 border-r border-slate-200 bg-white flex flex-col justify-between min-h-screen">
      <div>
        <div className="px-5 py-5 border-b border-slate-200 flex items-center gap-2.5">
          <div className="w-8 h-8 rounded-lg bg-slate-900 text-white flex items-center justify-center">
            <ShieldCheck className="w-4 h-4" />
          </div>
          <div>
            <div className="text-sm font-semibold text-slate-900 leading-tight">AI Tech Consultant</div>
            <div className="text-xs text-slate-500">Operations Platform</div>
          </div>
        </div>
        <nav className="p-3 space-y-1">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = pathname === item.href;
            return (
              <Link
                key={item.href}
                href={item.href}
                className={`flex items-center gap-3 px-3 py-2 rounded-md text-sm font-medium transition-colors ${
                  active
                    ? "bg-slate-900 text-white"
                    : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                }`}
              >
                <Icon className="w-4 h-4" />
                <span>{item.label}</span>
              </Link>
            );
          })}
        </nav>
      </div>
      <div className="p-4 border-t border-slate-200 text-xs text-slate-500">
        <div className="font-medium text-slate-700">Architecture</div>
        <div>Task 1 (8001) · Task 2 (8002) · Task 3 (8003)</div>
      </div>
    </aside>
  );
}
