import uuid
from datetime import datetime, timezone
from sqlalchemy import Boolean, Column, DateTime, Float, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import relationship
from app.core.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def new_uuid() -> str:
    return str(uuid.uuid4())


class Meeting(Base):
    __tablename__ = "meetings"

    id = Column(String(36), primary_key=True, default=new_uuid)
    title = Column(String(255), nullable=False)
    client_name = Column(String(255), nullable=False)
    meeting_type = Column(String(64), nullable=False, default="initial")  # initial | follow_up
    parent_meeting_id = Column(String(36), ForeignKey("meetings.id"), nullable=True)
    transcript_filename = Column(String(255), nullable=True)
    transcript_text = Column(Text, nullable=False)
    is_synthetic = Column(Boolean, nullable=False, default=False)
    workflow_status = Column(String(64), nullable=False, default="uploaded")
    failed_step = Column(String(64), nullable=True)
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    scope_versions = relationship("ScopeVersion", back_populates="meeting", cascade="all, delete-orphan")


class ScopeVersion(Base):
    __tablename__ = "scope_versions"

    id = Column(String(36), primary_key=True, default=new_uuid)
    meeting_id = Column(String(36), ForeignKey("meetings.id", ondelete="CASCADE"), nullable=False, index=True)
    version_number = Column(Integer, nullable=False, default=1)
    baseline_version_id = Column(String(36), nullable=True)
    approval_status = Column(String(64), nullable=False, default="draft")  # draft | under_review | approved | rejected | revised
    extracted_requirements = Column(JSON, nullable=True)
    feasibility_results = Column(JSON, nullable=True)
    sow_document = Column(JSON, nullable=True)
    estimate_document = Column(JSON, nullable=True)
    proposal_document = Column(JSON, nullable=True)
    scope_changes = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    meeting = relationship("Meeting", back_populates="scope_versions")
    approval_events = relationship("ApprovalEvent", back_populates="scope_version", cascade="all, delete-orphan")


class ApprovalEvent(Base):
    __tablename__ = "approval_events"

    id = Column(String(36), primary_key=True, default=new_uuid)
    scope_version_id = Column(String(36), ForeignKey("scope_versions.id", ondelete="CASCADE"), nullable=False)
    action = Column(String(64), nullable=False)
    actor = Column(String(128), nullable=False)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    scope_version = relationship("ScopeVersion", back_populates="approval_events")


class ModelRun(Base):
    __tablename__ = "model_runs"

    id = Column(String(36), primary_key=True, default=new_uuid)
    task_name = Column(String(64), nullable=False, default="task3_meeting_to_scope")
    workflow_step = Column(String(128), nullable=False)
    model_id = Column(String(128), nullable=False)
    prompt_version = Column(String(64), nullable=False)
    input_tokens = Column(Integer, default=0)
    output_tokens = Column(Integer, default=0)
    latency_ms = Column(Integer, default=0)
    estimated_cost_usd = Column(Float, default=0.0)
    success = Column(Boolean, nullable=False, default=True)
    validation_outcome = Column(String(64), nullable=False, default="passed")
    error_message = Column(Text, nullable=True)
    mode = Column(String(32), nullable=False, default="demo")
    created_at = Column(DateTime(timezone=True), default=utcnow)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(String(36), primary_key=True, default=new_uuid)
    service = Column(String(64), nullable=False, default="task3")
    event_type = Column(String(128), nullable=False)
    actor = Column(String(128), nullable=False)
    entity_type = Column(String(64), nullable=True)
    entity_id = Column(String(64), nullable=True)
    details = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)
