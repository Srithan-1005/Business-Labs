from datetime import datetime
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


class RequirementItem(BaseModel):
    requirement_id: str  # Stable ID: REQ-001, REQ-002
    title: str
    description: str
    category: Literal["functional", "non_functional", "constraint"] = "functional"
    priority: Literal["must_have", "should_have", "nice_to_have"] = "must_have"
    status: Literal["confirmed", "assumption", "open_question"] = "confirmed"
    evidence_excerpt: str


class TranscriptAnalysisOutput(BaseModel):
    business_goals: List[str]
    pain_points: List[str]
    requirements: List[RequirementItem]
    decisions: List[str]
    dependencies: List[str]
    deadlines: List[str]
    explicit_budget: Optional[str] = None
    open_questions: List[str]
    contradictions: List[str]


class FeasibilityItem(BaseModel):
    requirement_id: str
    requirement_title: str
    classification: Literal["native_configuration", "custom_development", "needs_investigation"]
    kb_available: bool
    kb_confidence: float
    citations: List[Dict[str, Any]] = []
    rationale: str


class FeasibilityOutput(BaseModel):
    items: List[FeasibilityItem]
    kb_reachable: bool


class SOWDocument(BaseModel):
    project_title: str
    objectives: List[str]
    in_scope: List[Dict[str, str]]
    out_of_scope: List[str]
    deliverables: List[str]
    assumptions: List[str]
    dependencies: List[str]
    acceptance_criteria: List[str]
    client_responsibilities: List[str]
    open_questions: List[str]
    risks: List[str]


class TaskEstimate(BaseModel):
    task_id: str
    requirement_id: str
    task_name: str
    implementation_type: Literal["configuration", "custom_dev", "integration_testing", "investigation"]
    low_hours: float
    likely_hours: float
    high_hours: float
    assumptions: str
    uncertainty: Literal["low", "medium", "high"]


class EstimateDocument(BaseModel):
    tasks: List[TaskEstimate]
    total_low_hours: float
    total_likely_hours: float
    total_high_hours: float
    hourly_rate_usd: Optional[float] = None
    estimated_cost_low_usd: Optional[float] = None
    estimated_cost_likely_usd: Optional[float] = None
    estimated_cost_high_usd: Optional[float] = None
    pricing_note: str


class ProposalDocument(BaseModel):
    executive_summary: str
    business_problem: str
    recommended_solution: str
    deliverables_summary: List[str]
    timeline_assumptions: List[str]
    cost_summary: str
    exclusions: List[str]
    commercial_terms: str
    unconfirmed_items: List[str]


class ScopeChangeItem(BaseModel):
    change_type: Literal["UNCHANGED", "ADDED", "MODIFIED", "REMOVED", "OUT_OF_SCOPE", "AMBIGUOUS"]
    requirement_id: str
    description: str
    previous_value: Optional[str] = None
    new_value: Optional[str] = None
    scope_impact: Literal["NONE", "IN_SCOPE", "OUT_OF_SCOPE", "NEEDS_CLARIFICATION"]
    estimated_hours_delta: Dict[str, float]
    evidence: str
    reason: str


class MeetingCreateRequest(BaseModel):
    title: str = Field(..., min_length=2, max_length=255)
    client_name: str = Field(..., min_length=2, max_length=255)
    meeting_type: Literal["initial", "follow_up"] = "initial"
    parent_meeting_id: Optional[str] = None
    transcript_text: str = Field(..., min_length=20)
    is_synthetic: bool = False


class ApprovalActionRequest(BaseModel):
    action: Literal["submit_for_review", "approve", "reject", "request_revision"]
    actor: str = Field(default="Solutions Director", min_length=2)
    notes: Optional[str] = None


class MeetingResponse(BaseModel):
    id: str
    title: str
    client_name: str
    meeting_type: str
    parent_meeting_id: Optional[str]
    transcript_filename: Optional[str]
    is_synthetic: bool
    workflow_status: str
    failed_step: Optional[str]
    error_message: Optional[str]
    created_at: datetime
    latest_version: Optional[Dict[str, Any]] = None
