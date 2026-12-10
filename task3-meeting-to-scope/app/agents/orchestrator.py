from sqlalchemy.orm import Session
from app.agents.feasibility_agent import check_product_feasibility
from app.agents.sow_estimation_proposal import generate_estimate, generate_proposal, generate_sow
from app.agents.transcript_analyst import analyze_transcript
from app.change_detection.comparator import compare_scope_versions
from app.models.db_models import AuditLog, Meeting, ScopeVersion, utcnow
from app.schemas.meeting import FeasibilityOutput, RequirementItem, TranscriptAnalysisOutput


def run_meeting_pipeline(
    db: Session,
    meeting: Meeting,
    task1_url_override: str | None = None,
) -> ScopeVersion:
    """
    Controlled multi-agent orchestrator:
    1. Transcript Analyst -> 2. Feasibility Agent (Task 1 API) -> 3. SOW Agent -> 4. Estimation Agent -> 5. Proposal Agent.
    Preserves completed outputs if a step fails and supports resuming from the failed step.
    """
    latest = (
        db.query(ScopeVersion)
        .filter(ScopeVersion.meeting_id == meeting.id)
        .order_by(ScopeVersion.version_number.desc())
        .first()
    )
    if not latest:
        latest = ScopeVersion(
            meeting_id=meeting.id,
            version_number=1,
            approval_status="draft",
        )
        db.add(latest)
        db.commit()
        db.refresh(latest)

    meeting.workflow_status = "processing"
    meeting.failed_step = None
    meeting.error_message = None
    db.commit()

    # Step 1: Transcript Analysis
    try:
        if not latest.extracted_requirements:
            analysis = analyze_transcript(db, meeting.transcript_text)
            latest.extracted_requirements = analysis.model_dump()
            db.commit()
        else:
            analysis = TranscriptAnalysisOutput.model_validate(latest.extracted_requirements)
    except Exception as exc:
        meeting.workflow_status = "failed"
        meeting.failed_step = "transcript_analysis"
        meeting.error_message = str(exc)
        db.commit()
        raise

    # Step 2: Product Feasibility (calls Task 1 Knowledge Brain API)
    try:
        if not latest.feasibility_results:
            feasibility = check_product_feasibility(
                analysis.requirements, task1_url_override=task1_url_override
            )
            latest.feasibility_results = feasibility.model_dump()
            db.commit()
        else:
            feasibility = FeasibilityOutput.model_validate(latest.feasibility_results)
    except Exception as exc:
        meeting.workflow_status = "failed"
        meeting.failed_step = "product_feasibility"
        meeting.error_message = str(exc)
        db.commit()
        raise

    # Step 3: Scope of Work
    try:
        if not latest.sow_document:
            sow = generate_sow(db, meeting.title, analysis, feasibility)
            latest.sow_document = sow.model_dump()
            db.commit()
        else:
            from app.schemas.meeting import SOWDocument
            sow = SOWDocument.model_validate(latest.sow_document)
    except Exception as exc:
        meeting.workflow_status = "failed"
        meeting.failed_step = "sow_generation"
        meeting.error_message = str(exc)
        db.commit()
        raise

    # Step 4: Deterministic Estimation
    try:
        if not latest.estimate_document:
            estimate = generate_estimate(analysis, feasibility)
            latest.estimate_document = estimate.model_dump()
            db.commit()
        else:
            from app.schemas.meeting import EstimateDocument
            estimate = EstimateDocument.model_validate(latest.estimate_document)
    except Exception as exc:
        meeting.workflow_status = "failed"
        meeting.failed_step = "estimation"
        meeting.error_message = str(exc)
        db.commit()
        raise

    # Step 5: Proposal Generation
    try:
        if not latest.proposal_document:
            proposal = generate_proposal(db, meeting.client_name, analysis, sow, estimate)
            latest.proposal_document = proposal.model_dump()
            db.commit()
    except Exception as exc:
        meeting.workflow_status = "failed"
        meeting.failed_step = "proposal_generation"
        meeting.error_message = str(exc)
        db.commit()
        raise

    # Follow-up Scope Change Detection against parent meeting's approved (or latest) baseline
    if meeting.meeting_type == "follow_up" and meeting.parent_meeting_id:
        baseline = (
            db.query(ScopeVersion)
            .filter(
                ScopeVersion.meeting_id == meeting.parent_meeting_id,
                ScopeVersion.approval_status == "approved",
            )
            .order_by(ScopeVersion.version_number.desc())
            .first()
        )
        if not baseline:
            baseline = (
                db.query(ScopeVersion)
                .filter(ScopeVersion.meeting_id == meeting.parent_meeting_id)
                .order_by(ScopeVersion.version_number.desc())
                .first()
            )
        if baseline and baseline.extracted_requirements:
            latest.baseline_version_id = baseline.id
            b_reqs = [
                RequirementItem.model_validate(r)
                for r in baseline.extracted_requirements.get("requirements", [])
            ]
            b_hours = {}
            if baseline.estimate_document:
                for t in baseline.estimate_document.get("tasks", []):
                    b_hours[t["requirement_id"]] = {
                        "low": t["low_hours"],
                        "likely": t["likely_hours"],
                        "high": t["high_hours"],
                    }
            changes = compare_scope_versions(b_reqs, analysis.requirements, b_hours)
            latest.scope_changes = [c.model_dump() for c in changes]

    meeting.workflow_status = "completed"
    meeting.updated_at = utcnow()
    latest.updated_at = utcnow()
    db.add(
        AuditLog(
            service="task3",
            event_type="meeting_pipeline_completed",
            actor="orchestrator",
            entity_type="meeting",
            entity_id=meeting.id,
            details={"scope_version_id": latest.id, "meeting_type": meeting.meeting_type},
        )
    )
    db.commit()
    db.refresh(latest)
    return latest
