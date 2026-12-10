import hashlib
from typing import List
from sqlalchemy.orm import Session
from app.chunking.chunker import chunk_markdown
from app.embeddings.embedder import embed_text
from app.models.db_models import (
    Article,
    ArticleChunk,
    AuditLog,
    EscalationTask,
    ExpertAnswer,
    utcnow,
)
from app.schemas.knowledge import (
    EscalationCreateRequest,
    EscalationResolveRequest,
    EscalationResponse,
)


def _to_response(task: EscalationTask) -> EscalationResponse:
    return EscalationResponse(
        id=task.id,
        question=task.question,
        session_context=task.session_context,
        reason=task.reason,
        status=task.status,
        assigned_reviewer=task.assigned_reviewer,
        expert_answer=task.expert_answer.answer_text if task.expert_answer else None,
        approved_by=task.expert_answer.approved_by if task.expert_answer else None,
        created_at=task.created_at,
        updated_at=task.updated_at,
    )


def list_escalations(db: Session, status: str | None = None) -> List[EscalationResponse]:
    q = db.query(EscalationTask).order_by(EscalationTask.created_at.desc())
    if status:
        q = q.filter(EscalationTask.status == status)
    return [_to_response(t) for t in q.all()]


def create_escalation(db: Session, req: EscalationCreateRequest) -> EscalationResponse:
    task = EscalationTask(
        question=req.question,
        session_context=req.session_context,
        reason=req.reason,
        retrieval_results=req.retrieval_results,
        status="open",
    )
    db.add(task)
    db.add(
        AuditLog(
            service="task1",
            event_type="escalation_created_manual",
            actor="user",
            entity_type="escalation_task",
            entity_id=task.id,
            details={"question": req.question[:200]},
        )
    )
    db.commit()
    db.refresh(task)
    return _to_response(task)


def resolve_escalation(
    db: Session, escalation_id: str, req: EscalationResolveRequest
) -> EscalationResponse:
    task = db.query(EscalationTask).filter(EscalationTask.id == escalation_id).first()
    if not task:
        raise KeyError(f"Escalation {escalation_id} not found")

    title = req.title or f"Expert Answer: {task.question[:80]}"
    md = f"# {title}\n\n## Question\n{task.question}\n\n## Verified Expert Answer\n{req.answer_text}"
    content_hash = hashlib.sha256(md.encode("utf-8")).hexdigest()
    internal_url = f"internal://expert-knowledge/{task.id}"

    article = db.query(Article).filter(Article.url == internal_url).first()
    if not article:
        article = Article(
            url=internal_url,
            title=title,
            category=req.category,
            folder="Expert Approved",
            content_markdown=md,
            content_hash=content_hash,
            http_status=200,
            ingestion_status="indexed",
            is_active=True,
            source_type="expert_approved",
        )
        db.add(article)
        db.flush()
    else:
        article.title = title
        article.content_markdown = md
        article.content_hash = content_hash
        article.is_active = True
        article.updated_at = utcnow()
        db.query(ArticleChunk).filter(ArticleChunk.article_id == article.id).delete()

    for ch in chunk_markdown(md, title=title):
        db.add(
            ArticleChunk(
                article_id=article.id,
                chunk_index=ch.chunk_index,
                heading=ch.heading,
                content=ch.content,
                token_count=ch.token_count,
                embedding_json=embed_text(f"{title} {ch.heading or ''} {ch.content}"),
                is_active=True,
                has_image_context=False,
            )
        )

    if task.expert_answer:
        task.expert_answer.answer_text = req.answer_text
        task.expert_answer.approved_by = req.approved_by
        task.expert_answer.article_id = article.id
    else:
        db.add(
            ExpertAnswer(
                escalation_id=task.id,
                answer_text=req.answer_text,
                approved_by=req.approved_by,
                article_id=article.id,
            )
        )

    task.status = "resolved"
    task.assigned_reviewer = req.approved_by
    task.updated_at = utcnow()

    db.add(
        AuditLog(
            service="task1",
            event_type="escalation_resolved",
            actor=req.approved_by,
            entity_type="escalation_task",
            entity_id=task.id,
            details={"article_id": article.id, "source_type": "expert_approved"},
        )
    )
    db.commit()
    db.refresh(task)
    return _to_response(task)
