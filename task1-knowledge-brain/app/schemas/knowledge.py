from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class KnowledgeQueryRequest(BaseModel):
    question: str = Field(..., min_length=2, max_length=2000)
    top_k: int = Field(default=5, ge=1, le=20)
    include_images: bool = True
    category: Optional[str] = None
    source_type: Optional[str] = None


class CitationItem(BaseModel):
    article_id: str
    article_title: str
    url: str
    section: Optional[str] = None
    excerpt: str
    source_type: str = "public_article"
    score: float


class RetrievalMetadata(BaseModel):
    chunks_retrieved: int
    images_matched: int = 0
    model_id: str
    prompt_version: str
    mode: str
    latency_ms: int


class KnowledgeQueryResponse(BaseModel):
    answer: str
    confidence: float
    confidence_method: str = "hybrid_retrieval_score_v1"
    needs_human_review: bool
    escalation_id: Optional[str] = None
    citations: List[CitationItem]
    retrieval_metadata: RetrievalMetadata


class IngestionRunRequest(BaseModel):
    sitemap_url: Optional[str] = None
    max_articles: Optional[int] = Field(default=None, ge=1, le=2000)
    run_type: str = "manual"
    resume_run_id: Optional[str] = None
    process_images: bool = True


class IngestionStatusResponse(BaseModel):
    id: str
    run_type: str
    status: str
    total_urls: int
    processed_urls: int
    added_count: int
    updated_count: int
    removed_count: int
    failed_count: int
    error_summary: Optional[str] = None
    started_at: datetime
    completed_at: Optional[datetime] = None


class ArticleSummary(BaseModel):
    id: str
    url: str
    title: str
    category: Optional[str] = None
    folder: Optional[str] = None
    source_type: str
    is_active: bool
    ingestion_status: str
    chunk_count: int = 0
    image_count: int = 0
    last_crawled_at: Optional[datetime] = None


class ImageDetail(BaseModel):
    id: str
    image_url: str
    alt_text: Optional[str] = None
    is_decorative: bool
    description: Optional[str] = None
    extracted_text: Optional[str] = None


class ArticleDetail(ArticleSummary):
    content_markdown: str
    images: List[ImageDetail] = []


class EscalationCreateRequest(BaseModel):
    question: str = Field(..., min_length=2, max_length=2000)
    session_context: Optional[str] = None
    reason: str = "Insufficient verified evidence"
    retrieval_results: Optional[List[Dict[str, Any]]] = None


class EscalationResolveRequest(BaseModel):
    answer_text: str = Field(..., min_length=5, max_length=10000)
    approved_by: str = Field(..., min_length=2, max_length=128)
    title: Optional[str] = None
    category: str = "Expert Approved Knowledge"


class EscalationResponse(BaseModel):
    id: str
    question: str
    session_context: Optional[str] = None
    reason: str
    status: str
    assigned_reviewer: Optional[str] = None
    expert_answer: Optional[str] = None
    approved_by: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class KnowledgeStatsResponse(BaseModel):
    total_articles: int
    active_articles: int
    expert_articles: int
    total_chunks: int
    active_chunks: int
    total_images: int
    analyzed_images: int
    open_escalations: int
    resolved_escalations: int
    total_queries: int
    last_ingestion: Optional[IngestionStatusResponse] = None
    mode: str
