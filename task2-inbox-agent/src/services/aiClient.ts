import Anthropic from "@anthropic-ai/sdk";
import { z } from "zod";
import { getConfig } from "./config.js";
import { InboxStore } from "./store.js";

const PRICING: Record<string, { in: number; out: number }> = {
  "claude-sonnet-4-20250514": { in: 3.0, out: 15.0 },
  "claude-haiku-4-20250514": { in: 0.8, out: 4.0 },
};

function calcCost(modelId: string, inTok: number, outTok: number): number {
  const r = PRICING[modelId] ?? { in: 3.0, out: 15.0 };
  return Number((((inTok / 1_000_000) * r.in) + ((outTok / 1_000_000) * r.out)).toFixed(6));
}

function stripFences(raw: string): string {
  const s = raw.trim();
  if (s.startsWith("```")) {
    const lines = s.split("\n");
    lines.shift();
    if (lines.length && lines[lines.length - 1].trim().startsWith("```")) {
      lines.pop();
    }
    return lines.join("\n").trim();
  }
  return s;
}

export async function callClaudeStructured<T>(params: {
  store: InboxStore;
  workflowStep: string;
  systemPrompt: string;
  userPrompt: string;
  schema: z.ZodType<T>;
  promptVersion: string;
  tier?: "primary" | "fast";
  demoFallback: () => T;
  modelOverride?: string;
}): Promise<{ data: T; modelId: string; mode: "live" | "demo"; latencyMs: number }> {
  const cfg = getConfig();
  const modelId = params.modelOverride ?? (params.tier === "fast" ? cfg.claudeModelFast : cfg.claudeModelPrimary);
  const start = Date.now();

  if (cfg.demoMode) {
    const data = params.schema.parse(params.demoFallback());
    const latencyMs = Date.now() - start;
    params.store.state.model_runs.unshift({
      id: crypto.randomUUID(),
      workflow_step: params.workflowStep,
      model_id: modelId,
      prompt_version: params.promptVersion,
      input_tokens: 0,
      output_tokens: 0,
      latency_ms: latencyMs,
      estimated_cost_usd: 0,
      success: true,
      mode: "demo",
      created_at: new Date().toISOString(),
    });
    params.store.save();
    return { data, modelId, mode: "demo", latencyMs };
  }

  const client = new Anthropic({ apiKey: cfg.anthropicApiKey });
  let totalIn = 0;
  let totalOut = 0;
  let lastErr = "";
  const messages: Array<{ role: "user" | "assistant"; content: string }> = [
    { role: "user", content: params.userPrompt },
  ];

  for (let attempt = 0; attempt < 2; attempt++) {
    try {
      const resp = await client.messages.create({
        model: modelId,
        max_tokens: 1400,
        temperature: 0.1,
        system: params.systemPrompt,
        messages,
      });
      totalIn += resp.usage?.input_tokens ?? 0;
      totalOut += resp.usage?.output_tokens ?? 0;
      const text = resp.content
        .filter((b): b is Anthropic.TextBlock => b.type === "text")
        .map((b) => b.text)
        .join("");
      const parsed = params.schema.parse(JSON.parse(stripFences(text)));
      const latencyMs = Date.now() - start;
      params.store.state.model_runs.unshift({
        id: crypto.randomUUID(),
        workflow_step: params.workflowStep,
        model_id: modelId,
        prompt_version: params.promptVersion,
        input_tokens: totalIn,
        output_tokens: totalOut,
        latency_ms: latencyMs,
        estimated_cost_usd: calcCost(modelId, totalIn, totalOut),
        success: true,
        mode: "live",
        created_at: new Date().toISOString(),
      });
      params.store.save();
      return { data: parsed, modelId, mode: "live", latencyMs };
    } catch (err) {
      lastErr = err instanceof Error ? err.message : String(err);
      if (attempt === 0) {
        messages.push({
          role: "user",
          content: `Previous JSON failed validation: ${lastErr}. Return ONLY valid JSON matching the schema.`,
        });
      }
    }
  }

  const latencyMs = Date.now() - start;
  params.store.state.model_runs.unshift({
    id: crypto.randomUUID(),
    workflow_step: params.workflowStep,
    model_id: modelId,
    prompt_version: params.promptVersion,
    input_tokens: totalIn,
    output_tokens: totalOut,
    latency_ms: latencyMs,
    estimated_cost_usd: calcCost(modelId, totalIn, totalOut),
    success: false,
    mode: "live",
    created_at: new Date().toISOString(),
  });
  params.store.save();
  throw new Error(`Claude structured call failed: ${lastErr}`);
}
