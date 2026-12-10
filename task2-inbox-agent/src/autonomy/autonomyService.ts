import { AutonomyCategoryState, EmailClassification } from "../schemas/inbox.js";
import { InboxStore } from "../services/store.js";

export const HIGH_RISK_INTENTS = new Set(["refund_request", "complaint", "urgent_sensitive"]);

export function makeCategoryKey(category: string, intent: string): string {
  return `${category}::${intent}`;
}

export function getOrCreateAutonomyState(
  store: InboxStore,
  cls: EmailClassification
): AutonomyCategoryState {
  const key = makeCategoryKey(cls.category, cls.intent);
  const threshold = store.state.settings.autonomy_threshold || 20;
  const highRisk = HIGH_RISK_INTENTS.has(cls.intent) || cls.risk === "high";

  if (!store.state.autonomy_states[key]) {
    store.state.autonomy_states[key] = {
      category_key: key,
      category: cls.category,
      intent: cls.intent,
      consecutive_unchanged_approvals: 0,
      threshold,
      eligible: false,
      status: highRisk ? "excluded_high_risk" : "human_review",
      high_risk_excluded: highRisk,
      last_updated_at: new Date().toISOString(),
    };
    store.save();
  } else {
    store.state.autonomy_states[key].threshold = threshold;
    if (highRisk) {
      store.state.autonomy_states[key].high_risk_excluded = true;
      store.state.autonomy_states[key].status = "excluded_high_risk";
      store.state.autonomy_states[key].eligible = false;
    }
  }
  return store.state.autonomy_states[key];
}

export function recordUnchangedApproval(
  store: InboxStore,
  cls: EmailClassification,
  actor: string
): AutonomyCategoryState {
  const state = getOrCreateAutonomyState(store, cls);
  if (state.high_risk_excluded) {
    return state;
  }

  const prev = state.consecutive_unchanged_approvals;
  const next = prev + 1;
  state.consecutive_unchanged_approvals = next;
  state.last_updated_at = new Date().toISOString();

  store.state.autonomy_events.unshift({
    id: crypto.randomUUID(),
    category_key: state.category_key,
    event_type: "increment",
    previous_count: prev,
    new_count: next,
    reason: "Unchanged human approval recorded",
    actor,
    created_at: new Date().toISOString(),
  });

  if (next >= state.threshold && !state.eligible) {
    state.eligible = true;
    if (state.status === "human_review") {
      state.status = "eligible";
    }
    store.state.autonomy_events.unshift({
      id: crypto.randomUUID(),
      category_key: state.category_key,
      event_type: "eligible",
      previous_count: next,
      new_count: next,
      reason: `Reached ${state.threshold} consecutive unchanged approvals`,
      actor: "system",
      created_at: new Date().toISOString(),
    });
  }

  store.save();
  return state;
}

export function resetAutonomyCounter(
  store: InboxStore,
  cls: EmailClassification,
  reason: string,
  actor: string
): AutonomyCategoryState {
  const state = getOrCreateAutonomyState(store, cls);
  const prev = state.consecutive_unchanged_approvals;
  state.consecutive_unchanged_approvals = 0;
  state.eligible = false;
  if (!state.high_risk_excluded) {
    state.status = state.status === "enabled" ? "suspended" : "human_review";
  }
  state.last_updated_at = new Date().toISOString();

  store.state.autonomy_events.unshift({
    id: crypto.randomUUID(),
    category_key: state.category_key,
    event_type: "reset",
    previous_count: prev,
    new_count: 0,
    reason,
    actor,
    created_at: new Date().toISOString(),
  });
  store.save();
  return state;
}

export function toggleAutonomy(
  store: InboxStore,
  categoryKey: string,
  enable: boolean,
  actor: string
): AutonomyCategoryState {
  const state = store.state.autonomy_states[categoryKey];
  if (!state) {
    throw new Error(`Category ${categoryKey} not found`);
  }
  if (state.high_risk_excluded) {
    throw new Error(`High-risk category ${categoryKey} cannot have autonomy enabled`);
  }
  if (enable && !state.eligible) {
    throw new Error(
      `Category ${categoryKey} has ${state.consecutive_unchanged_approvals}/${state.threshold} approvals and is not eligible yet`
    );
  }
  state.status = enable ? "enabled" : "suspended";
  state.last_updated_at = new Date().toISOString();
  store.state.autonomy_events.unshift({
    id: crypto.randomUUID(),
    category_key: categoryKey,
    event_type: enable ? "enabled" : "suspended",
    previous_count: state.consecutive_unchanged_approvals,
    new_count: state.consecutive_unchanged_approvals,
    reason: enable ? "Administrator enabled autonomy" : "Administrator suspended autonomy",
    actor,
    created_at: new Date().toISOString(),
  });
  store.save();
  return state;
}
