"""
schemas.py -- Pydantic request/response models for the WorkerSaathi API.

All API contracts are defined here. FastAPI uses these for
automatic validation, serialization, and Swagger documentation.
"""

from __future__ import annotations
from pydantic import BaseModel, Field
from typing import Optional, Any
from datetime import datetime


# ── Health ────────────────────────────────────────────────────────────────────

class HealthResponse(BaseModel):
    status: str = "ok"
    app: str = "WorkerSaathi"
    version: str = "0.1.0"
    environment: str = "development"
    active_sessions: int = 0


# ── Session ───────────────────────────────────────────────────────────────────

class SessionCreateRequest(BaseModel):
    """Optional metadata when creating a session."""
    language: str = Field(default="hi", description="Preferred language: hi, en, or hinglish")
    guided_pay: bool = False


class SessionCreateResponse(BaseModel):
    session_id: str
    case_id: str
    status: str
    system_prompt: str
    available_tools: list[dict]
    created_at: str


class SessionSummary(BaseModel):
    session_id: str
    case_id: str
    status: str
    worker_type: str
    issue_category: str
    created_at: str
    last_active: str


class SessionDetailResponse(BaseModel):
    session_id: str
    case_id: str
    status: str
    case: CaseResponse
    available_tools: list[dict]
    system_prompt: str
    created_at: str
    last_active: str


class SessionListResponse(BaseModel):
    sessions: list[SessionSummary]
    total: int


# ── Tool Execution ────────────────────────────────────────────────────────────

class ToolCallRequest(BaseModel):
    """Arguments to pass to a tool."""
    arguments: dict[str, Any] = Field(
        default_factory=dict,
        description="Tool-specific arguments"
    )


class ToolCallResponse(BaseModel):
    tool_name: str
    tool_result: dict[str, Any]
    changed_fields: list[str]
    needs_prompt_update: bool
    new_system_prompt: Optional[str] = None
    available_tools: list[dict] = Field(default_factory=list)


# ── Case ──────────────────────────────────────────────────────────────────────

class CaseResponse(BaseModel):
    case_id: str
    status: str
    worker_type: str
    issue_category: str
    state: str
    safety_level: str
    created_at: str

    # Filled fields
    platform_or_employer: Optional[str] = None
    incident_date: Optional[str] = None
    payment_due_date: Optional[str] = None
    amount: Optional[str] = None
    deactivation_reason: Optional[str] = None
    injury_details: Optional[str] = None
    payment_pending_duration: Optional[str] = None
    raw_description: Optional[str] = None
    turn_count: int = 0

    # Legal & Evidence Extensions
    days_worked: Optional[int] = None
    has_eshram: Optional[bool] = None
    eligibility_report: Optional[dict[str, Any]] = None
    wage_calculation: Optional[dict[str, Any]] = None
    evidence_items: list[dict[str, Any]] = Field(default_factory=list)
    complaint_drafts: list[dict[str, Any]] = Field(default_factory=list)

    # Computed
    filled_fields: dict[str, str] = Field(default_factory=dict)


class EligibilityCheckRequest(BaseModel):
    days_with_primary_aggregator: Optional[int] = None
    total_days_across_aggregators: Optional[int] = None
    number_of_aggregators: int = 1
    has_eshram: Optional[bool] = None
    age: Optional[int] = None
    platform_name: Optional[str] = None
    worker_type: Optional[str] = None
    state: Optional[str] = None


class WageCalculationRequest(BaseModel):
    base_unpaid: float = 0.0
    withheld_incentives: float = 0.0
    unauthorized_deductions: float = 0.0
    fuel_or_expenses_withheld: float = 0.0
    period_description: Optional[str] = None


class ComplaintGenerateRequest(BaseModel):
    authority_type: str = "aggregator_grievance_officer"
    language: str = "en"  # "en" or "hi"


class MissingFieldsResponse(BaseModel):
    missing_fields: list[dict[str, Any]]
    next_question: Optional[str] = None
    is_ready_for_retrieval: bool = False


class CaseContextResponse(BaseModel):
    context: str
    system_prompt: str


# ── Evidence ──────────────────────────────────────────────────────────────────

class EvidencePackageResponse(BaseModel):
    case_id: str
    purpose: str
    evidence_package: dict[str, Any]
    action_plan: list[dict[str, Any]]


# ── Knowledge Base ────────────────────────────────────────────────────────────

class KnowledgeStatsResponse(BaseModel):
    total_sources: int = 0
    total_documents: int = 0
    total_gaps: int = 0
    total_conflicts: int = 0
    jurisdiction: str = "central"
    state_coverage: dict[str, int] = Field(default_factory=dict)


class SourceItem(BaseModel):
    id: str = ""
    title: str = ""
    source_type: str = ""
    url: str = ""
    jurisdiction: str = ""
    state: str = ""
    legal_status: str = ""


class StateKnowledgeItem(SourceItem):
    content: str
    section: str = ""
    last_verified: str
    effective_from: str = ""
    issue_categories: list[str]


class StateKnowledgeResponse(BaseModel):
    state: str
    items: list[StateKnowledgeItem]
    total: int


class KnowledgeSourcesResponse(BaseModel):
    sources: list[SourceItem]
    total: int


# ── Chat (text mode) ─────────────────────────────────────────────────────────

class ChatRequest(BaseModel):
    message: str = Field(..., description="Worker's text message")


class ChatResponse(BaseModel):
    session_id: str
    message: str
    case_status: str
    tool_calls_made: list[str] = Field(default_factory=list)
    changed_fields: list[str] = Field(default_factory=list)
