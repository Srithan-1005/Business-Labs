"use client";

import { useEffect, useState } from "react";
import { BarChart3, CheckCircle2, XCircle } from "lucide-react";

export default function EvaluationsPage() {
  const [data, setData] = useState<any | null>(null);

  useEffect(() => {
    fetch("/api/evals")
      .then((r) => r.json())
      .then(setData)
      .catch(() => {});
  }, []);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-slate-900">Evaluations & Model Comparisons</h1>
        <p className="text-sm text-slate-500">
          Measured evaluation runs (20+ cases per task) with real latency, pass rates, and model comparison results.
        </p>
      </div>

      {!data?.generated_at ? (
        <div className="bg-white border border-slate-200 rounded-lg p-6 text-sm text-slate-600">
          No evaluation run recorded yet. Run <code>python shared/evaluation/run_evals.py</code> to generate real metrics.
        </div>
      ) : (
        <>
          <div className="text-xs text-slate-500">
            Last measured run: <strong>{data.generated_at}</strong> · Mode: <strong>{data.mode}</strong>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            {Object.entries(data.tasks || {}).map(([taskName, summary]: [string, any]) => (
              <div key={taskName} className="bg-white border border-slate-200 rounded-lg p-5 space-y-2">
                <div className="flex items-center gap-2 font-semibold text-slate-900">
                  <BarChart3 className="w-4 h-4" />
                  {taskName}
                </div>
                <div className="text-2xl font-semibold">
                  {summary.passed}/{summary.total_cases} Passed ({Math.round((summary.pass_rate || 0) * 100)}%)
                </div>
                <div className="text-xs text-slate-500">
                  Avg Latency: {summary.avg_latency_ms} ms · Est. Cost: ${summary.total_cost_usd}
                </div>
              </div>
            ))}
          </div>

          {data.model_comparisons?.length > 0 && (
            <div className="bg-white border border-slate-200 rounded-lg p-5 space-y-3">
              <h2 className="text-sm font-semibold text-slate-900">Model Option Comparison</h2>
              <table className="w-full text-xs text-left border border-slate-200">
                <thead className="bg-slate-50 border-b border-slate-200">
                  <tr>
                    <th className="p-2.5">Model ID</th>
                    <th className="p-2.5">Task</th>
                    <th className="p-2.5">Cases</th>
                    <th className="p-2.5">Pass Rate</th>
                    <th className="p-2.5">Avg Latency</th>
                    <th className="p-2.5">Mode</th>
                  </tr>
                </thead>
                <tbody>
                  {data.model_comparisons.map((m: any, idx: number) => (
                    <tr key={idx} className="border-b border-slate-100">
                      <td className="p-2.5 font-medium">{m.model_id}</td>
                      <td className="p-2.5">{m.task}</td>
                      <td className="p-2.5">{m.cases}</td>
                      <td className="p-2.5">{Math.round(m.pass_rate * 100)}%</td>
                      <td className="p-2.5">{m.avg_latency_ms} ms</td>
                      <td className="p-2.5">{m.mode}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {data.failures?.length > 0 && (
            <div className="bg-white border border-slate-200 rounded-lg p-5 space-y-2">
              <h2 className="text-sm font-semibold text-slate-900">Recorded Failure Cases</h2>
              {data.failures.map((f: any, idx: number) => (
                <div key={idx} className="text-xs border border-red-200 bg-red-50 rounded p-2.5 flex items-start gap-2">
                  <XCircle className="w-4 h-4 text-red-600 shrink-0 mt-0.5" />
                  <div>
                    <strong>{f.case_id}:</strong> {f.reason}
                  </div>
                </div>
              ))}
            </div>
          )}

          {(!data.failures || data.failures.length === 0) && (
            <div className="bg-emerald-50 border border-emerald-200 rounded-lg p-4 text-xs text-emerald-900 flex items-center gap-2">
              <CheckCircle2 className="w-4 h-4 text-emerald-700" /> All {Object.values(data.tasks || {}).reduce((acc: number, t: any) => acc + (t.total_cases || 0), 0)} deterministic & workflow evaluation cases passed.
            </div>
          )}
        </>
      )}
    </div>
  );
}
