"use client";

import { useEffect, useState } from "react";
import { AlertCircle, BookOpen, CheckCircle2, ExternalLink, Search, Send, Sparkles } from "lucide-react";
import { apiFetch, TASK1_URL } from "@/lib/api";

export default function KnowledgeBrainPage() {
  const [question, setQuestion] = useState("How do I connect Stripe payment gateway?");
  const [answerData, setAnswerData] = useState<any | null>(null);
  const [queryLoading, setQueryLoading] = useState(false);
  const [articles, setArticles] = useState<any[]>([]);
  const [escalations, setEscalations] = useState<any[]>([]);
  const [ingestionRuns, setIngestionRuns] = useState<any[]>([]);
  const [searchQ, setSearchQ] = useState("");
  const [resolveText, setResolveText] = useState<Record<string, string>>({});
  const [statusMsg, setStatusMsg] = useState<string | null>(null);

  async function loadData(q = "") {
    const [arts, escs, runs] = await Promise.all([
      apiFetch<any[]>(`${TASK1_URL}/api/v1/knowledge/articles${q ? `?q=${encodeURIComponent(q)}` : ""}`),
      apiFetch<any[]>(`${TASK1_URL}/api/v1/escalations`),
      apiFetch<any[]>(`${TASK1_URL}/api/v1/ingestion/status`),
    ]);
    setArticles(arts);
    setEscalations(escs);
    setIngestionRuns(runs);
  }

  useEffect(() => {
    loadData().catch(() => {});
  }, []);

  async function handleAsk(e: React.FormEvent) {
    e.preventDefault();
    if (!question.trim()) return;
    setQueryLoading(true);
    try {
      const res = await apiFetch<any>(`${TASK1_URL}/api/v1/knowledge/query`, {
        method: "POST",
        body: JSON.stringify({ question, top_k: 5, include_images: true }),
      });
      setAnswerData(res);
      await loadData(searchQ);
    } finally {
      setQueryLoading(false);
    }
  }

  async function triggerCrawl(maxArticles = 10) {
    setStatusMsg("Starting polite sitemap ingestion...");
    await apiFetch(`${TASK1_URL}/api/v1/ingestion/run`, {
      method: "POST",
      body: JSON.stringify({ max_articles: maxArticles, run_type: "manual", process_images: true }),
    });
    setStatusMsg(`Queued ingestion for up to ${maxArticles} sitemap articles.`);
    await loadData(searchQ);
  }

  async function handleResolve(id: string) {
    const text = resolveText[id];
    if (!text || text.trim().length < 5) return;
    await apiFetch(`${TASK1_URL}/api/v1/escalations/${id}/resolve`, {
      method: "POST",
      body: JSON.stringify({ answer_text: text, approved_by: "Human Expert" }),
    });
    setStatusMsg("Expert answer approved and indexed into Knowledge Brain.");
    await loadData(searchQ);
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold text-slate-900">Task 1: Knowledge Brain</h1>
          <p className="text-sm text-slate-500">
            Grounded Q&A with citations, screenshot context, sitemap ingestion, and expert escalation loop.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={() => triggerCrawl(10)}
            className="px-3 py-2 text-sm font-medium bg-slate-900 text-white rounded-md hover:bg-slate-800"
          >
            Crawl Live Sitemap (10)
          </button>
        </div>
      </div>

      {statusMsg && (
        <div className="rounded-md bg-slate-100 border border-slate-200 px-4 py-2 text-sm text-slate-800">
          {statusMsg}
        </div>
      )}

      {/* Q&A Panel */}
      <div className="bg-white border border-slate-200 rounded-lg p-5 space-y-4">
        <form onSubmit={handleAsk} className="flex gap-2">
          <input
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder="Ask a Brilliant Directories product question..."
            className="flex-1 px-3.5 py-2 text-sm border border-slate-300 rounded-md focus:outline-none focus:ring-2 focus:ring-slate-900"
          />
          <button
            type="submit"
            disabled={queryLoading}
            className="inline-flex items-center gap-2 px-4 py-2 text-sm font-medium bg-slate-900 text-white rounded-md hover:bg-slate-800 disabled:opacity-50"
          >
            <Send className="w-4 h-4" />
            {queryLoading ? "Searching..." : "Ask Knowledge Brain"}
          </button>
        </form>

        {answerData && (
          <div className="border-t border-slate-200 pt-4 space-y-4">
            <div className="flex flex-wrap items-center gap-3 text-xs">
              <span className="px-2.5 py-1 rounded-full bg-slate-100 text-slate-800 font-medium">
                Confidence: {Math.round(answerData.confidence * 100)}% ({answerData.confidence_method})
              </span>
              <span className="px-2.5 py-1 rounded-full bg-slate-100 text-slate-700">
                Mode: {answerData.retrieval_metadata?.mode}
              </span>
              {answerData.needs_human_review ? (
                <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-amber-100 text-amber-800 font-medium">
                  <AlertCircle className="w-3.5 h-3.5" /> Escalated for Human Review
                </span>
              ) : (
                <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-emerald-100 text-emerald-800 font-medium">
                  <CheckCircle2 className="w-3.5 h-3.5" /> Grounded Answer
                </span>
              )}
            </div>

            <div className="text-sm text-slate-800 whitespace-pre-wrap leading-relaxed bg-slate-50 p-4 rounded-md border border-slate-200">
              {answerData.answer}
            </div>

            {answerData.citations?.length > 0 && (
              <div className="space-y-2">
                <div className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                  Verified Citations ({answerData.citations.length})
                </div>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                  {answerData.citations.map((c: any, idx: number) => (
                    <div key={idx} className="border border-slate-200 rounded-md p-3 text-xs space-y-1">
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-semibold text-slate-900">{c.article_title}</span>
                        <span className="px-1.5 py-0.5 rounded bg-slate-100 text-slate-600">{c.source_type}</span>
                      </div>
                      {c.section && <div className="text-slate-500">Section: {c.section}</div>}
                      <p className="text-slate-600 line-clamp-2">{c.excerpt}</p>
                      <a
                        href={c.url}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex items-center gap-1 text-slate-900 font-medium hover:underline"
                      >
                        Source URL <ExternalLink className="w-3 h-3" />
                      </a>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}
      </div>

      {/* Escalations & Ingestion */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white border border-slate-200 rounded-lg p-5 space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-slate-900">Human Escalation Queue ({escalations.length})</h2>
          </div>
          {escalations.length === 0 ? (
            <div className="text-sm text-slate-500 py-4">No escalations yet. Ask an unsupported question to test escalation.</div>
          ) : (
            <div className="space-y-3 max-h-96 overflow-y-auto">
              {escalations.map((esc) => (
                <div key={esc.id} className="border border-slate-200 rounded-md p-3 text-sm space-y-2">
                  <div className="flex items-center justify-between">
                    <span className="font-medium text-slate-900">{esc.question}</span>
                    <span className={`text-xs px-2 py-0.5 rounded-full ${esc.status === "open" ? "bg-amber-100 text-amber-800" : "bg-emerald-100 text-emerald-800"}`}>
                      {esc.status}
                    </span>
                  </div>
                  <div className="text-xs text-slate-500">{esc.reason}</div>
                  {esc.status === "open" ? (
                    <div className="flex gap-2">
                      <input
                        value={resolveText[esc.id] || ""}
                        onChange={(e) => setResolveText({ ...resolveText, [esc.id]: e.target.value })}
                        placeholder="Enter verified expert answer..."
                        className="flex-1 px-2.5 py-1.5 text-xs border border-slate-300 rounded"
                      />
                      <button
                        onClick={() => handleResolve(esc.id)}
                        className="px-3 py-1.5 text-xs font-medium bg-slate-900 text-white rounded hover:bg-slate-800"
                      >
                        Approve & Index
                      </button>
                    </div>
                  ) : (
                    <div className="text-xs bg-emerald-50 text-emerald-900 p-2 rounded">
                      <strong>Expert Answer ({esc.approved_by}):</strong> {esc.expert_answer}
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Articles & Ingestion */}
        <div className="bg-white border border-slate-200 rounded-lg p-5 space-y-3">
          <div className="flex items-center justify-between gap-2">
            <h2 className="text-sm font-semibold text-slate-900">Indexed Articles ({articles.length})</h2>
            <div className="relative">
              <Search className="w-3.5 h-3.5 text-slate-400 absolute left-2.5 top-2" />
              <input
                value={searchQ}
                onChange={(e) => {
                  setSearchQ(e.target.value);
                  loadData(e.target.value).catch(() => {});
                }}
                placeholder="Search articles..."
                className="pl-8 pr-2.5 py-1 text-xs border border-slate-300 rounded-md"
              />
            </div>
          </div>
          <div className="space-y-2 max-h-96 overflow-y-auto">
            {articles.map((a) => (
              <div key={a.id} className="border border-slate-200 rounded-md p-3 text-xs flex items-center justify-between gap-2">
                <div>
                  <div className="font-medium text-slate-900">{a.title}</div>
                  <div className="text-slate-500">
                    {a.category || "General"} · {a.chunk_count} chunks · {a.source_type}
                  </div>
                </div>
                <Sparkles className="w-4 h-4 text-slate-400 shrink-0" />
              </div>
            ))}
          </div>
          {ingestionRuns.length > 0 && (
            <div className="pt-2 border-t border-slate-200 text-xs text-slate-500">
              Last crawl: <strong>{ingestionRuns[0].status}</strong> (added {ingestionRuns[0].added_count}, updated {ingestionRuns[0].updated_count}, removed {ingestionRuns[0].removed_count})
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
