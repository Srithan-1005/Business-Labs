from typing import List, Optional
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session
from app.agents.orchestrator import run_meeting_pipeline
from app.core.config import get_settings
from app.core.database import get_db
from app.models.db_models import ApprovalEvent, AuditLog, Meeting, ModelRun, ScopeVersion, utcnow
from app.schemas.meeting import ApprovalActionRequest, MeetingCreateRequest, MeetingResponse
from app.transcript.samples import SYNTHETIC_TRANSCRIPTS, TRANSCRIPT_TEMPLATE

router = APIRouter()


def _serialize_version(v: Optional[ScopeVersion]) -> Optional[dict]:
    if not v:
        return None
    return {
        "id": v.id,
        "version_number": v.version_number,
        "baseline_version_id": v.baseline_version_id,
        "approval_status": v.approval_status,
        "extracted_requirements": v.extracted_requirements,
        "feasibility_results": v.feasibility_results,
        "sow_document": v.sow_document,
        "estimate_document": v.estimate_document,
        "proposal_document": v.proposal_document,
        "scope_changes": v.scope_changes,
        "created_at": v.created_at,
        "updated_at": v.updated_at,
        "approval_events": [
            {
                "id": e.id,
                "action": e.action,
                "actor": e.actor,
                "notes": e.notes,
                "created_at": e.created_at,
            }
            for e in v.approval_events
        ],
    }


def _to_meeting_response(db: Session, m: Meeting) -> MeetingResponse:
    latest = (
        db.query(ScopeVersion)
        .filter(ScopeVersion.meeting_id == m.id)
        .order_by(ScopeVersion.version_number.desc())
        .first()
    )
    return MeetingResponse(
        id=m.id,
        title=m.title,
        client_name=m.client_name,
        meeting_type=m.meeting_type,
        parent_meeting_id=m.parent_meeting_id,
        transcript_filename=m.transcript_filename,
        is_synthetic=m.is_synthetic,
        workflow_status=m.workflow_status,
        failed_step=m.failed_step,
        error_message=m.error_message,
        created_at=m.created_at,
        latest_version=_serialize_version(latest),
    )


@router.get("/health")
def health_check():
    settings = get_settings()
    return {
        "status": "ok",
        "service": "task3-meeting-to-scope",
        "mode": "demo" if settings.is_demo_mode else "live",
        "anthropic_configured": bool(settings.ANTHROPIC_API_KEY.strip()),
        "task1_api_url": settings.TASK1_API_URL,
        "hourly_rate_configured": settings.HOURLY_RATE_USD is not None,
    }


@router.get("/api/v1/meetings/template")
def get_transcript_template():
    return {"template": TRANSCRIPT_TEMPLATE}


@router.post("/api/v1/meetings/seed")
def seed_synthetic_meetings(db: Session = Depends(get_db)):
    added = 0
    parent_id = None
    for item in SYNTHETIC_TRANSCRIPTS:
        existing = db.query(Meeting).filter(Meeting.title == item["title"]).first()
        if existing:
            if item["key"] == "initial_discovery":
                parent_id = existing.id
            continue
        m = Meeting(
            title=item["title"],
            client_name=item["client_name"],
            meeting_type=item["meeting_type"],
            parent_meeting_id=parent_id if item["meeting_type"] == "follow_up" else None,
            transcript_text=item["transcript_text"],
            is_synthetic=True,
            workflow_status="uploaded",
        )
        db.add(m)
        db.flush()
        if item["key"] == "initial_discovery":
            parent_id = m.id
        added += 1
    db.commit()
    return {"added": added}


@router.get("/api/v1/meetings", response_model=List[MeetingResponse])
def list_meetings(db: Session = Depends(get_db)):
    items = db.query(Meeting).order_by(Meeting.created_at.desc()).all()
    return [_to_meeting_response(db, m) for m in items]


@router.get("/api/v1/meetings/{meeting_id}", response_model=MeetingResponse)
def get_meeting(meeting_id: str, db: Session = Depends(get_db)):
    m = db.query(Meeting).filter(Meeting.id == meeting_id).first()
    if not m:
        raise HTTPException(status_code=404, detail="Meeting not found")
    return _to_meeting_response(db, m)


@router.get("/api/v1/meetings/{meeting_id}/versions")
def get_meeting_versions(meeting_id: str, db: Session = Depends(get_db)):
    versions = (
        db.query(ScopeVersion)
        .filter(ScopeVersion.meeting_id == meeting_id)
        .order_by(ScopeVersion.version_number.desc())
        .all()
    )
    return [_serialize_version(v) for v in versions]


@router.post("/api/v1/meetings", response_model=MeetingResponse)
def create_meeting(req: MeetingCreateRequest, db: Session = Depends(get_db)):
    settings = get_settings()
    if len(req.transcript_text) > settings.MAX_TRANSCRIPT_CHARS:
        raise HTTPException(status_code=400, detail="Transcript exceeds max length limit.")
    m = Meeting(
        title=req.title,
        client_name=req.client_name,
        meeting_type=req.meeting_type,
        parent_meeting_id=req.parent_meeting_id,
        transcript_text=req.transcript_text,
        is_synthetic=req.is_synthetic,
        workflow_status="uploaded",
    )
    db.add(m)
    db.commit()
    db.refresh(m)
    return _to_meeting_response(db, m)


@router.post("/api/v1/meetings/upload", response_model=MeetingResponse)
async def upload_transcript_file(
    title: str = Form(...),
    client_name: str = Form(...),
    meeting_type: str = Form("initial"),
    parent_meeting_id: Optional[str] = Form(None),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    if not file.filename or not file.filename.lower().endswith((".txt", ".md")):
        raise HTTPException(status_code=400, detail="Only .txt and .md transcript files are supported.")
    raw = await file.read()
    if len(raw) > 2_000_000:
        raise HTTPException(status_code=400, detail="Transcript file exceeds 2MB upload limit.")
    text = raw.decode("utf-8", errors="replace")
    m = Meeting(
        title=title,
        client_name=client_name,
        meeting_type=meeting_type,
        parent_meeting_id=parent_meeting_id or None,
        transcript_filename=file.filename,
        transcript_text=text,
        is_synthetic=False,
        workflow_status="uploaded",
    )
    db.add(m)
    db.commit()
    db.refresh(m)
    return _to_meeting_response(db, m)


@router.post("/api/v1/meetings/{meeting_id}/process", response_model=MeetingResponse)
def process_meeting(meeting_id: str, db: Session = Depends(get_db)):
    m = db.query(Meeting).filter(Meeting.id == meeting_id).first()
    if not m:
        raise HTTPException(status_code=404, detail="Meeting not found")
    try:
        run_meeting_pipeline(db, m)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Pipeline failed: {exc}") from exc
    return _to_meeting_response(db, m)


@router.post("/api/v1/meetings/{meeting_id}/versions/{version_id}/approval")
def approve_or_reject_scope(
    meeting_id: str,
    version_id: str,
    req: ApprovalActionRequest,
    db: Session = Depends(get_db),
):
    v = (
        db.query(ScopeVersion)
        .filter(ScopeVersion.id == version_id, ScopeVersion.meeting_id == meeting_id)
        .first()
    )
    if not v:
        raise HTTPException(status_code=404, detail="Scope version not found")

    status_map = {
        "submit_for_review": "under_review",
        "approve": "approved",
        "reject": "rejected",
        "request_revision": "revised",
    }
    v.approval_status = status_map[req.action]
    v.updated_at = utcnow()
    db.add(
        ApprovalEvent(
            scope_version_id=v.id,
            action=req.action,
            actor=req.actor,
            notes=req.notes,
        )
    )
    db.add(
        AuditLog(
            service="task3",
            event_type=f"scope_{req.action}",
            actor=req.actor,
            entity_type="scope_version",
            entity_id=v.id,
            details={"meeting_id": meeting_id, "new_status": v.approval_status},
        )
    )
    db.commit()
    db.refresh(v)
    return _serialize_version(v)


@router.get("/api/v1/meetings/stats/summary")
def meeting_stats(db: Session = Depends(get_db)):
    settings = get_settings()
    return {
        "total_meetings": db.query(Meeting).count(),
        "completed_meetings": db.query(Meeting).filter(Meeting.workflow_status == "completed").count(),
        "sows_awaiting_approval": db.query(ScopeVersion).filter(ScopeVersion.approval_status.in_(["draft", "under_review"])).count(),
        "approved_sows": db.query(ScopeVersion).filter(ScopeVersion.approval_status == "approved").count(),
        "mode": "demo" if settings.is_demo_mode else "live",
    }


@router.get("/api/v1/audit")
def get_audit(limit: int = 50, db: Session = Depends(get_db)):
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
