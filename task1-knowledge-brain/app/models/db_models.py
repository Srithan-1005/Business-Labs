import uuid
from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import relationship
from app.core.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def new_uuid() -> str:
    return str(uuid.uuid4())


class Article(Base):
    __tablename__ = "articles"

    id = Column(String(36), primary_key=True, default=new_uuid)
    url = Column(Text, unique=True, nullable=False, index=True)
    title = Column(Text, nullable=False)
    category = Column(String(255), nullable=True)
    folder = Column(String(255), nullable=True)
    content_markdown = Column(Text, nullable=False)
    content_hash = Column(String(64), nullable=False)
    last_modified_sitemap = Column(String(128), nullable=True)
    http_status = Column(Integer, nullable=True)
    ingestion_status = Column(String(50), nullable=False, default="indexed")
    error_message = Column(Text, nullable=True)
    is_active = Column(Boolean, nullable=False, default=True, index=True)
    source_type = Column(String(50), nullable=False, default="public_article")
    last_crawled_at = Column(DateTime(timezone=True), default=utcnow)
    created_at = Column(DateTime(timezone=True), default=utcnow)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    chunks = relationship("ArticleChunk", back_populates="article", cascade="all, delete-orphan")
    images = relationship("ArticleImage", back_populates="article", cascade="all, delete-orphan")
    versions = relationship("ArticleVersion", back_populates="article", cascade="all, delete-orphan")


class ArticleVersion(Base):
    __tablename__ = "article_versions"

    id = Column(String(36), primary_key=True, default=new_uuid)
    article_id = Column(String(36), ForeignKey("articles.id", ondelete="CASCADE"), nullable=False)
    version_number = Column(Integer, nullable=False)
    content_hash = Column(String(64), nullable=False)
    content_markdown = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    article = relationship("Article", back_populates="versions")


class ArticleChunk(Base):
    __tablename__ = "article_chunks"

    id = Column(String(36), primary_key=True, default=new_uuid)
    article_id = Column(String(36), ForeignKey("articles.id", ondelete="CASCADE"), nullable=False, index=True)
    chunk_index = Column(Integer, nullable=False)
    heading = Column(String(512), nullable=True)
    content = Column(Text, nullable=False)
    token_count = Column(Integer, default=0)
    embedding_json = Column(JSON, nullable=True)
    is_active = Column(Boolean, nullable=False, default=True, index=True)
    has_image_context = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    article = relationship("Article", back_populates="chunks")


class ArticleImage(Base):
    __tablename__ = "article_images"

    id = Column(String(36), primary_key=True, default=new_uuid)
    article_id = Column(String(36), ForeignKey("articles.id", ondelete="CASCADE"), nullable=False)
    image_url = Column(Text, nullable=False)
    alt_text = Column(Text, nullable=True)
    image_hash = Column(String(64), nullable=True)
    is_decorative = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    article = relationship("Article", back_populates="images")
    analysis = relationship("ImageAnalysis", back_populates="image", uselist=False, cascade="all, delete-orphan")


class ImageAnalysis(Base):
    __tablename__ = "image_analysis"

    id = Column(String(36), primary_key=True, default=new_uuid)
    image_id = Column(String(36), ForeignKey("article_images.id", ondelete="CASCADE"), nullable=False)
    description = Column(Text, nullable=False)
    extracted_text = Column(Text, nullable=True)
    model_id = Column(String(128), nullable=True)
    prompt_version = Column(String(64), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    image = relationship("ArticleImage", back_populates="analysis")


class IngestionRun(Base):
    __tablename__ = "ingestion_runs"

    id = Column(String(36), primary_key=True, default=new_uuid)
    run_type = Column(String(50), nullable=False, default="manual")
    status = Column(String(50), nullable=False, default="running")
    total_urls = Column(Integer, default=0)
    processed_urls = Column(Integer, default=0)
    added_count = Column(Integer, default=0)
    updated_count = Column(Integer, default=0)
    removed_count = Column(Integer, default=0)
    failed_count = Column(Integer, default=0)
    error_summary = Column(Text, nullable=True)
    started_at = Column(DateTime(timezone=True), default=utcnow)
    completed_at = Column(DateTime(timezone=True), nullable=True)


class IngestionUrlStatus(Base):
    __tablename__ = "ingestion_url_status"

    id = Column(String(36), primary_key=True, default=new_uuid)
    run_id = Column(String(36), ForeignKey("ingestion_runs.id", ondelete="CASCADE"), nullable=False, index=True)
    url = Column(Text, nullable=False)
    status = Column(String(50), nullable=False)
    http_status = Column(Integer, nullable=True)
    error_message = Column(Text, nullable=True)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class EscalationTask(Base):
    __tablename__ = "escalation_tasks"

    id = Column(String(36), primary_key=True, default=new_uuid)
    question = Column(Text, nullable=False)
    session_context = Column(Text, nullable=True)
    retrieval_results = Column(JSON, nullable=True)
    reason = Column(Text, nullable=False)
    status = Column(String(50), nullable=False, default="open")
    assigned_reviewer = Column(String(128), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    expert_answer = relationship("ExpertAnswer", back_populates="escalation", uselist=False, cascade="all, delete-orphan")


class ExpertAnswer(Base):
    __tablename__ = "expert_answers"

    id = Column(String(36), primary_key=True, default=new_uuid)
    escalation_id = Column(String(36), ForeignKey("escalation_tasks.id", ondelete="CASCADE"), nullable=False)
    answer_text = Column(Text, nullable=False)
    approved_by = Column(String(128), nullable=False)
    article_id = Column(String(36), ForeignKey("articles.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    escalation = relationship("EscalationTask", back_populates="expert_answer")


class ModelRun(Base):
    __tablename__ = "model_runs"

    id = Column(String(36), primary_key=True, default=new_uuid)
    task_name = Column(String(64), nullable=False, default="task1_knowledge_brain")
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
    service = Column(String(64), nullable=False, default="task1")
    event_type = Column(String(128), nullable=False)
    actor = Column(String(128), nullable=False)
    entity_type = Column(String(64), nullable=True)
    entity_id = Column(String(64), nullable=True)
    details = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)


class SystemSetting(Base):
    __tablename__ = "system_settings"

    key = Column(String(128), primary_key=True)
    value = Column(JSON, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
