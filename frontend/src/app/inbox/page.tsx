"use client";

import { useEffect, useState } from "react";
import { AlertTriangle, Check, Edit3, Play, Shield, XCircle } from "lucide-react";
import { apiFetch, TASK2_URL } from "@/lib/api";

export default function InboxAgentPage() {
  const [emails, setEmails] = useState<any[]>([]);
  const [selected, setSelected] = useState<any | null>(null);
  const [autonomy, setAutonomy] = useState<any | null>(null);
  const [filterStatus, setFilterStatus] = useState("");
  const [searchQ, setSearchQ] = useState("");
  const [draftText, setDraftText] = useState("");
  const [feedbackText, setFeedbackText] = useState("");
  const [busy, setBusy] = useState(false);

  async function loadAll() {
    const [list, auto] = await Promise.all([
      apiFetch<any[]>(`${TASK2_URL}/api/v1/inbox/emails`),
      apiFetch<any>(`${TASK2_URL}/api/v1/autonomy`),
    ]);
    setEmails(list);
    setAutonomy(auto);
    if (selected) {
      const refreshed = list.find((e) => e.id === selected.id);
      if (refreshed) {
        setSelected(refreshed);
        setDraftText(refreshed.ai_draft?.reply_body || "");
      }
    } else if (list.length > 0) {
      setSelected(list[0]);
      setDraftText(list[0].ai_draft?.reply_body || "");
    }
  }

  useEffect(() => {
    loadAll().catch(() => {});
  }, []);

  async function handleProcess(id: string) {
    setBusy(true);
    try {
      const updated = await apiFetch<any>(`${TASK2_URL}/api/v1/inbox/emails/${id}/process`, { method: "POST" });
      setSelected(updated);
      setDraftText(updated.ai_draft?.reply_body || "");
      await loadAll();
    } finally {
      setBusy(false);
    }
  }

  async function handleReview(action: "approve" | "edit" | "reject" | "escalate" | "regenerate") {
    if (!selected) return;
    setBusy(true);
    try {
      const updated = await apiFetch<any>(`${TASK2_URL}/api/v1/inbox/emails/${selected.id}/review`, {
        method: "POST",
        body: JSON.stringify({
          action,
          final_reply: draftText,
          reviewer: "Operations Reviewer",
          feedback: feedbackText || undefined,
        }),
      });
      setSelected(updated);
      setDraftText(updated.ai_draft?.reply_body || draftText);
      setFeedbackText("");
      await loadAll();
    } finally {
      setBusy(false);
    }
  }

  async function handleToggleAutonomy(categoryKey: string, enable: boolean) {
    await apiFetch(`${TASK2_URL}/api/v1/autonomy/toggle`, {
      method: "POST",
      body: JSON.stringify({ category_key: categoryKey, enable, actor: "Admin" }),
    });
    await loadAll();
  }

  const filtered = emails.filter((e) => {
    if (filterStatus && e.status !== filterStatus) return false;
    if (searchQ && !`${e.subject} ${e.customer_name} ${e.body}`.toLowerCase().includes(searchQ.toLowerCase())) {
      return false;
    }
    return true;
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-slate-900">Task 2: Inbox Agent</h1>
        <p className="text-sm text-slate-500">
          52 customer email fixtures, Task 1 Knowledge Brain integration, human review, and 20-approval autonomy governance.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        {/* Left List */}
        <div className="lg:col-span-4 bg-white border border-slate-200 rounded-lg p-4 space-y-3">
          <div className="flex gap-2">
            <input
              value={searchQ}
              onChange={(e) => setSearchQ(e.target.value)}
              placeholder="Search inbox..."
              className="flex-1 px-2.5 py-1.5 text-xs border border-slate-300 rounded-md"
            />
            <select
              value={filterStatus}
              onChange={(e) => setFilterStatus(e.target.value)}
              className="px-2 py-1.5 text-xs border border-slate-300 rounded-md"
            >
              <option value="">All ({emails.length})</option>
              <option value="new">New</option>
              <option value="drafted">Drafted</option>
              <option value="approved">Approved</option>
              <option value="edited_approved">Edited</option>
              <option value="escalated">Escalated</option>
            </select>
          </div>

          <div className="space-y-2 max-h-[600px] overflow-y-auto">
            {filtered.map((email) => (
              <button
                key={email.id}
                onClick={() => {
                  setSelected(email);
                  setDraftText(email.ai_draft?.reply_body || "");
                }}
                className={`w-full text-left p-3 rounded-md border text-xs transition-colors ${
                  selected?.id === email.id
                    ? "border-slate-900 bg-slate-50"
                    : "border-slate-200 hover:bg-slate-50"
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold text-slate-900 truncate">{email.customer_name}</span>
                  <span className="px-1.5 py-0.5 rounded bg-slate-100 text-slate-700 capitalize">{email.status}</span>
                </div>
                <div className="font-medium text-slate-800 truncate mt-1">{email.subject}</div>
                <div className="text-slate-500 truncate mt-0.5">{email.sample_id || "Incoming"}</div>
              </button>
            ))}
          </div>
        </div>

        {/* Right Detail */}
        <div className="lg:col-span-8 space-y-4">
          {selected ? (
            <div className="bg-white border border-slate-200 rounded-lg p-5 space-y-4">
              <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-200 pb-4">
                <div>
                  <h2 className="text-lg font-semibold text-slate-900">{selected.subject}</h2>
                  <div className="text-xs text-slate-500 mt-0.5">
                    From: {selected.customer_name} &lt;{selected.sender_address}&gt;
                  </div>
                </div>
                <button
                  onClick={() => handleProcess(selected.id)}
                  disabled={busy}
                  className="inline-flex items-center gap-1.5 px-3.5 py-2 text-xs font-medium bg-slate-900 text-white rounded-md hover:bg-slate-800 disabled:opacity-50"
                >
                  <Play className="w-3.5 h-3.5" />
                  {selected.ai_draft ? "Re-run Classification & Draft" : "Classify & Draft Reply"}
                </button>
              </div>

              <div className="text-sm text-slate-700 bg-slate-50 p-3.5 rounded-md border border-slate-200 whitespace-pre-wrap">
                {selected.body}
              </div>

              {selected.classification && (
                <div className="grid grid-cols-2 md:grid-cols-4 gap-2 text-xs">
                  <div className="p-2.5 rounded bg-slate-50 border border-slate-200">
                    <div className="text-slate-500">Intent</div>
                    <div className="font-semibold text-slate-900">{selected.classification.intent}</div>
                  </div>
                  <div className="p-2.5 rounded bg-slate-50 border border-slate-200">
                    <div className="text-slate-500">Urgency</div>
                    <div className="font-semibold text-slate-900 uppercase">{selected.classification.urgency}</div>
                  </div>
                  <div className="p-2.5 rounded bg-slate-50 border border-slate-200">
                    <div className="text-slate-500">Risk</div>
                    <div className={`font-semibold uppercase ${selected.classification.risk === "high" ? "text-red-600" : "text-slate-900"}`}>
                      {selected.classification.risk}
                    </div>
                  </div>
                  <div className="p-2.5 rounded bg-slate-50 border border-slate-200">
                    <div className="text-slate-500">Human Review</div>
                    <div className="font-semibold text-slate-900">
                      {selected.classification.requires_human_approval ? "Mandatory" : "Standard"}
                    </div>
                  </div>
                </div>
              )}

              {selected.knowledge_evidence && (
                <div className="border border-slate-200 rounded-md p-3 text-xs space-y-1.5">
                  <div className="font-semibold text-slate-900">
                    Knowledge Brain Evidence ({selected.knowledge_evidence.available ? `Confidence ${Math.round(selected.knowledge_evidence.confidence * 100)}%` : "Unavailable"})
                  </div>
                  {selected.knowledge_evidence.error ? (
                    <div className="text-red-700">{selected.knowledge_evidence.error}</div>
                  ) : (
                    <div className="text-slate-600">
                      {selected.knowledge_evidence.citations?.map((c: any) => c.article_title).join(", ") || "No matching citations"}
                    </div>
                  )}
                </div>
              )}

              {selected.ai_draft && (
                <div className="space-y-3 pt-2 border-t border-slate-200">
                  <div className="flex items-center justify-between text-xs text-slate-500">
                    <span>AI Draft ({selected.ai_draft.model_id} · {selected.ai_draft.prompt_version} · {selected.ai_draft.mode})</span>
                    <span>Demo mode: emails are never sent externally</span>
                  </div>
                  <textarea
                    rows={7}
                    value={draftText}
                    onChange={(e) => setDraftText(e.target.value)}
                    className="w-full p-3 text-sm border border-slate-300 rounded-md font-sans"
                  />
                  <input
                    value={feedbackText}
                    onChange={(e) => setFeedbackText(e.target.value)}
                    placeholder="Optional reviewer feedback note..."
                    className="w-full px-3 py-1.5 text-xs border border-slate-300 rounded-md"
                  />
                  <div className="flex flex-wrap gap-2">
                    <button
                      onClick={() => handleReview("approve")}
                      disabled={busy}
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium bg-emerald-700 text-white rounded-md hover:bg-emerald-800"
                    >
                      <Check className="w-3.5 h-3.5" /> Approve & Save
                    </button>
                    <button
                      onClick={() => handleReview("edit")}
                      disabled={busy}
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium bg-slate-900 text-white rounded-md hover:bg-slate-800"
                    >
                      <Edit3 className="w-3.5 h-3.5" /> Save Edited Reply
                    </button>
                    <button
                      onClick={() => handleReview("escalate")}
                      disabled={busy}
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium bg-amber-600 text-white rounded-md hover:bg-amber-700"
                    >
                      <AlertTriangle className="w-3.5 h-3.5" /> Escalate
                    </button>
                    <button
                      onClick={() => handleReview("reject")}
                      disabled={busy}
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium bg-red-600 text-white rounded-md hover:bg-red-700"
                    >
                      <XCircle className="w-3.5 h-3.5" /> Reject
                    </button>
                  </div>
                </div>
              )}
            </div>
          ) : (
            <div className="bg-white border border-slate-200 rounded-lg p-8 text-sm text-slate-500">
              Select an email from the inbox to inspect or process.
            </div>
          )}

          {/* Autonomy Panel */}
          <div className="bg-white border border-slate-200 rounded-lg p-5 space-y-3">
            <div className="flex items-center gap-2 text-sm font-semibold text-slate-900">
              <Shield className="w-4 h-4" />
              20-Approval Autonomy Governance (Threshold: {autonomy?.threshold ?? 20})
            </div>
            {autonomy?.categories?.length ? (
              <div className="space-y-2">
                {autonomy.categories.map((c: any) => (
                  <div key={c.category_key} className="flex items-center justify-between text-xs border border-slate-200 rounded p-2.5">
                    <div>
                      <div className="font-semibold text-slate-900">{c.category_key}</div>
                      <div className="text-slate-500">
                        Consecutive Unchanged Approvals: {c.consecutive_unchanged_approvals} / {c.threshold} · Status: <strong>{c.status}</strong>
                      </div>
                    </div>
                    {!c.high_risk_excluded && c.eligible && (
                      <button
                        onClick={() => handleToggleAutonomy(c.category_key, c.status !== "enabled")}
                        className="px-2.5 py-1 rounded bg-slate-900 text-white"
                      >
                        {c.status === "enabled" ? "Suspend" : "Enable Autonomy"}
                      </button>
                    )}
                  </div>
                ))}
              </div>
            ) : (
              <div className="text-xs text-slate-500">Process and approve emails to track category autonomy counters.</div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
