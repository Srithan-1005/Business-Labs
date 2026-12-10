from typing import List, Optional
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from app.core.config import get_settings
from app.core.database import SessionLocal, get_db
from app.escalation.service import create_escalation, list_escalations, resolve_escalation
from app.ingestion.sitemap import run_sitemap_ingestion, seed_sample_knowledge_base
from app.models.db_models import (
    Article,
    ArticleChunk,
    ArticleImage,
    AuditLog,
    EscalationTask,
    ImageAnalysis,
    IngestionRun,
    ModelRun,
    SystemSetting,
)
from app.rag.qa_service import answer_question
from app.schemas.knowledge import (
    ArticleDetail,
    ArticleSummary,
    EscalationCreateRequest,
    EscalationResolveRequest,
    EscalationResponse,
    ImageDetail,
    IngestionRunRequest,
    IngestionStatusResponse,
    KnowledgeQueryRequest,
    KnowledgeQueryResponse,
    KnowledgeStatsResponse,
)

router = APIRouter()


@router.get("/health")
def health_check():
    settings = get_settings()
    return {
        "status": "ok",
        "service": "task1-knowledge-brain",
        "mode": "demo" if settings.is_demo_mode else "live",
        "anthropic_configured": bool(settings.ANTHROPIC_API_KEY.strip()),
        "embedding_provider": settings.EMBEDDING_PROVIDER,
    }


@router.post("/api/v1/knowledge/query", response_model=KnowledgeQueryResponse)
def query_knowledge(req: KnowledgeQueryRequest, db: Session = Depends(get_db)):
    return answer_question(db, req)


async def _bg_ingestion(req_dict: dict):
    db = SessionLocal()
    try:
        await run_sitemap_ingestion(
            db=db,
            sitemap_url=req_dict.get("sitemap_url"),
            max_articles=req_dict.get("max_articles"),
            run_type=req_dict.get("run_type", "manual"),
            resume_run_id=req_dict.get("resume_run_id"),
            process_images=req_dict.get("process_images", True),
        )
    finally:
        db.close()


@router.post("/api/v1/ingestion/run", response_model=IngestionStatusResponse)
async def trigger_ingestion(
    req: IngestionRunRequest,
    background_tasks: BackgroundTasks,
    sync: bool = Query(default=False, description="Run synchronously when true (useful for tests)"),
    db: Session = Depends(get_db),
):
    if sync:
        run = await run_sitemap_ingestion(
            db=db,
            sitemap_url=req.sitemap_url,
            max_articles=req.max_articles,
            run_type=req.run_type,
            resume_run_id=req.resume_run_id,
            process_images=req.process_images,
        )
        return IngestionStatusResponse.model_validate(run, from_attributes=True)

    run = IngestionRun(run_type=req.run_type, status="queued")
    db.add(run)
    db.commit()
    db.refresh(run)
    background_tasks.add_task(_bg_ingestion, {**req.model_dump(), "resume_run_id": run.id})
    return IngestionStatusResponse.model_validate(run, from_attributes=True)


@router.post("/api/v1/ingestion/seed-sample")
def seed_sample(db: Session = Depends(get_db)):
    added = seed_sample_knowledge_base(db)
    return {"added_articles": added, "message": f"Seeded {added} sample Brilliant Directories articles."}


@router.get("/api/v1/ingestion/status", response_model=List[IngestionStatusResponse])
def ingestion_status(limit: int = 10, db: Session = Depends(get_db)):
    runs = db.query(IngestionRun).order_by(IngestionRun.started_at.desc()).limit(limit).all()
    return [IngestionStatusResponse.model_validate(r, from_attributes=True) for r in runs]


@router.get("/api/v1/knowledge/articles", response_model=List[ArticleSummary])
def list_articles(
    q: Optional[str] = None,
    category: Optional[str] = None,
    include_inactive: bool = False,
    limit: int = 100,
    db: Session = Depends(get_db),
):
    stmt = db.query(Article)
    if not include_inactive:
        stmt = stmt.filter(Article.is_active.is_(True))
    if category:
        stmt = stmt.filter(Article.category == category)
    if q:
        like = f"%{q}%"
        stmt = stmt.filter((Article.title.ilike(like)) | (Article.content_markdown.ilike(like)))
    articles = stmt.order_by(Article.updated_at.desc()).limit(limit).all()
    out: List[ArticleSummary] = []
    for a in articles:
        chunk_count = db.query(ArticleChunk).filter(ArticleChunk.article_id == a.id, ArticleChunk.is_active.is_(True)).count()
        image_count = db.query(ArticleImage).filter(ArticleImage.article_id == a.id).count()
        out.append(
            ArticleSummary(
                id=a.id,
                url=a.url,
                title=a.title,
                category=a.category,
                folder=a.folder,
                source_type=a.source_type,
                is_active=a.is_active,
                ingestion_status=a.ingestion_status,
                chunk_count=chunk_count,
                image_count=image_count,
                last_crawled_at=a.last_crawled_at,
            )
        )
    return out


@router.get("/api/v1/knowledge/articles/{article_id}", response_model=ArticleDetail)
def get_article(article_id: str, db: Session = Depends(get_db)):
    a = db.query(Article).filter(Article.id == article_id).first()
    if not a:
        raise HTTPException(status_code=404, detail="Article not found")
    chunk_count = db.query(ArticleChunk).filter(ArticleChunk.article_id == a.id, ArticleChunk.is_active.is_(True)).count()
    imgs = db.query(ArticleImage).filter(ArticleImage.article_id == a.id).all()
    img_details: List[ImageDetail] = []
    for img in imgs:
        analysis = db.query(ImageAnalysis).filter(ImageAnalysis.image_id == img.id).first()
        img_details.append(
            ImageDetail(
                id=img.id,
                image_url=img.image_url,
                alt_text=img.alt_text,
                is_decorative=img.is_decorative,
                description=analysis.description if analysis else None,
                extracted_text=analysis.extracted_text if analysis else None,
            )
        )
    return ArticleDetail(
        id=a.id,
        url=a.url,
        title=a.title,
        category=a.category,
        folder=a.folder,
        source_type=a.source_type,
        is_active=a.is_active,
        ingestion_status=a.ingestion_status,
        chunk_count=chunk_count,
        image_count=len(img_details),
        last_crawled_at=a.last_crawled_at,
        content_markdown=a.content_markdown,
        images=img_details,
    )


@router.get("/api/v1/escalations", response_model=List[EscalationResponse])
def api_list_escalations(status: Optional[str] = None, db: Session = Depends(get_db)):
    return list_escalations(db, status=status)


@router.post("/api/v1/escalations", response_model=EscalationResponse)
def api_create_escalation(req: EscalationCreateRequest, db: Session = Depends(get_db)):
    return create_escalation(db, req)


@router.post("/api/v1/escalations/{escalation_id}/resolve", response_model=EscalationResponse)
def api_resolve_escalation(
    escalation_id: str, req: EscalationResolveRequest, db: Session = Depends(get_db)
):
    try:
        return resolve_escalation(db, escalation_id, req)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/api/v1/knowledge/stats", response_model=KnowledgeStatsResponse)
def knowledge_stats(db: Session = Depends(get_db)):
    settings = get_settings()
    last_run = db.query(IngestionRun).order_by(IngestionRun.started_at.desc()).first()
    return KnowledgeStatsResponse(
        total_articles=db.query(Article).count(),
        active_articles=db.query(Article).filter(Article.is_active.is_(True)).count(),
        expert_articles=db.query(Article).filter(Article.source_type == "expert_approved", Article.is_active.is_(True)).count(),
        total_chunks=db.query(ArticleChunk).count(),
        active_chunks=db.query(ArticleChunk).filter(ArticleChunk.is_active.is_(True)).count(),
        total_images=db.query(ArticleImage).count(),
        analyzed_images=db.query(ImageAnalysis).count(),
        open_escalations=db.query(EscalationTask).filter(EscalationTask.status == "open").count(),
        resolved_escalations=db.query(EscalationTask).filter(EscalationTask.status == "resolved").count(),
        total_queries=db.query(ModelRun).filter(ModelRun.workflow_step == "knowledge_qa").count(),
        last_ingestion=IngestionStatusResponse.model_validate(last_run, from_attributes=True) if last_run else None,
        mode="demo" if settings.is_demo_mode else "live",
    )


@router.get("/api/v1/audit")
def get_audit_logs(limit: int = 50, db: Session = Depends(get_db)):
    logs = db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit).all()
    runs = db.query(ModelRun).order_by(ModelRun.created_at.desc()).limit(limit).all()
    return {
        "audit_logs": [
            {
                "id": l.id,
                "service": l.service,
                "event_type": l.event_type,
                "actor": l.actor,
                "entity_type": l.entity_type,
                "entity_id": l.entity_id,
                "details": l.details,
                "created_at": l.created_at,
            }
            for l in logs
        ],
        "model_runs": [
            {
                "id": r.id,
                "task_name": r.task_name,
                "workflow_step": r.workflow_step,
                "model_id": r.model_id,
                "prompt_version": r.prompt_version,
                "input_tokens": r.input_tokens,
                "output_tokens": r.output_tokens,
                "latency_ms": r.latency_ms,
                "estimated_cost_usd": r.estimated_cost_usd,
                "success": r.success,
                "validation_outcome": r.validation_outcome,
                "mode": r.mode,
                "created_at": r.created_at,
            }
            for r in runs
        ],
    }


@router.get("/api/v1/settings")
def get_system_settings(db: Session = Depends(get_db)):
    settings = get_settings()
    stored = {row.key: row.value for row in db.query(SystemSetting).all()}
    return {
        "anthropic_configured": bool(settings.ANTHROPIC_API_KEY.strip()),
        "mode": "demo" if settings.is_demo_mode else "live",
        "models": {
            "primary": settings.CLAUDE_MODEL_PRIMARY,
            "fast": settings.CLAUDE_MODEL_FAST,
            "vision": settings.CLAUDE_MODEL_VISION,
        },
        "embedding_provider": settings.EMBEDDING_PROVIDER,
        "daily_refresh_enabled": settings.DAILY_REFRESH_ENABLED,
        "sitemap_url": settings.SITEMAP_URL,
        "custom_settings": stored,
    }


@router.put("/api/v1/settings/{key}")
def update_system_setting(key: str, payload: dict, db: Session = Depends(get_db)):
    if "api_key" in key.lower() or "secret" in key.lower():
        raise HTTPException(status_code=400, detail="Secrets must be configured via environment variables, not stored in DB.")
    row = db.query(SystemSetting).filter(SystemSetting.key == key).first()
    if row:
        row.value = payload
    else:
        row = SystemSetting(key=key, value=payload)
        db.add(row)
    db.commit()
    return {"key": key, "value": row.value}
