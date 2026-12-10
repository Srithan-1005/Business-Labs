import {
  makeCategoryKey,
  recordUnchangedApproval,
  resetAutonomyCounter,
} from "../autonomy/autonomyService.js";
import { generateReplyDraft } from "../drafting/drafter.js";
import { EmailRecord } from "../schemas/inbox.js";
import { getConfig } from "../services/config.js";
import { InboxStore } from "../services/store.js";

function computeEditDiffSummary(original: string, edited: string): string {
  if (original.trim() === edited.trim()) {
    return "No changes";
  }
  const origWords = original.trim().split(/\s+/).length;
  const newWords = edited.trim().split(/\s+/).length;
  const delta = newWords - origWords;
  return `Edited by human reviewer (${origWords} -> ${newWords} words, delta ${delta >= 0 ? "+" : ""}${delta})`;
}

export async function reviewEmail(params: {
  store: InboxStore;
  email: EmailRecord;
  action: "approve" | "edit" | "reject" | "escalate" | "regenerate";
  finalReply?: string;
  reviewer: string;
  feedback?: string;
}): Promise<EmailRecord> {
  const { store, email, action, finalReply, reviewer, feedback } = params;
  const cfg = getConfig();
  const cls = email.classification;
  const originalDraft = email.ai_draft?.reply_body ?? "";

  if (action === "regenerate") {
    if (!cls) {
      throw new Error("Cannot regenerate before classification.");
    }
    const regen = await generateReplyDraft(store, email, cls, email.knowledge_evidence ?? null);
    email.ai_draft = {
      reply_subject: regen.draft.reply_subject,
      reply_body: regen.draft.reply_body,
      model_id: regen.modelId,
      prompt_version: regen.promptVersion,
      mode: regen.mode,
      latency_ms: regen.latencyMs,
      generated_at: new Date().toISOString(),
    };
    email.status = "drafted";
    store.addAudit("draft_regenerated", reviewer, { email_id: email.id, feedback: feedback ?? null });
    store.save();
    return email;
  }

  const catKey = cls ? makeCategoryKey(cls.category, cls.intent) : "General::unknown";
  const now = new Date().toISOString();

  if (action === "approve") {
    const replyToUse = (finalReply ?? originalDraft).trim();
    const wasEdited = replyToUse !== originalDraft.trim();

    email.status = wasEdited ? "edited_approved" : "approved";
    email.review = {
      action: wasEdited ? "edit" : "approve",
      final_human_reply: replyToUse,
      was_edited: wasEdited,
      edit_diff_summary: wasEdited ? computeEditDiffSummary(originalDraft, replyToUse) : null,
      reviewer,
      feedback: feedback ?? null,
      reviewed_at: now,
      // Safety rule: NEVER claim an email was sent unless a real email provider confirms success
      email_sent: false,
      delivery_mode: cfg.emailProvider,
    };

    if (cls) {
      if (wasEdited) {
        resetAutonomyCounter(store, cls, "Human edited AI draft before sending", reviewer);
      } else {
        recordUnchangedApproval(store, cls, reviewer);
      }
    }

    store.state.feedback_examples.unshift({
      id: crypto.randomUUID(),
      email_id: email.id,
      category_key: catKey,
      outcome: wasEdited ? "edited" : "accepted",
      original_draft: originalDraft,
      final_reply: replyToUse,
      reviewer_feedback: feedback ?? null,
      approved_for_learning: false,
      created_at: now,
    });
  } else if (action === "edit") {
    if (!finalReply || !finalReply.trim()) {
      throw new Error("final_reply is required when action is 'edit'.");
    }
    const replyToUse = finalReply.trim();
    const wasEdited = replyToUse !== originalDraft.trim();
    email.status = "edited_approved";
    email.review = {
      action: "edit",
      final_human_reply: replyToUse,
      was_edited: wasEdited,
      edit_diff_summary: computeEditDiffSummary(originalDraft, replyToUse),
      reviewer,
      feedback: feedback ?? null,
      reviewed_at: now,
      email_sent: false,
      delivery_mode: cfg.emailProvider,
    };
    if (cls) {
      resetAutonomyCounter(store, cls, "Draft edited by human reviewer", reviewer);
    }
    store.state.feedback_examples.unshift({
      id: crypto.randomUUID(),
      email_id: email.id,
      category_key: catKey,
      outcome: "edited",
      original_draft: originalDraft,
      final_reply: replyToUse,
      reviewer_feedback: feedback ?? null,
      approved_for_learning: false,
      created_at: now,
    });
  } else if (action === "reject") {
    email.status = "rejected";
    email.review = {
      action: "reject",
      final_human_reply: null,
      was_edited: false,
      edit_diff_summary: null,
      reviewer,
      feedback: feedback ?? "Draft rejected by human reviewer",
      reviewed_at: now,
      email_sent: false,
      delivery_mode: cfg.emailProvider,
    };
    if (cls) {
      resetAutonomyCounter(store, cls, "Draft rejected by human reviewer", reviewer);
    }
    store.state.feedback_examples.unshift({
      id: crypto.randomUUID(),
      email_id: email.id,
      category_key: catKey,
      outcome: "rejected",
      original_draft: originalDraft,
      final_reply: null,
      reviewer_feedback: feedback ?? null,
      approved_for_learning: false,
      created_at: now,
    });
  } else if (action === "escalate") {
    email.status = "escalated";
    email.review = {
      action: "escalate",
      final_human_reply: null,
      was_edited: false,
      edit_diff_summary: null,
      reviewer,
      feedback: feedback ?? "Escalated for specialist handling",
      reviewed_at: now,
      email_sent: false,
      delivery_mode: cfg.emailProvider,
    };
    if (cls) {
      resetAutonomyCounter(store, cls, "Email escalated to specialist", reviewer);
    }
  }

  store.addAudit(`email_${action}`, reviewer, {
    email_id: email.id,
    category_key: catKey,
    email_sent: false,
  });
  store.save();
  return email;
}
