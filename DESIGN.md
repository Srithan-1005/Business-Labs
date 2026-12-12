# System Design Document (`DESIGN.md`)

## 1. Problem & Business Reasoning
Technical consulting teams spend significant time answering repetitive product configuration questions, triaging customer emails with inconsistent quality, and manually translating discovery call transcripts into Scopes of Work (SOWs), effort estimates, and proposals. The **AI Tech Consultant** platform automates these three workflows while enforcing strict grounding, deterministic business rules, and human-in-the-loop governance.

## 2. Architecture Overview
```
                         USER
                          |
                          v
               NEXT.JS FRONTEND (3000)
                          |
          +---------------+---------------+
          |               |               |
          v               v               v
     TASK 1 API       TASK 2 API       TASK 3 API
     Python/FastAPI   TS/Express       Python/FastAPI
     (Port 8001)      (Port 8002)      (Port 8003)
          |               |               |
          |<--------------+-------------->|
          |     HTTP /api/v1/knowledge/query
          v
   KNOWLEDGE BRAIN
   (PostgreSQL+pgvector / SQLite)
```

### Task Boundaries & Integration
- **Task 1 (`task1-knowledge-brain`)** is the single source of product truth. Neither Task 2 nor Task 3 duplicates crawling, chunking, embedding, or RAG logic; both call `POST /api/v1/knowledge/query` over HTTP.
- **Shared Contracts** are documented in `shared/contracts/README.md`.

## 3. Key Design Decisions
- **Deterministic Business Rules vs. AI Reasoning**: AI is used for extraction, classification, grounded synthesis, and drafting. Deterministic code handles hour/cost arithmetic, confidence calibration (`hybrid_retrieval_score_v1`), 20-approval autonomy counters, and scope version state transitions.
- **Dual-Mode Persistence**: Supports PostgreSQL + pgvector in Docker Compose (`database/migrations/001_init_postgres.sql`) and zero-dependency SQLite/JSON locally so the platform runs and tests cleanly on any machine.
- **Safe Demo Mode**: When `ANTHROPIC_API_KEY` is unset, all three services start cleanly in clearly labeled Demo Mode and never fabricate live API calls or send external emails.
- **Features Deliberately Dropped**: Multi-tenant OAuth/SSO, live SMTP email sending by default, and heavy distributed message brokers (Redis/Celery) were omitted to keep the 4-day capstone reliable, explainable, and runnable with one command.

## 4. Security & Failure Handling
- **SSRF Protection**: `validate_safe_url` blocks localhost, private, loopback, and link-local IPs during sitemap crawling and image downloading.
- **Prompt Injection Defense**: Scraped articles, customer emails, and meeting transcripts are treated as untrusted data; Task 2 also runs explicit injection detection that forces mandatory human review.
- **Graceful Degradation**: If Task 1 is unreachable, Task 2 marks drafts as `needs_human_review` without inventing product facts, and Task 3 flags requirements as `needs_investigation` rather than impossible.
