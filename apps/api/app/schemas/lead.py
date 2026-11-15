from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field
from app.models.interaction import InteractionSender, InteractionType
from app.models.lead import LeadScore, LeadStatus


class QualificationDataSchema(BaseModel):
    """Phase 3: Nested qualification data"""
    budget_min: Optional[int] = None
    budget_max: Optional[int] = None
    locality: Optional[str] = None
    bhk: Optional[int] = None
    timeline: Optional[str] = None
    purpose: Optional[str] = None  # "self_use" or "investment"
    loan_needed: Optional[bool] = None


class LeadBase(BaseModel):
    name: str
    phone: str
    email: Optional[str] = None
    source: str = "direct"
    campaign: Optional[str] = None
    utm: Dict[str, Any] = Field(default_factory=dict)
    qualification: Dict[str, Any] = Field(default_factory=lambda: {
        "budget_min": None,
        "budget_max": None,
        "locality": None,
        "bhk": None,
        "timeline": None,
        "purpose": None,
        "loan_needed": None,
    })
    tags: List[str] = Field(default_factory=list)
    
    # Phase 3: WhatsApp & AI Qualification fields
    qualification_data: Dict[str, Any] = Field(default_factory=dict)
    fields_asked: List[str] = Field(default_factory=list)
    fields_missing: List[str] = Field(default_factory=list)
    last_question: Optional[str] = None
    matched_properties: List[str] = Field(default_factory=list)


class LeadCreate(LeadBase):
    status: LeadStatus = LeadStatus.NEW
    assigned_to: Optional[str] = None


class LeadUpdate(BaseModel):
    name: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    status: Optional[LeadStatus] = None
    qualification: Optional[Dict[str, Any]] = None
    qualification_data: Optional[Dict[str, Any]] = None
    fields_asked: Optional[List[str]] = None
    fields_missing: Optional[List[str]] = None
    last_question: Optional[str] = None
    matched_properties: Optional[List[str]] = None
    tags: Optional[List[str]] = None
    assigned_to: Optional[str] = None
    lost_reason: Optional[str] = None
    ai_enabled: Optional[bool] = None


class LeadAssign(BaseModel):
    assigned_to: str


class LeadOut(LeadBase):
    id: str
    workspace_id: str
    status: LeadStatus
    score: LeadScore
    score_reasons: List[str] = Field(default_factory=list)
    ai_summary: Optional[str] = None
    lost_reason: Optional[str] = None
    assigned_to: Optional[str] = None
    assigned_user_name: Optional[str] = None
    ai_enabled: bool
    opted_out: bool
    last_contacted_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class InteractionCreate(BaseModel):
    type: InteractionType = InteractionType.NOTE
    body: str
    sender: InteractionSender = InteractionSender.AGENT
    metadata: Dict[str, Any] = Field(default_factory=dict, alias="event_metadata")
    template_name: Optional[str] = None
    whatsapp_message_id: Optional[str] = None  # Phase 3: For idempotency


class InteractionOut(BaseModel):
    id: str
    lead_id: str
    workspace_id: str
    type: InteractionType
    body: str
    sender: InteractionSender
    metadata: Dict[str, Any] = Field(alias="event_metadata")
    template_name: Optional[str] = None
    whatsapp_message_id: Optional[str] = None  # Phase 3: For idempotency
    created_at: datetime

    class Config:
        from_attributes = True
        populate_by_name = True


class WebhookLeadIn(BaseModel):
    name: str
    phone: str
    email: Optional[str] = None
    source: Optional[str] = "webhook"
    campaign: Optional[str] = None
    locality: Optional[str] = None
    budget: Optional[str | int | float] = None
    bhk: Optional[int | str] = None
    message: Optional[str] = None
    utm_source: Optional[str] = None
    utm_medium: Optional[str] = None
    utm_campaign: Optional[str] = None
    submission_id: Optional[str] = None
    whatsapp_consent: bool = False


class LeadStageStat(BaseModel):
    status: LeadStatus
    count: int
    total_budget: float


class LeadPipelineStats(BaseModel):
    total_leads: int
    total_pipeline_value: float
    stages: List[LeadStageStat]
    hot_leads_count: int
