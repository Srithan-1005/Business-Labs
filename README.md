# AI Tech Consultant

An integrated, production-minded B2B AI operations platform implementing three independent services behind a unified Next.js dashboard:

1. **Task 1 — Knowledge Brain (`task1-knowledge-brain/`, Python/FastAPI, port `8001`)**: Polite, resumable sitemap ingestion for Brilliant Directories Solution Center, boilerplate-free HTML parsing, cost-aware image/screenshot analysis, heading-aware chunking, hybrid semantic + keyword retrieval, grounded Q&A with citations, automatic human escalation, and daily incremental refresh.
2. **Task 2 — Inbox Agent (`task2-inbox-agent/`, TypeScript strict mode/Express, port `8002`)**: 52 realistic customer email fixtures across 10 intents, structured classification, live HTTP integration with Task 1, company-voice reply drafting, human review workflow, feedback learning with prompt versioning/rollback, and the 20-consecutive-approval autonomy rule.
3. **Task 3 — Meeting to Scope (`task3-meeting-to-scope/`, Python/FastAPI, port `8003`)**: Controlled 5-agent pipeline (Transcript Analyst, Product Feasibility via Task 1 API, Scope of Work, Deterministic Estimation, Proposal), follow-up meeting scope change detection (`ADDED`, `MODIFIED`, `REMOVED`, `OUT_OF_SCOPE`, `AMBIGUOUS`), version history, and mandatory human approval.

## Tech Stack
- **Frontend**: Next.js 15, React 19, TypeScript, Tailwind CSS, Lucide Icons
- **Backends**: Python 3.12 (FastAPI, Pydantic, SQLAlchemy, BeautifulSoup, httpx, NumPy), Node.js 22+ (TypeScript strict mode, Express, Zod)
- **AI**: Anthropic Claude (`@anthropic-ai/sdk` and `anthropic`), with clearly labeled Demo Mode when `ANTHROPIC_API_KEY` is unset
- **Database**: PostgreSQL + pgvector (Docker Compose) or SQLite + JSON persistence (local zero-dependency mode)

## Setup & One-Command Startup

1. Copy environment template:
   ```bash
   cp .env.example .env
   ```
   Set `ANTHROPIC_API_KEY` for live Claude mode, or leave it blank to run in clearly labeled Demo Mode.

2. **Docker Compose (recommended)**:
   ```bash
   docker compose up --build
   ```

3. **Local Windows Startup (without Docker)**:
   ```powershell
   powershell -ExecutionPolicy Bypass -File scripts/start_local.ps1
   ```

Open `http://localhost:3000` for the dashboard.

## Running Tests & Evaluations
```bash
pytest task1-knowledge-brain/tests/test_knowledge_brain.py -v
cd task2-inbox-agent && npm run typecheck && npm test
pytest task3-meeting-to-scope/tests/test_meeting_to_scope.py -v
python shared/evaluation/run_evals.py
```
