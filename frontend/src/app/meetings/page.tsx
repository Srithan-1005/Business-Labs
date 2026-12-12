"use client";

import { useEffect, useState } from "react";
import { CheckCircle2, FileText, GitCompare, Play, Upload } from "lucide-react";
import { apiFetch, TASK3_URL } from "@/lib/api";

export default function MeetingsPage() {
  const [meetings, setMeetings] = useState<any[]>([]);
  const [selected, setSelected] = useState<any | null>(null);
  const [title, setTitle] = useState("");
  const [clientName, setClientName] = useState("");
  const [transcript, setTranscript] = useState("");
  const [busy, setBusy] = useState(false);
  const [tab, setTab] = useState<"requirements" | "feasibility" | "sow" | "estimate" | "proposal" | "changes">("requirements");

  async function loadMeetings() {
    const list = await apiFetch<any[]>(`${TASK3_URL}/api/v1/meetings`);
    setMeetings(list);
    if (selected) {
      const updated = list.find((m) => m.id === selected.id);
      if (updated) setSelected(updated);
    } else if (list.length > 0) {
      setSelected(list[0]);
    }
  }

  useEffect(() => {
    loadMeetings().catch(() => {});
  }, []);

  async function handleCreate(e: React.FormEvent) {
    e.preventDefault();
    if (!title.trim() || !clientName.trim() || transcript.trim().length < 20) return;
    setBusy(true);
    try {
      const created = await apiFetch<any>(`${TASK3_URL}/api/v1/meetings`, {
        method: "POST",
        body: JSON.stringify({ title, client_name: clientName, meeting_type: "initial", transcript_text: transcript }),
      });
      setTitle("");
      setClientName("");
      setTranscript("");
      setSelected(created);
      await loadMeetings();
    } finally {
      setBusy(false);
    }
  }

  async function handleProcess(id: string) {
    setBusy(true);
    try {
      const updated = await apiFetch<any>(`${TASK3_URL}/api/v1/meetings/${id}/process`, { method: "POST" });
      setSelected(updated);
      await loadMeetings();
    } finally {
      setBusy(false);
    }
  }

  async function handleApproval(action: "approve" | "reject" | "request_revision") {
    if (!selected?.latest_version) return;
    setBusy(true);
    try {
      await apiFetch(`${TASK3_URL}/api/v1/meetings/${selected.id}/versions/${selected.latest_version.id}/approval`, {
        method: "POST",
        body: JSON.stringify({ action, actor: "Solutions Director" }),
      });
      await loadMeetings();
    } finally {
      setBusy(false);
    }
  }

  const v = selected?.latest_version;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-slate-900">Task 3: Meeting to Scope of Work</h1>
        <p className="text-sm text-slate-500">
          Multi-agent pipeline: Transcript Analyst → Task 1 Feasibility → SOW → Deterministic Estimates → Proposal → Follow-up Change Detection.
        </p>
      </div>

      {/* Upload / New Transcript */}
      <form onSubmit={handleCreate} className="bg-white border border-slate-200 rounded-lg p-4 space-y-3">
        <div className="text-xs font-semibold uppercase tracking-wider text-slate-500 flex items-center gap-1.5">
          <Upload className="w-3.5 h-3.5" /> New Meeting Transcript
        </div>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          <input
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="Meeting title (e.g., Acme Discovery Call)"
            className="px-3 py-1.5 text-sm border border-slate-300 rounded-md"
          />
          <input
            value={clientName}
            onChange={(e) => setClientName(e.target.value)}
            placeholder="Client name"
            className="px-3 py-1.5 text-sm border border-slate-300 rounded-md"
          />
        </div>
        <textarea
          rows={3}
          value={transcript}
          onChange={(e) => setTranscript(e.target.value)}
          placeholder="Paste meeting transcript here..."
          className="w-full p-2.5 text-sm border border-slate-300 rounded-md"
        />
        <button
          type="submit"
          disabled={busy}
          className="px-4 py-2 text-xs font-medium bg-slate-900 text-white rounded-md hover:bg-slate-800"
        >
          Save Transcript
        </button>
      </form>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <div className="lg:col-span-4 bg-white border border-slate-200 rounded-lg p-4 space-y-2">
          <div className="text-xs font-semibold text-slate-500 uppercase">Meetings ({meetings.length})</div>
          {meetings.map((m) => (
            <button
              key={m.id}
              onClick={() => setSelected(m)}
              className={`w-full text-left p-3 rounded-md border text-xs ${
                selected?.id === m.id ? "border-slate-900 bg-slate-50" : "border-slate-200 hover:bg-slate-50"
              }`}
            >
              <div className="font-semibold text-slate-900">{m.title}</div>
              <div className="text-slate-500 mt-1">
                {m.client_name} · {m.meeting_type} · <strong>{m.workflow_status}</strong>
              </div>
              {m.latest_version && (
                <div className="mt-1 text-[11px] text-slate-600">
                  v{m.latest_version.version_number} ({m.latest_version.approval_status})
                </div>
              )}
            </button>
          ))}
        </div>

        <div className="lg:col-span-8 bg-white border border-slate-200 rounded-lg p-5 space-y-4">
          {selected ? (
            <>
              <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 pb-3">
                <div>
                  <h2 className="text-lg font-semibold text-slate-900">{selected.title}</h2>
                  <div className="text-xs text-slate-500">
                    Client: {selected.client_name} · Status: {v?.approval_status || "unprocessed"}
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  <button
                    onClick={() => handleProcess(selected.id)}
                    disabled={busy}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium bg-slate-900 text-white rounded-md hover:bg-slate-800"
                  >
                    <Play className="w-3.5 h-3.5" /> Run 5-Agent Pipeline
                  </button>
                  {v && v.approval_status !== "approved" && (
                    <button
                      onClick={() => handleApproval("approve")}
                      disabled={busy}
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium bg-emerald-700 text-white rounded-md hover:bg-emerald-800"
                    >
                      <CheckCircle2 className="w-3.5 h-3.5" /> Approve Baseline
                    </button>
                  )}
                </div>
              </div>

              {v ? (
                <>
                  <div className="flex flex-wrap gap-2 border-b border-slate-200 pb-2 text-xs">
                    {(["requirements", "feasibility", "sow", "estimate", "proposal", "changes"] as const).map((t) => (
                      <button
                        key={t}
                        onClick={() => setTab(t)}
                        className={`px-3 py-1.5 rounded-md font-medium capitalize ${
                          tab === t ? "bg-slate-900 text-white" : "bg-slate-100 text-slate-700"
                        }`}
                      >
                        {t === "changes" ? "Follow-Up Changes" : t}
                      </button>
                    ))}
                  </div>

                  {tab === "requirements" && (
                    <div className="space-y-2 text-xs">
                      {v.extracted_requirements?.requirements?.map((r: any) => (
                        <div key={r.requirement_id} className="border border-slate-200 rounded p-3">
                          <div className="flex justify-between font-semibold text-slate-900">
                            <span>{r.requirement_id}: {r.title}</span>
                            <span className="uppercase text-slate-500">{r.status}</span>
                          </div>
                          <p className="text-slate-600 mt-1">{r.description}</p>
                        </div>
                      ))}
                    </div>
                  )}

                  {tab === "feasibility" && (
                    <div className="space-y-2 text-xs">
                      {v.feasibility_results?.items?.map((f: any) => (
                        <div key={f.requirement_id} className="border border-slate-200 rounded p-3">
                          <div className="flex justify-between font-semibold">
                            <span>{f.requirement_id}: {f.requirement_title}</span>
                            <span className="px-2 py-0.5 rounded bg-slate-100">{f.classification}</span>
                          </div>
                          <p className="text-slate-600 mt-1">{f.rationale}</p>
                        </div>
                      ))}
                    </div>
                  )}

                  {tab === "sow" && v.sow_document && (
                    <div className="text-xs space-y-3">
                      <div>
                        <div className="font-semibold text-slate-900 mb-1">Deliverables</div>
                        <ul className="list-disc pl-5 space-y-1 text-slate-700">
                          {v.sow_document.deliverables?.map((d: string, i: number) => <li key={i}>{d}</li>)}
                        </ul>
                      </div>
                      <div>
                        <div className="font-semibold text-slate-900 mb-1">Out of Scope</div>
                        <ul className="list-disc pl-5 space-y-1 text-slate-700">
                          {v.sow_document.out_of_scope?.map((d: string, i: number) => <li key={i}>{d}</li>)}
                        </ul>
                      </div>
                    </div>
                  )}

                  {tab === "estimate" && v.estimate_document && (
                    <div className="space-y-3 text-xs">
                      <table className="w-full border border-slate-200 text-left">
                        <thead className="bg-slate-50 border-b border-slate-200">
                          <tr>
                            <th className="p-2">Task</th>
                            <th className="p-2">Type</th>
                            <th className="p-2">Low</th>
                            <th className="p-2">Likely</th>
                            <th className="p-2">High</th>
                          </tr>
                        </thead>
                        <tbody>
                          {v.estimate_document.tasks?.map((t: any) => (
                            <tr key={t.task_id} className="border-b border-slate-100">
                              <td className="p-2 font-medium">{t.task_name}</td>
                              <td className="p-2">{t.implementation_type}</td>
                              <td className="p-2">{t.low_hours}h</td>
                              <td className="p-2 font-semibold">{t.likely_hours}h</td>
                              <td className="p-2">{t.high_hours}h</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                      <div className="p-3 bg-slate-50 rounded border border-slate-200 font-medium">
                        Totals: {v.estimate_document.total_low_hours}h (low) · {v.estimate_document.total_likely_hours}h (likely) · {v.estimate_document.total_high_hours}h (high) — {v.estimate_document.pricing_note}
                      </div>
                    </div>
                  )}

                  {tab === "proposal" && v.proposal_document && (
                    <div className="text-xs space-y-2">
                      <p className="font-medium text-slate-900">{v.proposal_document.executive_summary}</p>
                      <p className="text-slate-700"><strong>Cost Summary:</strong> {v.proposal_document.cost_summary}</p>
                      <p className="text-slate-700"><strong>Commercial Terms:</strong> {v.proposal_document.commercial_terms}</p>
                    </div>
                  )}

                  {tab === "changes" && (
                    <div className="space-y-2 text-xs">
                      {v.scope_changes?.length ? (
                        v.scope_changes.map((c: any, idx: number) => (
                          <div key={idx} className="border border-slate-200 rounded p-3">
                            <div className="flex justify-between font-semibold">
                              <span>{c.requirement_id}: {c.description}</span>
                              <span className="px-2 py-0.5 rounded bg-amber-100 text-amber-900">{c.change_type}</span>
                            </div>
                            <p className="text-slate-600 mt-1">{c.reason}</p>
                          </div>
                        ))
                      ) : (
                        <div className="text-slate-500 flex items-center gap-1.5">
                          <GitCompare className="w-4 h-4" /> No follow-up baseline comparison for this meeting.
                        </div>
                      )}
                    </div>
                  )}
                </>
              ) : (
                <div className="text-sm text-slate-500 py-4 flex items-center gap-2">
                  <FileText className="w-4 h-4" /> Click &quot;Run 5-Agent Pipeline&quot; to extract requirements and generate SOW, estimates, and proposal.
                </div>
              )}
            </>
          ) : (
            <div className="text-sm text-slate-500">Select a meeting to inspect.</div>
          )}
        </div>
      </div>
    </div>
  );
}
