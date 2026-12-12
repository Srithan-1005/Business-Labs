"use client";

import { useEffect, useState } from "react";
import { apiFetch, TASK1_URL, TASK2_URL, TASK3_URL } from "@/lib/api";

export default function SettingsPage() {
  const [health, setHealth] = useState<any[]>([]);
  const [kbSettings, setKbSettings] = useState<any | null>(null);

  useEffect(() => {
    Promise.all([
      apiFetch<any>(`${TASK1_URL}/health`).catch((e) => ({ service: "task1", status: "offline", error: e.message })),
      apiFetch<any>(`${TASK2_URL}/health`).catch((e) => ({ service: "task2", status: "offline", error: e.message })),
      apiFetch<any>(`${TASK3_URL}/health`).catch((e) => ({ service: "task3", status: "offline", error: e.message })),
      apiFetch<any>(`${TASK1_URL}/api/v1/settings`).catch(() => null),
    ]).then(([h1, h2, h3, s]) => {
      setHealth([h1, h2, h3]);
      setKbSettings(s);
    });
  }, []);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-slate-900">Platform Settings & Health</h1>
        <p className="text-sm text-slate-500">Environment configuration status across all services. API secrets are never displayed.</p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {health.map((h, i) => (
          <div key={i} className="bg-white border border-slate-200 rounded-lg p-4 text-xs space-y-1.5">
            <div className="font-semibold text-sm text-slate-900">{h.service}</div>
            <div>Status: <strong>{h.status}</strong></div>
            {h.mode && <div>Mode: <strong>{h.mode}</strong></div>}
            <div>Anthropic Configured: <strong>{String(Boolean(h.anthropic_configured))}</strong></div>
          </div>
        ))}
      </div>

      {kbSettings && (
        <div className="bg-white border border-slate-200 rounded-lg p-5 text-xs space-y-2">
          <h2 className="text-sm font-semibold text-slate-900">Model & Ingestion Configuration</h2>
          <div>Primary Model: <code>{kbSettings.models?.primary}</code></div>
          <div>Fast Model: <code>{kbSettings.models?.fast}</code></div>
          <div>Vision Model: <code>{kbSettings.models?.vision}</code></div>
          <div>Embedding Provider: <code>{kbSettings.embedding_provider}</code></div>
          <div>Daily Sitemap Refresh: <strong>{String(kbSettings.daily_refresh_enabled)}</strong></div>
          <div>Sitemap URL: <code>{kbSettings.sitemap_url}</code></div>
        </div>
      )}
    </div>
  );
}
