import assert from "node:assert/strict";
import fs from "node:fs";
import test from "node:test";
import express from "express";
import { createRouter } from "../src/api/routes.js";
import { buildSampleEmails } from "../src/data/sampleEmails.js";
import { KnowledgeBrainClient } from "../src/knowledge-client/client.js";
import { KnowledgeQueryResult } from "../src/schemas/inbox.js";
import { InboxStore } from "../src/services/store.js";

const TEST_DB = "./data/test_task2.json";

function cleanup() {
  if (fs.existsSync(TEST_DB)) fs.unlinkSync(TEST_DB);
}

class MockKBClient extends KnowledgeBrainClient {
  private available: boolean;
  constructor(available = true) {
    super("http://localhost:8001");
    this.available = available;
  }
  override async query(): Promise<KnowledgeQueryResult> {
    if (!this.available) {
      return {
        available: false,
        answer: "",
        confidence: 0,
        needs_human_review: true,
        citations: [],
        error: "Knowledge Brain offline",
      };
    }
    return {
      available: true,
      answer: "Go to Finance > Payment Settings and select Stripe.",
      confidence: 0.91,
      needs_human_review: false,
      citations: [
        {
          article_id: "art-1",
          article_title: "How to Connect Stripe Payment Gateway",
          url: "https://support.brilliantdirectories.com/stripe",
          section: "Step-by-Step Configuration",
          excerpt: "Select Stripe from Active Payment Gateway.",
          source_type: "public_article",
          score: 0.91,
        },
      ],
    };
  }
}

test("Sample email dataset has >= 50 realistic examples covering all 10 intents", () => {
  const samples = buildSampleEmails();
  assert.ok(samples.length >= 50, `Expected >= 50 emails, got ${samples.length}`);
  const intents = new Set(samples.map((s) => s.intent));
  assert.equal(intents.size, 10);
});

test("20-consecutive-approval autonomy rule increments, qualifies, and resets on edit", async () => {
  cleanup();
  const store = new InboxStore(TEST_DB);
  const app = express();
  app.use(express.json());
  app.use(createRouter(store, new MockKBClient(true)));

  const server = app.listen(0);
  const port = (server.address() as { port: number }).port;
  const base = `http://localhost:${port}`;

  try {
    // Process & approve 20 unchanged how-to emails
    for (let i = 1; i <= 20; i++) {
      const createRes = await fetch(`${base}/api/v1/inbox/emails`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          customer_name: `User ${i}`,
          sender_address: `user${i}@example.com`,
          subject: "How do I connect Stripe?",
          body: "Please tell me how to connect Stripe payment gateway in Brilliant Directories.",
        }),
      });
      const email = (await createRes.json()) as { id: string };

      const procRes = await fetch(`${base}/api/v1/inbox/emails/${email.id}/process`, { method: "POST" });
      assert.equal(procRes.status, 200);

      const revRes = await fetch(`${base}/api/v1/inbox/emails/${email.id}/review`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ action: "approve", reviewer: "QA Reviewer" }),
      });
      const reviewed = (await revRes.json()) as { review: { email_sent: boolean } };
      assert.equal(reviewed.review.email_sent, false); // Demo mode safety
    }

    const autoRes = await fetch(`${base}/api/v1/autonomy`);
    const autoData = (await autoRes.json()) as {
      categories: Array<{ category_key: string; consecutive_unchanged_approvals: number; eligible: boolean }>;
    };
    const cat = autoData.categories.find((c) => c.category_key === "Product Support::product_how_to");
    assert.ok(cat);
    assert.equal(cat.consecutive_unchanged_approvals, 20);
    assert.equal(cat.eligible, true);

    // Now edit one email -> counter must reset to 0
    const create21 = await fetch(`${base}/api/v1/inbox/emails`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        customer_name: "User 21",
        sender_address: "user21@example.com",
        subject: "How do I connect Stripe?",
        body: "How do I connect Stripe payment gateway?",
      }),
    });
    const email21 = (await create21.json()) as { id: string };
    await fetch(`${base}/api/v1/inbox/emails/${email21.id}/process`, { method: "POST" });
    await fetch(`${base}/api/v1/inbox/emails/${email21.id}/review`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        action: "edit",
        final_reply: "Custom edited reply by human reviewer.",
        reviewer: "QA Reviewer",
      }),
    });

    const autoRes2 = await fetch(`${base}/api/v1/autonomy`);
    const autoData2 = (await autoRes2.json()) as {
      categories: Array<{ category_key: string; consecutive_unchanged_approvals: number; eligible: boolean }>;
    };
    const cat2 = autoData2.categories.find((c) => c.category_key === "Product Support::product_how_to");
    assert.equal(cat2?.consecutive_unchanged_approvals, 0);
    assert.equal(cat2?.eligible, false);
  } finally {
    server.close();
    cleanup();
  }
});

test("High-risk refund and KB-unavailable fallback enforce human review", async () => {
  cleanup();
  const store = new InboxStore(TEST_DB);
  const app = express();
  app.use(express.json());
  app.use(createRouter(store, new MockKBClient(false)));

  const server = app.listen(0);
  const port = (server.address() as { port: number }).port;
  const base = `http://localhost:${port}`;

  try {
    const res1 = await fetch(`${base}/api/v1/inbox/emails`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        customer_name: "Refund User",
        sender_address: "refund@example.com",
        subject: "Refund request",
        body: "Please issue a full refund for my annual plan.",
      }),
    });
    const e1 = (await res1.json()) as { id: string };
    const p1 = (await (await fetch(`${base}/api/v1/inbox/emails/${e1.id}/process`, { method: "POST" })).json()) as {
      classification: { risk: string; requires_human_approval: boolean };
    };
    assert.equal(p1.classification.risk, "high");
    assert.equal(p1.classification.requires_human_approval, true);

    const res2 = await fetch(`${base}/api/v1/inbox/emails`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        customer_name: "HowTo User",
        sender_address: "howto@example.com",
        subject: "How do I connect Stripe?",
        body: "Where do I enter Stripe keys?",
      }),
    });
    const e2 = (await res2.json()) as { id: string };
    const p2 = (await (await fetch(`${base}/api/v1/inbox/emails/${e2.id}/process`, { method: "POST" })).json()) as {
      knowledge_evidence: { available: boolean };
      classification: { requires_human_approval: boolean };
    };
    assert.equal(p2.knowledge_evidence.available, false);
    assert.equal(p2.classification.requires_human_approval, true);
  } finally {
    server.close();
    cleanup();
  }
});
