export interface AppConfig {
  port: number;
  demoMode: boolean;
  anthropicApiKey: string;
  claudeModelPrimary: string;
  claudeModelFast: string;
  task1ApiUrl: string;
  companyVoice: string;
  autonomyThreshold: number;
  emailProvider: "demo" | "smtp";
  dataFilePath: string;
}

export function getConfig(): AppConfig {
  const apiKey = (process.env.ANTHROPIC_API_KEY ?? "").trim();
  const demoEnv = (process.env.DEMO_MODE ?? "true").toLowerCase() === "true";
  return {
    port: Number(process.env.PORT ?? 8002),
    demoMode: demoEnv || apiKey.length === 0,
    anthropicApiKey: apiKey,
    claudeModelPrimary: process.env.CLAUDE_MODEL_PRIMARY ?? "claude-sonnet-4-20250514",
    claudeModelFast: process.env.CLAUDE_MODEL_FAST ?? "claude-haiku-4-20250514",
    task1ApiUrl: process.env.TASK1_API_URL ?? "http://localhost:8001",
    companyVoice:
      process.env.COMPANY_VOICE ??
      "Professional, empathetic, concise, and strictly factual. Never overpromise or invent policies.",
    autonomyThreshold: Number(process.env.AUTONOMY_THRESHOLD ?? 20),
    emailProvider: (process.env.EMAIL_PROVIDER === "smtp" ? "smtp" : "demo"),
    dataFilePath: process.env.TASK2_DATA_FILE ?? "./data/task2_inbox.json",
  };
}
