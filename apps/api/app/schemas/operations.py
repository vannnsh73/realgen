from datetime import datetime
from enum import Enum

from pydantic import BaseModel, Field


class MessageType(str, Enum):
    TEMPLATE = "template"
    FREE_FORM = "free_form"


class MessageSender(str, Enum):
    AI = "ai"
    AGENT = "agent"


class MessageSendRequest(BaseModel):
    """Request DTO for sending outbound messages"""
    lead_id: str
    message_text: str
    message_type: MessageType  # "template" or "free_form"
    sender: MessageSender  # "ai" or "agent"


class MessageSendResponse(BaseModel):
    """Response DTO for sent messages"""
    success: bool
    message_id: str | None = None
    timestamp: datetime | None = None
    error: str | None = None


class PropertyInput(BaseModel):
    title: str
    type: str = "Residential"
    locality: str
    price: float = Field(gt=0)
    bhk: int = Field(ge=1, le=20)
    area_sqft: float | None = None
    status: str = "available"
    photos: list[str] = Field(default_factory=list)
    brochure_url: str | None = None


class VisitInput(BaseModel):
    lead_id: str
    property_id: str
    scheduled_at: datetime
    agent_id: str | None = None


class VisitUpdate(BaseModel):
    scheduled_at: datetime | None = None
    status: str | None = None
    feedback: str | None = None


class TaskInput(BaseModel):
    lead_id: str
    title: str
    due_at: datetime
    assignee: str | None = None


class TaskUpdate(BaseModel):
    done: bool | None = None
    title: str | None = None
    due_at: datetime | None = None


class ConsentInput(BaseModel):
    wording: str
    source: str
