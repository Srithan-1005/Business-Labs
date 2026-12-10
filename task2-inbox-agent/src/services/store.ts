import fs from "node:fs";
import path from "node:path";
import {
  AutonomyCategoryState,
  AutonomyEvent,
  EmailRecord,
  FeedbackExample,
  ModelRunRecord,
  PromptVersion,
} from "../schemas/inbox.js";

export interface InboxDatabaseState {
  emails: EmailRecord[];
  autonomy_states: Record<string, AutonomyCategoryState>;
  autonomy_events: AutonomyEvent[];
  feedback_examples: FeedbackExample[];
  prompt_versions: PromptVersion[];
  model_runs: ModelRunRecord[];
  audit_logs: Array<{
    id: string;
    event_type: string;
    actor: string;
    details: Record<string, unknown>;
    created_at: string;
  }>;
  settings: {
    company_voice: string;
    autonomy_threshold: number;
  };
}

const DEFAULT_PROMPTS: PromptVersion[] = [
  {
    version: "inbox-cls-v1",
    workflow: "classification",
    system_prompt:
      "Classify customer emails into strict JSON: intent, category, urgency, risk, requested_outcome, missing_information, requires_knowledge_brain, requires_human_approval, prompt_injection_detected.",
    notes: "Initial production classification prompt",
    is_active: true,
    created_at: new Date().toISOString(),
  },
  {
    version: "inbox-reply-v1",
    workflow: "reply_generation",
    system_prompt:
      "Draft concise, empathetic customer replies grounded ONLY in provided Knowledge Brain evidence. Never invent refunds, prices, or deadlines.",
    notes: "Initial production reply prompt",
    is_active: true,
    created_at: new Date().toISOString(),
  },
];

export class InboxStore {
  private filePath: string;
  public state: InboxDatabaseState;

  constructor(filePath: string) {
    this.filePath = path.resolve(filePath);
    this.state = this.load();
  }

  private load(): InboxDatabaseState {
    if (fs.existsSync(this.filePath)) {
      try {
        const raw = fs.readFileSync(this.filePath, "utf-8");
        return JSON.parse(raw) as InboxDatabaseState;
      } catch {
        // Corrupt file fallback
      }
    }
    return {
      emails: [],
      autonomy_states: {},
      autonomy_events: [],
      feedback_examples: [],
      prompt_versions: [...DEFAULT_PROMPTS],
      model_runs: [],
      audit_logs: [],
      settings: {
        company_voice:
          "Professional, empathetic, concise, and strictly factual. Never overpromise or invent policies.",
        autonomy_threshold: 20,
      },
    };
  }

  public save(): void {
    const dir = path.dirname(this.filePath);
    if (!fs.existsSync(dir)) {
      fs.mkdirSync(dir, { recursive: true });
    }
    const tmp = `${this.filePath}.tmp`;
    fs.writeFileSync(tmp, JSON.stringify(this.state, null, 2), "utf-8");
    fs.renameSync(tmp, this.filePath);
  }

  public addAudit(event_type: string, actor: string, details: Record<string, unknown>): void {
    this.state.audit_logs.unshift({
      id: crypto.randomUUID(),
      event_type,
      actor,
      details,
      created_at: new Date().toISOString(),
    });
    if (this.state.audit_logs.length > 500) {
      this.state.audit_logs.length = 500;
    }
    this.save();
  }
}
