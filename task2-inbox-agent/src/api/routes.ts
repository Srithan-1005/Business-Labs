import express from "express";
import { z } from "zod";
import {
  getOrCreateAutonomyState,
  toggleAutonomy,
} from "../autonomy/autonomyService.js";
import { classifyEmail } from "../classification/classifier.js";
import { buildSampleEmails } from "../data/sampleEmails.js";
import { generateReplyDraft } from "../drafting/drafter.js";
import { KnowledgeBrainClient } from "../knowledge-client/client.js";
import { reviewEmail } from "../review/reviewService.js";
import {
  EmailRecord,
  IngestEmailRequestSchema,
  KnowledgeQueryResult,
  ReviewActionRequestSchema,
} from "../schemas/inbox.js";
import { getConfig } from "../services/config.js";
import { InboxStore } from "../services/store.js";

export function createRouter(store: InboxStore, kbClientOverride?: KnowledgeBrainClient) {
  const router = express.Router();
  const cfg = getConfig();
  const kbClient = kbClientOverride ?? new KnowledgeBrainClient(cfg.task1ApiUrl);

  router.get("/health", (_req, res) => {
    const liveCfg = getConfig();
    res.json({
      status: "ok",
      service: "task2-inbox-agent",
      mode: liveCfg.demoMode ? "demo" : "live",
      anthropic_configured: liveCfg.anthropicApiKey.length > 0,
      email_provider: liveCfg.emailProvider,
      task1_api_url: liveCfg.task1ApiUrl,
    });
  });

  router.post("/api/v1/inbox/seed", (_req, res) => {
    const samples = buildSampleEmails();
    const existingIds = new Set(store.state.emails.map((e) => e.sample_id));
    let added = 0;
    for (const s of samples) {
      if (existingIds.has(s.sample_id)) continue;
      store.state.emails.push({
        id: crypto.randomUUID(),
        sample_id: s.sample_id,
        customer_name: s.customer_name,
        sender_address: s.sender_address,
        subject: s.subject,
        body: s.body,
        received_at: s.received_at,
        expected_behavior: s.expected_behavior,
        status: "new",
      });
      added++;
    }
    store.save();
    res.json({ added, total: store.state.emails.length });
  });

  router.get("/api/v1/inbox/emails", (req, res) => {
    const { category, intent, status, q } = req.query;
    let items = [...store.state.emails];
    if (typeof status === "string" && status) {
      items = items.filter((e) => e.status === status);
    }
    if (typeof category === "string" && category) {
      items = items.filter((e) => e.classification?.category === category);
    }
    if (typeof intent === "string" && intent) {
      items = items.filter((e) => e.classification?.intent === intent);
    }
    if (typeof q === "string" && q.trim()) {
      const term = q.toLowerCase();
      items = items.filter(
        (e) =>
          e.subject.toLowerCase().includes(term) ||
          e.body.toLowerCase().includes(term) ||
          e.customer_name.toLowerCase().includes(term)
      );
    }
    res.json(items);
  });

  router.get("/api/v1/inbox/emails/:id", (req, res) => {
    const email = store.state.emails.find((e) => e.id === req.params.id);
    if (!email) {
      res.status(404).json({ detail: "Email not found" });
      return;
    }
    res.json(email);
  });

  router.post("/api/v1/inbox/emails", async (req, res) => {
    const parsed = IngestEmailRequestSchema.safeParse(req.body);
    if (!parsed.success) {
      res.status(400).json({ detail: parsed.error.flatten() });
      return;
    }
    const email: EmailRecord = {
      id: crypto.randomUUID(),
      customer_name: parsed.data.customer_name,
      sender_address: parsed.data.sender_address,
      subject: parsed.data.subject,
      body: parsed.data.body,
      received_at: parsed.data.received_at ?? new Date().toISOString(),
      status: "new",
    };
    store.state.emails.unshift(email);
    store.save();
    res.status(201).json(email);
  });

  router.post("/api/v1/inbox/emails/:id/process", async (req, res) => {
    const email = store.state.emails.find((e) => e.id === req.params.id);
    if (!email) {
      res.status(404).json({ detail: "Email not found" });
      return;
    }

    const { classification } = await classifyEmail(store, email);
    email.classification = classification;

    let kbResult: KnowledgeQueryResult | null = null;
    if (classification.requires_knowledge_brain) {
      kbResult = await kbClient.query(`${email.subject}. ${email.body}`);
      email.knowledge_evidence = kbResult;
      if (!kbResult.available || kbResult.needs_human_review) {
        classification.requires_human_approval = true;
      }
    }

    const draftRes = await generateReplyDraft(store, email, classification, kbResult);
    email.ai_draft = {
      reply_subject: draftRes.draft.reply_subject,
      reply_body: draftRes.draft.reply_body,
      model_id: draftRes.modelId,
      prompt_version: draftRes.promptVersion,
      mode: draftRes.mode,
      latency_ms: draftRes.latencyMs,
      generated_at: new Date().toISOString(),
    };
    email.status = "drafted";

    const autonomy = getOrCreateAutonomyState(store, classification);
    // In Demo Mode, NEVER auto-send; even in live mode, only if enabled + not high risk + draft doesn't require escalation
    if (
      autonomy.status === "enabled" &&
      !classification.requires_human_approval &&
      !draftRes.draft.should_escalate &&
      !getConfig().demoMode
    ) {
      email.status = "auto_sent_demo";
    }

    store.addAudit("email_processed", "system", {
      email_id: email.id,
      intent: classification.intent,
      kb_called: classification.requires_knowledge_brain,
      kb_available: kbResult?.available ?? null,
    });
    store.save();
    res.json(email);
  });

  router.post("/api/v1/inbox/emails/:id/review", async (req, res) => {
    const email = store.state.emails.find((e) => e.id === req.params.id);
    if (!email) {
      res.status(404).json({ detail: "Email not found" });
      return;
    }
    const parsed = ReviewActionRequestSchema.safeParse(req.body);
    if (!parsed.success) {
      res.status(400).json({ detail: parsed.error.flatten() });
      return;
    }
    try {
      const updated = await reviewEmail({
        store,
        email,
        action: parsed.data.action,
        finalReply: parsed.data.final_reply,
        reviewer: parsed.data.reviewer,
        feedback: parsed.data.feedback,
      });
      res.json(updated);
    } catch (err) {
      res.status(400).json({ detail: err instanceof Error ? err.message : String(err) });
    }
  });

  router.get("/api/v1/autonomy", (_req, res) => {
    res.json({
      threshold: store.state.settings.autonomy_threshold,
      categories: Object.values(store.state.autonomy_states),
      events: store.state.autonomy_events.slice(0, 100),
    });
  });

  router.post("/api/v1/autonomy/toggle", (req, res) => {
    const schema = z.object({
      category_key: z.string().min(1),
      enable: z.boolean(),
      actor: z.string().default("Admin"),
    });
    const parsed = schema.safeParse(req.body);
    if (!parsed.success) {
      res.status(400).json({ detail: parsed.error.flatten() });
      return;
    }
    try {
      const state = toggleAutonomy(store, parsed.data.category_key, parsed.data.enable, parsed.data.actor);
      res.json(state);
    } catch (err) {
      res.status(400).json({ detail: err instanceof Error ? err.message : String(err) });
    }
  });

  router.get("/api/v1/learning/examples", (_req, res) => {
    res.json(store.state.feedback_examples.slice(0, 200));
  });

  router.post("/api/v1/learning/examples/:id/approve", (req, res) => {
    const ex = store.state.feedback_examples.find((f) => f.id === req.params.id);
    if (!ex) {
      res.status(404).json({ detail: "Feedback example not found" });
      return;
    }
    ex.approved_for_learning = true;
    store.addAudit("learning_example_approved", "Admin", { example_id: ex.id, category_key: ex.category_key });
    store.save();
    res.json(ex);
  });

  router.get("/api/v1/learning/prompts", (_req, res) => {
    res.json(store.state.prompt_versions);
  });

  router.post("/api/v1/learning/prompts", (req, res) => {
    const schema = z.object({
      workflow: z.enum(["classification", "reply_generation"]),
      version: z.string().min(2),
      system_prompt: z.string().min(10),
      notes: z.string().min(2),
    });
    const parsed = schema.safeParse(req.body);
    if (!parsed.success) {
      res.status(400).json({ detail: parsed.error.flatten() });
      return;
    }
    for (const p of store.state.prompt_versions) {
      if (p.workflow === parsed.data.workflow) p.is_active = false;
    }
    const created = {
      ...parsed.data,
      is_active: true,
      created_at: new Date().toISOString(),
    };
    store.state.prompt_versions.unshift(created);
    store.addAudit("prompt_version_created", "Admin", { version: created.version, workflow: created.workflow });
    store.save();
    res.status(201).json(created);
  });

  router.post("/api/v1/learning/prompts/:version/rollback", (req, res) => {
    const target = store.state.prompt_versions.find((p) => p.version === req.params.version);
    if (!target) {
      res.status(404).json({ detail: "Prompt version not found" });
      return;
    }
    for (const p of store.state.prompt_versions) {
      if (p.workflow === target.workflow) p.is_active = p.version === target.version;
    }
    store.addAudit("prompt_rollback", "Admin", { version: target.version, workflow: target.workflow });
    store.save();
    res.json(target);
  });

  router.get("/api/v1/inbox/stats", (_req, res) => {
    const emails = store.state.emails;
    const reviewed = emails.filter((e) => e.review);
    const unchangedApproved = reviewed.filter((e) => e.review?.action === "approve").length;
    const eligibleCats = Object.values(store.state.autonomy_states).filter((c) => c.eligible).length;
    res.json({
      total_emails: emails.length,
      drafted_awaiting_review: emails.filter((e) => e.status === "drafted").length,
      approved_count: emails.filter((e) => e.status === "approved" || e.status === "edited_approved").length,
      escalated_count: emails.filter((e) => e.status === "escalated").length,
      rejected_count: emails.filter((e) => e.status === "rejected").length,
      approval_rate: reviewed.length > 0 ? Number((unchangedApproved / reviewed.length).toFixed(2)) : 0,
      autonomy_eligible_categories: eligibleCats,
      mode: getConfig().demoMode ? "demo" : "live",
    });
  });

  router.get("/api/v1/audit", (_req, res) => {
    res.json({
      audit_logs: store.state.audit_logs.slice(0, 100),
      model_runs: store.state.model_runs.slice(0, 100),
    });
  });

  return router;
}
