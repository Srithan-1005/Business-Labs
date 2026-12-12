"use client";

import { useEffect, useState } from "react";
import { apiFetch, TASK1_URL, TASK2_URL, TASK3_URL } from "@/lib/api";

export default function AuditPage() {
  const [logs, setLogs] = useState<any[]>([]);
  const [runs, setRuns] = useState<any[]>([]);

  useEffect(() => {
    Promise.all([
      apiFetch<any>(`${TASK1_URL}/api/v1/audit`).catch(() => ({ audit_logs: [], model_runs: [] })),
      apiFetch<any>(`${TASK2_URL}/api/v1/audit`).catch(() => ({ audit_logs: [], model_runs: [] })),
      apiFetch<any>(`${TASK3_URL}/api/v1/audit`).catch(() => ({ audit_logs: [], model_runs: [] })),
    ]).then(([t1, t2, t3]) => {
      const mergedLogs = [
        ...(t1.audit_logs || []).map((x: any) => ({ ...x, service: "Task 1" })),
        ...(t2.audit_logs || []).map((x: any) => ({ ...x, service: "Task 2" })),
        ...(t3.audit_logs || []).map((x: any) => ({ ...x, service: "Task 3" })),
      ].sort((a, b) => new Date(b.created_at).getTime() - new Date(a.created_at).getTime());

      const mergedRuns = [
        ...(t1.model_runs || []).map((x: any) => ({ ...x, service: "Task 1" })),
        ...(t2.model_runs || []).map((x: any) => ({ ...x, service: "Task 2" })),
        ...(t3.model_runs || []).map((x: any) => ({ ...x, service: "Task 3" })),
      ].sort((a, b) => new Date(b.created_at).getTime() - new Date(a.created_at).getTime());

      setLogs(mergedLogs.slice(0, 50));
      setRuns(mergedRuns.slice(0, 50));
    });
  }, []);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-slate-900">Activity & Audit Log</h1>
        <p className="text-sm text-slate-500">Traceable AI model runs, human approvals, escalations, and autonomy transitions.</p>
      </div>

      <div className="bg-white border border-slate-200 rounded-lg p-5 space-y-3">
        <h2 className="text-sm font-semibold text-slate-900">Recent AI Model Runs ({runs.length})</h2>
        <div className="overflow-x-auto">
          <table className="w-full text-xs text-left border border-slate-200">
            <thead className="bg-slate-50 border-b border-slate-200">
              <tr>
                <th className="p-2">Service</th>
                <th className="p-2">Step</th>
                <th className="p-2">Model</th>
                <th className="p-2">Prompt</th>
                <th className="p-2">Latency</th>
                <th className="p-2">Mode</th>
              </tr>
            </thead>
            <tbody>
              {runs.map((r, i) => (
                <tr key={i} className="border-b border-slate-100">
                  <td className="p-2 font-medium">{r.service}</td>
                  <td className="p-2">{r.workflow_step}</td>
                  <td className="p-2">{r.model_id}</td>
                  <td className="p-2">{r.prompt_version}</td>
                  <td className="p-2">{r.latency_ms} ms</td>
                  <td className="p-2">{r.mode}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="bg-white border border-slate-200 rounded-lg p-5 space-y-3">
        <h2 className="text-sm font-semibold text-slate-900">Audit Events ({logs.length})</h2>
        <div className="space-y-2">
          {logs.map((l, i) => (
            <div key={i} className="text-xs border border-slate-200 rounded p-2.5 flex justify-between">
              <div>
                <span className="font-semibold text-slate-900">[{l.service}] {l.event_type}</span> by {l.actor}
              </div>
              <span className="text-slate-500">{new Date(l.created_at).toLocaleString()}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
