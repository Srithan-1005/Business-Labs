# AI Development Log (`AI_LOG.md`)

## 5 Most Useful Prompts Used During Development

1. **Repository & Boundary Design**: *"Design a modular repository with separate folders for Task 1 (Python/FastAPI), Task 2 (TypeScript strict mode), Task 3 (Python/FastAPI), and Next.js frontend, where Tasks 2 and 3 consume Task 1 strictly over documented HTTP contracts."*
2. **Polite Resumable Sitemap Ingestion**: *"Implement async sitemap ingestion with configurable concurrency, request delay, exponential backoff, SSRF URL validation, per-URL status tracking for resume, and deactivation of removed articles."*
3. **20-Consecutive-Approval Autonomy Governance**: *"Implement an auditable autonomy state machine keyed by category::intent that increments only on unchanged human approvals, resets on edits/rejections, excludes high-risk intents, and requires explicit admin enablement."*
4. **Deterministic Estimation & Follow-Up Change Detection**: *"Separate AI requirement extraction from deterministic Python hour/cost arithmetic, and compare follow-up transcripts against approved baselines to classify ADDED, MODIFIED, REMOVED, OUT_OF_SCOPE, and AMBIGUOUS items."*
5. **Cross-Task Evaluation Harness**: *"Build a reproducible evaluation script running 20+ cases per task, comparing Claude Sonnet vs Haiku, and writing measured results to shared/evaluation/results.json."*

## Real Rejected AI Implementation

- **What was generated**: In `task2-inbox-agent/src/schemas/inbox.ts`, `EmailClassificationSchema` initially defined `prompt_injection_detected: z.boolean().default(false)`.
- **Why it was rejected**: Running `tsc --noEmit` in TypeScript strict mode (`"strict": true`) failed with `TS2322` because Zod's `.default(false)` makes the input type `boolean | undefined` while `callClaudeStructured<EmailClassification>` expected a strict `z.ZodType<EmailClassification>` where `prompt_injection_detected` is `boolean`.
- **What was implemented instead**: Removed `.default(false)` from `EmailClassificationSchema` so `prompt_injection_detected` is a strict required `z.boolean()`, ensuring compile-time and runtime schema parity.
