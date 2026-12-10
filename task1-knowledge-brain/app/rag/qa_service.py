import re
from typing import List
from pydantic import BaseModel
from sqlalchemy.orm import Session
from app.core.ai_client import call_claude_structured
from app.core.security import sanitize_untrusted_text
from app.models.db_models import AuditLog, EscalationTask
from app.prompts import knowledge_qa as qa_prompt
from app.retrieval.hybrid_retriever import RetrievedChunk, retrieve_chunks
from app.schemas.knowledge import (
    CitationItem,
    KnowledgeQueryRequest,
    KnowledgeQueryResponse,
    RetrievalMetadata,
)

NO_ANSWER_TEXT = (
    "I couldn't find enough verified information in the available knowledge base "
    "to answer this confidently."
)

CONFIDENCE_THRESHOLD = 0.30


class QAModelOutput(BaseModel):
    answer: str
    insufficient_evidence: bool = False
    cited_indices: List[int] = []
    reasoning_summary: str = ""


def _synthesize_demo_answer(question: str, chunks: List[RetrievedChunk]) -> dict:
    """Deterministic grounded synthesis for Demo Mode using only retrieved chunk text."""
    if not chunks:
        return {
            "answer": NO_ANSWER_TEXT,
            "insufficient_evidence": True,
            "cited_indices": [],
            "reasoning_summary": "No matching chunks retrieved.",
        }

    top = chunks[0]
    q_words = {w for w in re.findall(r"[a-z0-9]+", question.lower()) if len(w) > 3}
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", top.content) if len(s.strip()) > 20]
    relevant = [
        s for s in sentences
        if any(w in s.lower() for w in q_words)
    ]
    chosen = relevant[:3] if relevant else sentences[:2]
    summary_body = " ".join(chosen) if chosen else top.content[:350]

    cited = [1]
    extra_note = ""
    if len(chunks) > 1 and chunks[1].combined_score >= top.combined_score * 0.7:
        cited.append(2)
        extra_note = f" Additional details are covered in {chunks[1].article_title} [2]."

    return {
        "answer": f"Based on **{top.article_title}** [1]: {summary_body}{extra_note}",
        "insufficient_evidence": False,
        "cited_indices": cited,
        "reasoning_summary": f"Grounded in {len(cited)} retrieved knowledge base chunk(s).",
    }


def answer_question(
    db: Session,
    req: KnowledgeQueryRequest,
    model_override: str | None = None,
) -> KnowledgeQueryResponse:
    clean_q = sanitize_untrusted_text(req.question, max_chars=2000)
    chunks, confidence = retrieve_chunks(
        db=db,
        query=clean_q,
        top_k=req.top_k,
        include_images=req.include_images,
        category=req.category,
        source_type=req.source_type,
    )

    images_matched = sum(1 for c in chunks if c.has_image_context)

    # Evidence quality gate: abstain and escalate when evidence is inadequate
    if not chunks or confidence < CONFIDENCE_THRESHOLD:
        escalation = EscalationTask(
            question=clean_q,
            reason=f"Insufficient verified evidence (confidence={confidence:.2f} < {CONFIDENCE_THRESHOLD:.2f})",
            retrieval_results=[
                {"article_title": c.article_title, "url": c.url, "score": c.combined_score}
                for c in chunks
            ],
            status="open",
        )
        db.add(escalation)
        db.add(
            AuditLog(
                service="task1",
                event_type="escalation_created",
                actor="system",
                entity_type="escalation_task",
                entity_id=escalation.id,
                details={"question": clean_q[:200], "confidence": confidence},
            )
        )
        db.commit()
        db.refresh(escalation)

        return KnowledgeQueryResponse(
            answer=NO_ANSWER_TEXT,
            confidence=confidence,
            needs_human_review=True,
            escalation_id=escalation.id,
            citations=[],
            retrieval_metadata=RetrievalMetadata(
                chunks_retrieved=len(chunks),
                images_matched=images_matched,
                model_id="abstained",
                prompt_version=qa_prompt.PROMPT_VERSION,
                mode="demo",
                latency_ms=0,
            ),
        )

    evidence_blocks = [
        {
            "article_title": c.article_title,
            "url": c.url,
            "heading": c.heading,
            "source_type": c.source_type,
            "content": c.content,
        }
        for c in chunks
    ]
    user_prompt = qa_prompt.build_user_prompt(clean_q, evidence_blocks)

    parsed, meta = call_claude_structured(
        db=db,
        workflow_step="knowledge_qa",
        system_prompt=qa_prompt.SYSTEM_PROMPT,
        user_prompt=user_prompt,
        schema=QAModelOutput,
        prompt_version=qa_prompt.PROMPT_VERSION,
        tier="primary",
        demo_fallback_fn=lambda: _synthesize_demo_answer(clean_q, chunks),
        model_override=model_override,
    )

    if parsed.insufficient_evidence:
        escalation = EscalationTask(
            question=clean_q,
            reason="Model judged retrieved evidence insufficient to answer reliably.",
            retrieval_results=[
                {"article_title": c.article_title, "url": c.url, "score": c.combined_score}
                for c in chunks
            ],
            status="open",
        )
        db.add(escalation)
        db.commit()
        db.refresh(escalation)
        return KnowledgeQueryResponse(
            answer=NO_ANSWER_TEXT,
            confidence=confidence,
            needs_human_review=True,
            escalation_id=escalation.id,
            citations=[],
            retrieval_metadata=RetrievalMetadata(
                chunks_retrieved=len(chunks),
                images_matched=images_matched,
                model_id=meta["model_id"],
                prompt_version=meta["prompt_version"],
                mode=meta["mode"],
                latency_ms=meta["latency_ms"],
            ),
        )

    # Validate cited indices against actual retrieved chunks (never invent citations)
    valid_indices = [i for i in parsed.cited_indices if 1 <= i <= len(chunks)]
    if not valid_indices:
        valid_indices = [1]

    citations: List[CitationItem] = []
    seen_urls = set()
    for idx in valid_indices:
        c = chunks[idx - 1]
        if c.url in seen_urls:
            continue
        seen_urls.add(c.url)
        citations.append(
            CitationItem(
                article_id=c.article_id,
                article_title=c.article_title,
                url=c.url,
                section=c.heading,
                excerpt=c.content[:280],
                source_type=c.source_type,
                score=c.combined_score,
            )
        )

    return KnowledgeQueryResponse(
        answer=parsed.answer,
        confidence=confidence,
        needs_human_review=False,
        escalation_id=None,
        citations=citations,
        retrieval_metadata=RetrievalMetadata(
            chunks_retrieved=len(chunks),
            images_matched=images_matched,
            model_id=meta["model_id"],
            prompt_version=meta["prompt_version"],
            mode=meta["mode"],
            latency_ms=meta["latency_ms"],
        ),
    )
