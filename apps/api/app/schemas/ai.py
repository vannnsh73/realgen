"""
AI Qualification Service schemas and DTOs for Phase 3.

These schemas define the request/response contracts for AI qualification endpoints.
"""

from typing import Any

from pydantic import BaseModel, Field


class AIResponse(BaseModel):
    """
    Response DTO from AI qualification service.
    
    Validates: Requirements FR-5 (AI Conversation Engine)
    """
    reply_text: str = Field(..., description="Response to send to buyer (max 60 words)")
    extracted_fields: dict[str, Any] = Field(default_factory=dict, description="Newly extracted qualification fields")
    missing_fields: list[str] = Field(default_factory=list, description="Fields still needed for qualification")
    intent: str = Field(..., description="Buyer intent: info, interested, visit_request, human_request, opt_out, other")
    handoff_needed: bool = Field(..., description="True if human agent should take over")
    confidence: float = Field(..., ge=0, le=1, description="Confidence in extraction and intent (0-1)")


class MessageSendRequest(BaseModel):
    """Request to send a message to a buyer"""
    lead_id: str
    message_text: str
    message_type: str = Field(..., description="template or free_form")
    sender: str = Field(..., description="ai or agent")


class InboxMessage(BaseModel):
    """Message card for agent inbox"""
    lead_id: str
    lead_name: str
    lead_phone: str
    last_message: str
    timestamp: str
    unread: bool
    ai_enabled: bool


class AIQualificationRequest(BaseModel):
    """Request to process buyer message through AI qualification"""
    lead_id: str = Field(..., description="Lead ID")
    message_text: str = Field(..., description="Buyer message text")
    available_properties: list[dict[str, Any]] = Field(
        default_factory=list, description="Available properties for context (will be limited to top 10)"
    )


class QualificationState(BaseModel):
    """Current qualification state of a lead"""
    fields_asked: list[str] = Field(default_factory=list, description="Questions already asked")
    fields_missing: list[str] = Field(default_factory=list, description="Questions still needed")
    qualification_data: dict[str, Any] = Field(
        default_factory=dict, description="Extracted qualification data (budget, locality, bhk, etc.)"
    )
    last_question: str | None = Field(None, description="Last question sent to buyer")
