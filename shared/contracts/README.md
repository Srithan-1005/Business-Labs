# Shared API Contracts

Tasks 2 and 3 MUST communicate with Task 1 (Knowledge Brain) strictly via HTTP APIs defined here. Do not import internal modules across tasks.

## Task 1 Knowledge Brain API (`http://localhost:8001`)

### `POST /api/v1/knowledge/query`
Request:
```json
{
  "question": "How can I configure a payment option?",
  "top_k": 5,
  "include_images": true
}
```
Response:
```json
{
  "answer": "Grounded answer...",
  "confidence": 0.91,
  "confidence_method": "hybrid_retrieval_score_v1",
  "needs_human_review": false,
  "escalation_id": null,
  "citations": [
    {
      "article_id": "uuid",
      "article_title": "Example article",
      "url": "https://support.brilliantdirectories.com/...",
      "section": "Payment Settings",
      "excerpt": "Supporting evidence...",
      "source_type": "public_article",
      "score": 0.89
    }
  ],
  "retrieval_metadata": {
    "chunks_retrieved": 5,
    "images_matched": 1,
    "model_id": "claude-sonnet-4-20250514",
    "prompt_version": "kb-qa-v1",
    "mode": "demo",
    "latency_ms": 42
  }
}
```

### Other Core Endpoints
- `GET /health`
- `POST /api/v1/ingestion/run`
- `GET /api/v1/ingestion/status`
- `GET /api/v1/knowledge/articles`
- `GET /api/v1/knowledge/articles/{article_id}`
- `GET /api/v1/escalations`
- `POST /api/v1/escalations`
- `POST /api/v1/escalations/{id}/resolve`
- `GET /api/v1/knowledge/stats`
- `GET /api/v1/audit`
- `GET /api/v1/settings` / `PUT /api/v1/settings`
