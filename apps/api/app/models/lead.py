from datetime import datetime
from enum import Enum
from uuid import UUID, uuid4

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Index, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class LeadStatus(str, Enum):
    NEW = "New"
    CONTACTED = "Contacted"
    QUALIFIED = "Qualified"
    SITE_VISIT = "Site Visit"
    NEGOTIATION = "Negotiation"
    WON = "Won"
    LOST = "Lost"


class LeadScore(str, Enum):
    HOT = "hot"
    WARM = "warm"
    COLD = "cold"


class Lead(Base):
    __tablename__ = "leads"
    __table_args__ = (Index("workspace_phone_unique", "workspace_id", "phone", unique=True), Index("workspace_status_idx", "workspace_id", "status"), Index("workspace_assigned_idx", "workspace_id", "assigned_to"), Index("fields_missing_idx", "workspace_id", "fields_missing"), Index("lead_created_at_idx", "created_at"))

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    workspace_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("workspaces.id"), index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    phone: Mapped[str] = mapped_column(String(20), nullable=False)
    email: Mapped[str | None] = mapped_column(String(255))
    source: Mapped[str] = mapped_column(String(100), default="direct", nullable=False)
    campaign: Mapped[str | None] = mapped_column(String(255))
    utm: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    status: Mapped[LeadStatus] = mapped_column(String(30), default=LeadStatus.NEW, nullable=False)
    score: Mapped[LeadScore] = mapped_column(String(10), default=LeadScore.WARM, nullable=False)
    score_reasons: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    ai_summary: Mapped[str | None] = mapped_column(String(1000))
    lost_reason: Mapped[str | None] = mapped_column(String(500))
    qualification: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    assigned_to: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id"), index=True)
    tags: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    
    # Phase 3: WhatsApp & AI Qualification fields
    qualification_data: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)  # Contains budget_min, budget_max, locality, bhk, timeline, purpose, loan_needed
    fields_asked: Mapped[list] = mapped_column(JSON, default=list, nullable=False)  # List of fields asked from buyer
    fields_missing: Mapped[list] = mapped_column(JSON, default=list, nullable=False)  # List of fields still missing
    last_question: Mapped[str | None] = mapped_column(String(500))  # Last AI question sent to buyer
    matched_properties: Mapped[list] = mapped_column(JSON, default=list, nullable=False)  # List of matched property IDs
    ai_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    
    opted_out: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    last_contacted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow)

    def __init__(self, **kwargs):
        kwargs.setdefault("utm", {})
        kwargs.setdefault("score_reasons", [])
        kwargs.setdefault("qualification", {})
        kwargs.setdefault("tags", [])
        kwargs.setdefault("qualification_data", {})
        kwargs.setdefault("fields_asked", [])
        kwargs.setdefault("fields_missing", [])
        kwargs.setdefault("matched_properties", [])
        kwargs.setdefault("status", LeadStatus.NEW)
        kwargs.setdefault("score", LeadScore.WARM)
        kwargs.setdefault("ai_enabled", True)
        kwargs.setdefault("opted_out", False)
        super().__init__(**kwargs)


LeadQuality = LeadScore
