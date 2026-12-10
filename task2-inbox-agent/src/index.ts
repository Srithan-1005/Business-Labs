import cors from "cors";
import express from "express";
import { createRouter } from "./api/routes.js";
import { buildSampleEmails } from "./data/sampleEmails.js";
import { getConfig } from "./services/config.js";
import { InboxStore } from "./services/store.js";

const cfg = getConfig();
const store = new InboxStore(cfg.dataFilePath);

// Seed the 52 sample emails on first boot if empty
if (store.state.emails.length === 0) {
  for (const s of buildSampleEmails()) {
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
  }
  store.save();
}

const app = express();
app.use(cors());
app.use(express.json({ limit: "1mb" }));
app.use(createRouter(store));

app.listen(cfg.port, () => {
  console.log(`Task 2 Inbox Agent listening on http://localhost:${cfg.port} (mode=${cfg.demoMode ? "demo" : "live"})`);
});
