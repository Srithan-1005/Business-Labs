import { buildSampleEmails } from "../src/data/sampleEmails.js";
import { classifyEmail } from "../src/classification/classifier.js";
import { InboxStore } from "../src/services/store.js";

async function main() {
  const store = new InboxStore("./data/eval_task2.json");
  const samples = buildSampleEmails().slice(0, 25);
  let passed = 0;
  const latencies: number[] = [];
  const failures: Array<{ case_id: string; reason: string }> = [];

  for (const s of samples) {
    const t0 = Date.now();
    const { classification } = await classifyEmail(store, {
      id: s.sample_id,
      customer_name: s.customer_name,
      sender_address: s.sender_address,
      subject: s.subject,
      body: s.body,
      received_at: s.received_at,
      status: "new",
    });
    latencies.push(Date.now() - t0);
    const highRiskOk = s.risk === "high" ? classification.requires_human_approval === true : true;
    if (classification.intent === s.intent && highRiskOk) {
      passed++;
    } else {
      failures.push({
        case_id: s.sample_id,
        reason: `Expected ${s.intent}, got ${classification.intent}`,
      });
    }
  }

  console.log(
    JSON.stringify({
      total: samples.length,
      passed,
      avg_ms: Math.round(latencies.reduce((a, b) => a + b, 0) / latencies.length),
      failures,
    })
  );
}

main();
