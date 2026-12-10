import { z } from "zod";

export const EmailIntentEnum = z.enum([
  "product_how_to",
  "technical_support",
  "account_configuration",
  "refund_request",
  "complaint",
  "project_enquiry",
  "quote_pricing",
  "follow_up",
  "feature_request",
  "urgent_sensitive",
]);

export type EmailIntent = z.infer<typeof EmailIntentEnum>;

export const UrgencyEnum = z.enum(["low", "medium", "high", "critical"]);
export const RiskEnum = z.enum(["low", "medium", "high"]);

export const EmailClassificationSchema = z.object({
  intent: EmailIntentEnum,
  category: z.string().min(2),
  urgency: UrgencyEnum,
  risk: RiskEnum,
  customer_issue: z.string().min(3),
  product_or_feature: z.string().nullable(),
  requested_outcome: z.string().min(3),
  missing_information: z.array(z.string()),
  requires_knowledge_brain: z.boolean(),
  requires_human_approval: z.boolean(),
  prompt_injection_detected: z.boolean(),
});

export type EmailClassification = z.infer<typeof EmailClassificationSchema>;

export const EmailDraftOutputSchema = z.object({
  reply_subject: z.string().min(2),
  reply_body: z.string().min(10),
  tone_check: z.string(),
  promises_made: z.array(z.string()),
  missing_info_questions: z.array(z.string()),
  should_escalate: z.boolean(),
});

export type EmailDraftOutput = z.infer<typeof EmailDraftOutputSchema>;

export const IngestEmailRequestSchema = z.object({
  customer_name: z.string().min(1).max(120),
  sender_address: z.string().email(),
  subject: z.string().min(1).max(300),
  body: z.string().min(1).max(20000),
  received_at: z.string().optional(),
});

export const ReviewActionRequestSchema = z.object({
  action: z.enum(["approve", "edit", "reject", "escalate", "regenerate"]),
  final_reply: z.string().optional(),
  reviewer: z.string().min(1).default("Operations Reviewer"),
  feedback: z.string().optional(),
});

export interface KnowledgeCitation {
  article_id: string;
  article_title: string;
  url: string;
  section: string | null;
  excerpt: string;
  source_type: string;
  score: number;
}

export interface KnowledgeQueryResult {
  available: boolean;
  answer: string;
  confidence: number;
  needs_human_review: boolean;
  citations: KnowledgeCitation[];
  error?: string;
}

export interface EmailRecord {
  id: string;
  sample_id?: string;
  customer_name: string;
  sender_address: string;
  subject: string;
  body: string;
  received_at: string;
  expected_behavior?: string;
  status: "new" | "drafted" | "approved" | "edited_approved" | "rejected" | "escalated" | "auto_sent_demo";
  classification?: EmailClassification;
  knowledge_evidence?: KnowledgeQueryResult;
  ai_draft?: {
    reply_subject: string;
    reply_body: string;
    model_id: string;
    prompt_version: string;
    mode: "live" | "demo";
    latency_ms: number;
    generated_at: string;
  };
  review?: {
    action: string;
    final_human_reply: string | null;
    was_edited: boolean;
    edit_diff_summary: string | null;
    reviewer: string;
    feedback: string | null;
    reviewed_at: string;
    email_sent: boolean;
    delivery_mode: "demo" | "smtp";
  };
}

export interface AutonomyCategoryState {
  category_key: string;
  category: string;
  intent: string;
  consecutive_unchanged_approvals: number;
  threshold: number;
  eligible: boolean;
  status: "human_review" | "eligible" | "enabled" | "suspended" | "excluded_high_risk";
  high_risk_excluded: boolean;
  last_updated_at: string;
}

export interface AutonomyEvent {
  id: string;
  category_key: string;
  event_type: "increment" | "reset" | "eligible" | "enabled" | "suspended" | "quality_drop";
  previous_count: number;
  new_count: number;
  reason: string;
  actor: string;
  created_at: string;
}

export interface FeedbackExample {
  id: string;
  email_id: string;
  category_key: string;
  outcome: "accepted" | "edited" | "rejected";
  original_draft: string;
  final_reply: string | null;
  reviewer_feedback: string | null;
  approved_for_learning: boolean;
  created_at: string;
}

export interface PromptVersion {
  version: string;
  workflow: "classification" | "reply_generation";
  system_prompt: string;
  notes: string;
  is_active: boolean;
  created_at: string;
}

export interface ModelRunRecord {
  id: string;
  workflow_step: string;
  model_id: string;
  prompt_version: string;
  input_tokens: number;
  output_tokens: number;
  latency_ms: number;
  estimated_cost_usd: number;
  success: boolean;
  mode: "live" | "demo";
  created_at: string;
}
