"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { AlertTriangle, BookOpen, CheckCircle2, FileText, Inbox, RefreshCw } from "lucide-react";
import { apiFetch, TASK1_URL, TASK2_URL, TASK3_URL } from "@/lib/api";

interface OverviewData {
  kb: any | null;
  inbox: any | null;
  meetings: any | null;
  errors: string[];
}

export default function OverviewPage() {
  const [data, setData] = useState<OverviewData>({ kb: null, inbox: null, meetings: null, errors: [] });
  const [loading, setLoading] = useState(true);

  async function loadAll() {
    setLoading(true);
    const errors: string[] = [];
    const [kb, inbox, meetings] = await Promise.all([
      apiFetch<any>(`${TASK1_URL}/api/v1/knowledge/stats`).catch((e) => {
        errors.push(`Task 1 (8001): ${e.message}`);
        return null;
      }),
      apiFetch<any>(`${TASK2_URL}/api/v1/inbox/stats`).catch((e) => {
        errors.push(`Task 2 (8002): ${e.message}`);
        return null;
      }),
      apiFetch<any>(`${TASK3_URL}/api/v1/meetings/stats/summary`).catch((e) => {
        errors.push(`Task 3 (8003): ${e.message}`);
        return null;
      }),
    ]);
    setData({ kb, inbox, meetings, errors });
    setLoading(false);
  }

  useEffect(() => {
    loadAll();
  }, []);

  const isDemo = data.kb?.mode === "demo" || data.inbox?.mode === "demo" || data.meetings?.mode === "demo";

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-slate-900">Operations Overview</h1>
          <p className="text-sm text-slate-500 mt-1">
            Live status across Knowledge Brain, Inbox Agent, and Meeting-to-Scope services.
          </p>
        </div>
        <button
          onClick={loadAll}
          className="inline-flex items-center gap-2 px-3.5 py-2 text-sm font-medium bg-white border border-slate-200 rounded-md hover:bg-slate-50"
        >
          <RefreshCw className={`w-4 h-4 ${loading ? "animate-spin" : ""}`} />
          Refresh
        </button>
      </div>

      {isDemo && (
        <div className="rounded-lg border border-amber-200 bg-amber-50 p-4 flex items-start gap-3 text-sm text-amber-900">
          <AlertTriangle className="w-5 h-5 text-amber-600 shrink-0 mt-0.5" />
          <div>
            <span className="font-semibold">Demo Mode Active:</span>{" "}
            <code>ANTHROPIC_API_KEY</code> is not configured. AI workflows are running with clearly labeled deterministic Demo Mode adapters, and no external emails are sent.
          </div>
        </div>
      )}

      {data.errors.length > 0 && (
        <div className="rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-800 space-y-1">
          <div className="font-semibold">Service Connectivity Warnings</div>
          {data.errors.map((err, i) => (
            <div key={i}>{err}</div>
          ))}
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
        {/* Task 1 Card */}
        <div className="bg-white border border-slate-200 rounded-lg p-5 space-y-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2 font-semibold text-slate-900">
              <BookOpen className="w-4 h-4 text-slate-700" />
              Task 1: Knowledge Brain
            </div>
            <span className={`text-xs px-2 py-0.5 rounded-full font-medium ${data.kb ? "bg-emerald-50 text-emerald-700" : "bg-red-50 text-red-700"}`}>
              {data.kb ? "Online" : "Offline"}
            </span>
          </div>
          <div className="grid grid-cols-2 gap-3 text-sm">
            <div>
              <div className="text-slate-500">Active Articles</div>
              <div className="text-xl font-semibold">{data.kb?.active_articles ?? "—"}</div>
            </div>
            <div>
              <div className="text-slate-500">Indexed Chunks</div>
              <div className="text-xl font-semibold">{data.kb?.active_chunks ?? "—"}</div>
            </div>
            <div>
              <div className="text-slate-500">Questions Answered</div>
              <div className="text-xl font-semibold">{data.kb?.total_queries ?? "—"}</div>
            </div>
            <div>
              <div className="text-slate-500">Open Escalations</div>
              <div className="text-xl font-semibold text-amber-600">{data.kb?.open_escalations ?? "—"}</div>
            </div>
          </div>
          <Link href="/knowledge" className="block text-sm font-medium text-slate-900 hover:underline">
            Open Knowledge Brain →
          </Link>
        </div>

        {/* Task 2 Card */}
        <div className="bg-white border border-slate-200 rounded-lg p-5 space-y-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2 font-semibold text-slate-900">
              <Inbox className="w-4 h-4 text-slate-700" />
              Task 2: Inbox Agent
            </div>
            <span className={`text-xs px-2 py-0.5 rounded-full font-medium ${data.inbox ? "bg-emerald-50 text-emerald-700" : "bg-red-50 text-red-700"}`}>
              {data.inbox ? "Online" : "Offline"}
            </span>
          </div>
          <div className="grid grid-cols-2 gap-3 text-sm">
            <div>
              <div className="text-slate-500">Total Emails</div>
              <div className="text-xl font-semibold">{data.inbox?.total_emails ?? "—"}</div>
            </div>
            <div>
              <div className="text-slate-500">Awaiting Review</div>
              <div className="text-xl font-semibold text-amber-600">{data.inbox?.drafted_awaiting_review ?? "—"}</div>
            </div>
            <div>
              <div className="text-slate-500">Approval Rate</div>
              <div className="text-xl font-semibold">{data.inbox ? `${Math.round(data.inbox.approval_rate * 100)}%` : "—"}</div>
            </div>
            <div>
              <div className="text-slate-500">Autonomy Eligible</div>
              <div className="text-xl font-semibold">{data.inbox?.autonomy_eligible_categories ?? "—"}</div>
            </div>
          </div>
          <Link href="/inbox" className="block text-sm font-medium text-slate-900 hover:underline">
            Open Inbox Agent →
          </Link>
        </div>

        {/* Task 3 Card */}
        <div className="bg-white border border-slate-200 rounded-lg p-5 space-y-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2 font-semibold text-slate-900">
              <FileText className="w-4 h-4 text-slate-700" />
              Task 3: Meeting to Scope
            </div>
            <span className={`text-xs px-2 py-0.5 rounded-full font-medium ${data.meetings ? "bg-emerald-50 text-emerald-700" : "bg-red-50 text-red-700"}`}>
              {data.meetings ? "Online" : "Offline"}
            </span>
          </div>
          <div className="grid grid-cols-2 gap-3 text-sm">
            <div>
              <div className="text-slate-500">Total Meetings</div>
              <div className="text-xl font-semibold">{data.meetings?.total_meetings ?? "—"}</div>
            </div>
            <div>
              <div className="text-slate-500">Completed</div>
              <div className="text-xl font-semibold">{data.meetings?.completed_meetings ?? "—"}</div>
            </div>
            <div>
              <div className="text-slate-500">SOWs Awaiting Approval</div>
              <div className="text-xl font-semibold text-amber-600">{data.meetings?.sows_awaiting_approval ?? "—"}</div>
            </div>
            <div>
              <div className="text-slate-500">Approved Baselines</div>
              <div className="text-xl font-semibold text-emerald-700">{data.meetings?.approved_sows ?? "—"}</div>
            </div>
          </div>
          <Link href="/meetings" className="block text-sm font-medium text-slate-900 hover:underline">
            Open Meeting to Scope →
          </Link>
        </div>
      </div>

      <div className="bg-white border border-slate-200 rounded-lg p-5">
        <h2 className="text-sm font-semibold text-slate-900 mb-3">Platform Integration Architecture</h2>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-sm text-slate-600">
          <div className="flex items-start gap-2.5">
            <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0 mt-0.5" />
            <div>
              <span className="font-medium text-slate-900">Single Source of Truth:</span> Tasks 2 and 3 query Task 1 strictly over HTTP APIs; zero duplicated RAG logic.
            </div>
          </div>
          <div className="flex items-start gap-2.5">
            <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0 mt-0.5" />
            <div>
              <span className="font-medium text-slate-900">Human-in-the-Loop:</span> Escalations, 20-approval email autonomy, and SOW baseline approvals are explicit and auditable.
            </div>
          </div>
          <div className="flex items-start gap-2.5">
            <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0 mt-0.5" />
            <div>
              <span className="font-medium text-slate-900">Deterministic Guardrails:</span> Estimate totals, confidence calibration, and autonomy counters run in code, not LLM guesswork.
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
