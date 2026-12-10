import { KnowledgeCitation, KnowledgeQueryResult } from "../schemas/inbox.js";

export class KnowledgeBrainClient {
  private baseUrl: string;
  private timeoutMs: number;

  constructor(baseUrl: string, timeoutMs = 8000) {
    this.baseUrl = baseUrl.replace(/\/$/, "");
    this.timeoutMs = timeoutMs;
  }

  async query(question: string, topK = 4): Promise<KnowledgeQueryResult> {
    let lastError = "Unknown error";

    for (let attempt = 0; attempt < 2; attempt++) {
      const controller = new AbortController();
      const timer = setTimeout(() => controller.abort(), this.timeoutMs);
      try {
        const res = await fetch(`${this.baseUrl}/api/v1/knowledge/query`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ question, top_k: topK, include_images: true }),
          signal: controller.signal,
        });
        clearTimeout(timer);

        if (!res.ok) {
          lastError = `HTTP ${res.status} from Knowledge Brain`;
          continue;
        }

        const data = (await res.json()) as {
          answer: string;
          confidence: number;
          needs_human_review: boolean;
          citations: KnowledgeCitation[];
        };

        return {
          available: true,
          answer: data.answer,
          confidence: data.confidence,
          needs_human_review: data.needs_human_review,
          citations: data.citations ?? [],
        };
      } catch (err) {
        clearTimeout(timer);
        lastError = err instanceof Error ? err.message : String(err);
      }
    }

    return {
      available: false,
      answer: "",
      confidence: 0,
      needs_human_review: true,
      citations: [],
      error: `Knowledge Brain unavailable (${lastError}). Do not invent product facts; human review required.`,
    };
  }
}
